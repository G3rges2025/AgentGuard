/* Share a built-in demo step only. Nothing starts until the user opts in. */
(() => {
  "use strict";
  const valid = n => Number.isInteger(n) && n >= 0 && n <= 3;
  const revision = sha => typeof sha === "string" && /^[0-9a-f]{40}$/.test(sha);
  const errors = {
    403: "Session expired. Reload the local app.",
    404: "Team mode is off. Start the local app with --team.",
    409: "Another presenter changed the step. Rejoin to refresh.",
    503: "Cannot reach the private repository. Check access and rejoin."
  };

  function create({onStep, onStatus}) {
    let active = null, current = 0;
    function clear() {
      const old = active;
      active = null;
      if (!old) return;
      old.channel?.close();
      old.controller?.abort();
      clearTimeout(old.timer);
    }
    function fail(message) {
      clear();
      onStatus("error", message);
    }
    function display(step) {
      current = step;
      onStep(step);
    }

    function startLocal(initial = current) {
      clear();
      if (!valid(initial)) return fail("Choose one of the four demo steps.");
      try {
        const channel = new BroadcastChannel("agentguard-demo-v1");
        // A numeric tie-breaker makes simultaneous choices converge in both tabs.
        // It is ephemeral and carries no account or device identity.
        const source = Math.floor(Math.random() * 2 ** 32);
        const s = active = {channel, source, last: null};
        channel.onmessage = ({data}) => {
          if (active !== s) return;
          if (data === "join") {
            // Any surviving tab can answer for the presenter that left.
            s.last ??= {step: current, seq: 0, source};
            channel.postMessage(s.last);
            return;
          }
          if (!data || !valid(data.step) || !Number.isSafeInteger(data.seq) ||
              data.seq < 0 || data.seq >= Number.MAX_SAFE_INTEGER ||
              !Number.isInteger(data.source) || data.source < 0 || data.source >= 2 ** 32) return;
          const prev = s.last;
          if (prev && (data.seq < prev.seq ||
              (data.seq === prev.seq && data.source <= prev.source))) return;
          // Never relay additional properties supplied by a different tab.
          s.last = {step: data.step, seq: data.seq, source: data.source};
          if (!prev || data.step !== current) display(data.step);
        };
        channel.postMessage("join");
        display(initial);
        onStatus("local", "Linked to tabs in this browser.");
      } catch {
        fail("Tab linking is unavailable here. Try the local app.");
      }
    }

    // Keep at most one request in flight. During a write, only the most recent
    // choice is queued. A poll never writes its own response back to the server.
    async function sync(s) {
      try {
        while (active === s) {
          const write = s.sha !== undefined && s.next !== undefined;
          s.sending = write ? s.next : undefined;
          if (write) s.next = undefined;
          if (write || !s.sha) onStatus("busy", write ? "Sharing step..." : "Joining team...");
          const headers = {"X-AgentGuard": s.token};
          if (write) headers["Content-Type"] = "application/json";
          s.controller = new AbortController();
          s.timer = setTimeout(() => s.controller.abort(), 35000);
          const res = await fetch("/api/demo", {
            method: write ? "POST" : "GET", headers,
            body: write ? JSON.stringify({step: s.sending, sha: s.sha}) : undefined,
            cache: "no-store", redirect: "error", mode: "same-origin", credentials: "omit",
            referrerPolicy: "no-referrer", signal: s.controller.signal
          });
          if (active !== s) return;
          if (!res.ok) return fail(errors[res.status] || "Team unavailable. Rejoin to retry.");
          const data = await res.json();
          if (active !== s) return;
          clearTimeout(s.timer);
          s.controller = null;
          if (!valid(data?.step) || !revision(data.sha) || (write && data.step !== s.sending) ||
              (s.sha === data.sha && s.step !== data.step)) {
            return fail("Unexpected team response. Rejoin to refresh.");
          }
          // Do not turn an unseen remote edit discovered by a poll into
          // permission to overwrite it with a queued local choice.
          if (!write && s.sha && s.sha !== data.sha && s.next !== undefined &&
              s.next !== data.step) return fail(errors[409]);
          const changed = s.step !== data.step;
          s.sha = data.sha;
          s.step = data.step;
          s.sending = undefined;
          if (s.next === s.step) s.next = undefined;
          if (s.next !== undefined) continue;
          if (changed || current !== s.step) display(s.step);
          if (active !== s) return;
          if (write || !s.ready) onStatus("team", "Team linked. Checks every 15 seconds.");
          s.ready = true;
          if (s.next !== undefined) continue;
          s.timer = setTimeout(() => request(s), 15000);
          return;
        }
      } catch {
        if (active === s) fail("Team connection lost. Rejoin to refresh.");
      }
    }
    function request(s) {
      if (!s.running && active === s) {
        clearTimeout(s.timer);
        s.running = Promise.resolve().then(() => sync(s)).finally(() => { s.running = null; });
      }
      return s.running;
    }
    function startTeam(token) {
      clear();
      if (globalThis.location?.protocol !== "http:" || location.hostname !== "127.0.0.1" ||
          !globalThis.document?.documentElement || document.documentElement.hasAttribute("data-offline") ||
          typeof token !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(token)) {
        return fail("Open the local app with --team to link presenters.");
      }
      return request(active = {token});
    }
    function choose(step) {
      if (!valid(step)) return;
      const s = active;
      if (s && !s.channel) {
        if (step === (s.next ?? s.sending ?? s.step)) return s.running;
        s.next = step;
        return request(s);
      }
      if (step === current) return;
      if (s) {
        s.last = {step, seq: (s.last?.seq ?? 0) + 1, source: s.source};
        s.channel.postMessage(s.last);
      }
      display(step);
    }
    function stop() {
      clear();
      onStatus("off", "Sharing off.");
    }
    return Object.freeze({startLocal, startTeam, choose, stop});
  }

  const api = Object.freeze({create});
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.AgentPresenter = api;
})();
