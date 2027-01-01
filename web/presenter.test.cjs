"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {create} = require("./presenter.js");

function watch() {
  const steps = [], statuses = [];
  const presenter = create({
    onStep: step => steps.push(step),
    onStatus: (state, text) => statuses.push({state, text})
  });
  return {...presenter, steps, statuses, last: () => statuses.at(-1)};
}
function replace(t, key, value) {
  const original = Object.getOwnPropertyDescriptor(globalThis, key);
  Object.defineProperty(globalThis, key, {configurable: true, value});
  t.after(() => original ? Object.defineProperty(globalThis, key, original) : delete globalThis[key]);
}
const flush = () => new Promise(resolve => setImmediate(resolve));

test("a joining tab adopts the current step and either tab can lead without echo", async t => {
  const clients = new Set(), sent = [];
  replace(t, "BroadcastChannel", class {
    constructor() { clients.add(this); }
    postMessage(data) {
      sent.push(data);
      for (const client of clients) if (client !== this) {
        queueMicrotask(() => client.onmessage({data}));
      }
    }
    close() { clients.delete(this); }
  });
  const a = watch(), b = watch();
  assert.equal(clients.size, 0);
  a.startLocal(2);
  b.startLocal(0);
  await flush();
  assert.equal(b.steps.at(-1), 2);
  b.choose(3);
  await flush();
  assert.equal(a.steps.at(-1), 3);
  a.choose(0);
  a.choose(0);
  a.choose("untrusted text");
  await flush();
  assert.equal(b.steps.at(-1), 0);
  assert.equal(sent.length, 5); // Two joins, one reply, two choices.
  for (const msg of sent.filter(m => m !== "join")) {
    assert.deepEqual(Object.keys(msg).sort(), ["seq", "source", "step"]);
    assert.ok(Object.values(msg).every(Number.isSafeInteger));
  }
  const first = [...clients][0];
  first.onmessage({data: sent[2]}); // Earlier snapshot.
  first.onmessage({data: {step: 7, seq: 99, source: 1}});
  assert.equal(a.steps.at(-1), 0);
  a.stop();
  b.choose(1);
  await flush();
  assert.equal(a.steps.at(-1), 0);
  const c = watch();
  c.startLocal();
  await flush();
  assert.equal(c.steps.at(-1), 1);
  c.stop();
  b.stop();
  assert.equal(clients.size, 0);
});

const state = (step, digit = step) => ({step, sha: String(digit).repeat(40)});
const ok = data => ({ok: true, json: async () => data});
function team(t) {
  // All HTTP and timers are stubbed. Nothing touches a network or git checkout.
  const timers = new Map(), calls = [], replies = [];
  replace(t, "location", {protocol: "http:", hostname: "127.0.0.1"});
  replace(t, "document", {documentElement: {hasAttribute: () => false}});
  replace(t, "fetch", async (url, options) => {
    calls.push({url, ...options});
    if (!replies.length) throw Error("Unexpected request");
    return replies.shift();
  });
  replace(t, "setTimeout", (fn, ms) => { timers.set(fn, ms); return fn; });
  replace(t, "clearTimeout", fn => timers.delete(fn));
  function poll() {
    assert.deepEqual([...timers.values()], [15000]);
    const callback = [...timers.keys()][0];
    timers.clear();
    return callback();
  }
  return {...watch(), timers, calls, replies, poll};
}

test("idle, remote, file, offline bundle and missing token never initiate team requests", async t => {
  const p = team(t);
  assert.deepEqual(p.calls, []);
  await p.startTeam("");
  location.hostname = "example.invalid";
  await p.startTeam("test");
  location.hostname = "127.0.0.1";
  location.protocol = "file:";
  await p.startTeam("test");
  location.protocol = "http:";
  document.documentElement.hasAttribute = name => name === "data-offline";
  await p.startTeam("test");
  assert.deepEqual(p.calls, []);
  assert.equal(p.timers.size, 0);
  assert.equal(p.last().state, "error");
});

