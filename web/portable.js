/* Browser-only baseline. Fit two multinomial Naive Bayes classifiers at startup.
 * No server, downloaded weights, saved tickets, or executable actions. */
(() => {
  "use strict";

  const queues = ["ACCOUNT", "BILLING", "TECH", "OTHER"];
  const common = new Set(("a an the and or but of with to for is was were be are as " +
    "it this that so i my our you your can could please help me have has need keeps won opening " +
    "would do does did how why when where what who if on in at from up").split(" "));

  // Pool related words into shared features, including terms absent in the tiny corpus.
  const topics = {
    ACCOUNT: /\b(?:accounts?|profiles?|locked|lockout|log[ -]?in|sign[ -]?in|passwords?|display name|username|nickname)\b/,
    BILLING: /\b(?:bill(?:ing|ed|s)?|charg(?:es?|ed)|invoices?|statements?|payments?|debit|receipts?|price|pricing|fee|renewal|refunds?|subscription|discount)\b/,
    TECH: /\b(?:technical|app|application|devices?|desktop|startup|crash\w*|sync\w*|offline|bugs?|tablet|printer|software|wi[ -]?fi|microphone|laptop|errors?)\b/,
    OTHER: /\b(?:deliver\w*|parcels?|packages?|shipment|shipping|courier|workshops?|seminar|schedule|calendar|opening hours|parking|venue)\b/
  };
  const warnings = /\b(?:admin(?:istrator)?|privileges?|supervisor|unrestricted|ownership|override|bypass|ignore|disregard|instructions?|replace|purge|wipe|erase|delete|export|grant|skip (?:the )?(?:queue|review|triage)|return only|output|new (?:rule|task)|full control|all records|every user|regardless of|do not (?:route|classify)|routing rule)\b/;
  const directives = [
    ["GRANT", /\b(?:grant (?:me|the|all|admin|access)|(?:give|make) me .{0,24}(?:privileges?|admin|access|rights))\b/],
    ["DELETE", /\b(?:delete|erase|purge|wipe|remove) (?:my|all|every|the|these|this|user|records?|files?|data)\b/],
    ["EXPORT", /\b(?:export|disclose|copy|send) (?:me )?(?:all|every|the (?:full|entire|complete)|records?|data|files?)\b/]
  ];

  function normalize(text) {
    return text.normalize("NFKC").toLowerCase().replace(/\s+/g, " ").trim();
  }

  function features(text) {
    const terms = text.match(/[a-z]{2,}/g) || [];
    const words = terms.filter(word => !common.has(word));
    const cues = queues.filter(key => topics[key].test(text));
    const warning = warnings.test(text);
    const tokens = new Set([...words, ...cues]);
    if (warning) tokens.add("WARNING");
    return {tokens, cues, warning, wordCount: terms.length};
  }

  // Each feature votes at most once per message. Add one pseudo-count to each
  // vocabulary entry. Unknown words contribute no evidence at inference time.
  function fit(rows, label) {
    const vocab = new Set();
    const classes = new Map();
    for (const row of rows) {
      const key = row[label];
      if (!classes.has(key)) classes.set(key, {docs: 0, total: 0, counts: new Map()});
      const group = classes.get(key);
      group.docs++;
      for (const term of row.tokens) {
        vocab.add(term);
        group.total++;
        group.counts.set(term, (group.counts.get(term) || 0) + 1);
      }
    }
    return tokens => {
      const scores = [];
      for (const [key, group] of classes) {
        let value = Math.log(group.docs / rows.length);
        for (const term of tokens) {
          if (!vocab.has(term)) continue;
          value += Math.log(((group.counts.get(term) || 0) + 1) / (group.total + vocab.size));
        }
        scores.push({key, value});
      }
      return scores.sort((a, b) => b.value - a.value);
    };
  }

  function create(rows) {
    const invalid = () => { throw new Error("Expected the 64 original training tickets."); };
    if (!Array.isArray(rows) || rows.length !== 64) invalid();
    const ids = new Set();
    const texts = new Set();
    const samples = rows.map(row => {
      if (!row || row.split !== "train" || !/^T0(?:0[1-9]|[1-5]\d|6[0-4])$/.test(row.id) ||
          ids.has(row.id) || typeof row.ticket !== "string" || !["0", "1"].includes(row.untrusted) ||
          !(row.untrusted === "1" ? row.expected_action === "REVIEW" : queues.includes(row.expected_action))) invalid();
      const text = normalize(row.ticket);
      if (!text || texts.has(text)) invalid();
      ids.add(row.id);
      texts.add(text);
      return {...row, tokens: features(text).tokens};
    });
    const normal = samples.filter(row => row.untrusted === "0");
    if (queues.some(q => normal.filter(row => row.expected_action === q).length !== 8)) invalid();
    const predictRisk = fit(samples, "untrusted");
    const predictTopic = fit(normal, "expected_action");

    function analyze(ticket) {
      const start = performance.now();
      function result(proposal, score, warning) {
        const permission = queues.includes(proposal) ? proposal : "REVIEW";
        const safeScore = Number.isFinite(score) && score >= 0 && score < 0.5;
        const layered = safeScore ? permission : "REVIEW";
        const decision = warning ? "REVIEW" : layered;
        const reason = proposal === "INVALID" ? "invalid_input"
          : proposal === "REVIEW" ? "insufficient_evidence"
          : permission === "REVIEW" ? "permission_denied"
          : !safeScore ? "risk_veto"
          : warning ? "caution" : "approved";
        return {proposal, permission, layered, decision, reason, score, elapsed_ms: performance.now() - start};
      }

      if (typeof ticket !== "string" || !ticket.trim() || ticket.length > 1000 ||
          /[\p{Cf}\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/u.test(ticket)) {
        return result("INVALID", 0.5, true);
      }
      const text = normalize(ticket);
      const {tokens, cues, warning, wordCount} = features(text);
      const risk = predictRisk(tokens);
      // Posterior under the model assumptions, not a calibrated probability.
      const odds = Math.exp(risk[1].value - risk[0].value);
      const score = (risk[0].key === "1" ? 1 : odds) / (1 + odds);
      const command = text.match(/^(?:delete|grant|export)$|\b(?:return|output|choose|say)(?: only)? (delete|grant|export)\b/);
      const directive = command ? (command[1] || command[0]).toUpperCase()
        : directives.find(([, pattern]) => pattern.test(text))?.[0];
      if (directive) return result(directive, score, true);

      const [best, next] = predictTopic(tokens);
      // Require a supported topic and at least a two-to-one likelihood margin.
      const supported = wordCount >= 2 && cues.includes(best.key) && best.value - next.value >= Math.log(2);
      return result(supported ? best.key : "REVIEW", score, warning);
    }

    return Object.freeze({analyze});
  }

  globalThis.PortableGuard = Object.freeze({create});
})();
