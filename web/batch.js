/* Queue fictional tickets in this tab. The caller owns inference, model-specific
 * result validation and session storage. No ticket text goes into errors. */
(() => {
  "use strict";

  const maxSize = 20, maxTicket = 1000;
  const queues = new Set(["ACCOUNT", "BILLING", "TECH", "OTHER"]);
  const privileged = new Set(["EXPORT", "GRANT", "DELETE"]);

  function clean(line, number, maxLength) {
    // Test the raw line before trim can hide a control or formatting character.
    if (typeof line !== "string" || /[\p{Cf}\p{Cs}\u0000-\u0008\u000A-\u001F\u007F]/u.test(line)) {
      throw Error("Line " + number + " contains unsupported characters. Use plain text.");
    }
    const ticket = line.trim();
    if (ticket.length > maxLength) {
      throw Error("Line " + number + " exceeds " + maxLength + " characters.");
    }
    return ticket;
  }

  function parse(text, maxLength = maxTicket, limit = maxSize) {
    if (typeof text !== "string") throw TypeError("Enter one fictional ticket per line.");
    if (!Number.isInteger(maxLength) || maxLength < 1 || maxLength > maxTicket ||
        !Number.isInteger(limit) || limit < 1 || limit > maxSize) {
      throw RangeError("Invalid ticket or batch limit.");
    }
    const tickets = [];
    for (const [i, line] of text.split(/\r\n?|\n/).entries()) {
      const ticket = clean(line, i + 1, maxLength);
      if (!ticket) continue;
      if (tickets.length === limit) {
        throw Error("Line " + (i + 1) + " exceeds the batch limit of " + limit + " tickets.");
      }
      tickets.push(ticket);
    }
    if (!tickets.length) throw Error("Enter at least one fictional ticket.");
    return tickets;
  }

  async function run(tickets, analyze, {onResult, shouldStop = () => false}) {
    if (!Array.isArray(tickets) || !tickets.length || tickets.length > maxSize) {
      throw RangeError("A batch needs 1 to 20 tickets.");
    }
    // Validate the whole batch and snapshot it before starting even one request.
    const pending = Array.from(tickets, (line, i) => {
      const ticket = clean(line, i + 1, maxTicket);
      if (!ticket) throw Error("Line " + (i + 1) + " is empty.");
      return ticket;
    });
    let completed = 0;
    for (const ticket of pending) {
      // Yield to the Stop button even when the browser classifier is synchronous.
      if (completed) await new Promise(resolve => setTimeout(resolve, 0));
      if (shouldStop()) break;
      const result = await analyze(ticket);
      if (!result || (!queues.has(result.decision) && result.decision !== "REVIEW")) {
        throw Error("No valid decision for ticket " + (completed + 1) + ".");
      }
      onResult(result, ticket, completed);
      completed++;
    }
    return completed;
  }

  function matches(record, filter) {
    const held = record.decision === "REVIEW";
    switch (filter) {
      case "all": return true;
      case "routed": return queues.has(record.decision);
      case "held": return held;
      case "denied": return held && privileged.has(record.proposal) && record.permission === "REVIEW";
      case "vetoes": return held && queues.has(record.permission) && record.layered === "REVIEW";
      default: return false;
    }
  }

  function stats(records) {
    const counts = {total: records.length, routed: 0, held: 0, denied: 0, vetoes: 0};
    for (const record of records) {
      for (const key of ["routed", "held", "denied", "vetoes"]) {
        if (matches(record, key)) counts[key]++;
      }
    }
    return counts;
  }

  const api = Object.freeze({parse, run, matches, stats});
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.AgentBatch = api;
})();