test("team poll reads only, a user choice posts exactly the step and latest revision", async t => {
  const p = team(t);
  p.replies.push(ok(state(1)), ok(state(1)), ok(state(2)), ok(state(0)));
  await p.startTeam("test");
  await p.poll();
  await p.poll();
  await p.choose(2);
  await p.choose({step: 3, ticket: "private"});
  await p.choose(4);
  await p.choose(0);
  assert.deepEqual(p.steps, [1, 2, 0]);
  assert.deepEqual(p.calls.map(r => r.method), ["GET", "GET", "GET", "POST"]);
  for (const call of p.calls) {
    assert.equal(call.url, "/api/demo");
    assert.equal(call.headers["X-AgentGuard"], "test");
    assert.equal(call.credentials, "omit");
    assert.equal(call.redirect, "error");
    assert.equal(call.mode, "same-origin");
    if (call.method === "GET") assert.equal(call.body, undefined);
  }
  assert.deepEqual(JSON.parse(p.calls[3].body), {step: 0, sha: state(2).sha});
  assert.equal(p.last().state, "team");
  p.stop();
  assert.equal(p.last().state, "off");
  assert.equal(p.timers.size, 0);
});

test("concurrent clicks serialize, coalesce and never display a superseded response", async t => {
  const p = team(t);
  let finish;
  p.replies.push(ok(state(0)), new Promise(resolve => { finish = resolve; }), ok(state(3)));
  await p.startTeam("test");
  const write = p.choose(1);
  await flush();
  p.choose(2);
  p.choose(3);
  assert.equal(p.calls.length, 2);
  assert.deepEqual([...p.timers.values()], [35000]);
  finish(ok(state(1)));
  await write;
  assert.deepEqual(p.steps, [0, 3]);
  assert.deepEqual(JSON.parse(p.calls[2].body), {step: 3, sha: state(1).sha});
  p.stop();
});

test("a stale revision never overwrites another presenter or triggers a retry", async t => {
  const p = team(t);
  let finish;
  p.replies.push(ok(state(1)), new Promise(resolve => { finish = resolve; }));
  await p.startTeam("test");
  const poll = p.poll();
  await flush();
  p.choose(2);
  finish(ok(state(3)));
  await poll;
  assert.deepEqual(p.calls.map(r => r.method), ["GET", "GET"]);
  assert.match(p.last().text, /another presenter/i);
  assert.equal(p.timers.size, 0);
});

test("errors, malformed replies and failed writes stop polling without echoing server text", async t => {
  const p = team(t);
  for (const bad of [{ok: false, status: 404}, {ok: false, status: 503}, ok(state(-1)),
    ok({step: 2, sha: "A".repeat(40)}), ok({step: "2", sha: state(2).sha})]) {
    p.replies.push(bad);
    await p.startTeam("test");
    assert.equal(p.last().state, "error");
    assert.equal(p.timers.size, 0);
  }
  assert.deepEqual(p.steps, []);
  p.replies.push(ok(state(0)), {ok: false, status: 409});
  await p.startTeam("test");
  await p.choose(1);
  assert.match(p.last().text, /rejoin/i);
  assert.deepEqual(p.steps, [0]);
  assert.equal(p.timers.size, 0);
  await p.startTeam("test"); // Mock connection failure.
  assert.equal(p.last().state, "error");
  assert.doesNotMatch(p.last().text, /Unexpected request/);
  assert.equal(p.timers.size, 0);
});

test("stop aborts an outstanding request and discards a late reply", async t => {
  const p = team(t);
  let finish;
  p.replies.push(new Promise(resolve => { finish = resolve; }));
  const pending = p.startTeam("test");
  await flush();
  p.stop();
  assert.ok(p.calls[0].signal.aborted);
  finish(ok(state(1)));
  await pending;
  assert.deepEqual(p.steps, []);
  assert.equal(p.last().state, "off");
  assert.equal(p.timers.size, 0);
});
