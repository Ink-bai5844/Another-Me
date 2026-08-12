"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

async function main() {
  const scriptPath = path.join(__dirname, "..", "prototype-ui", "live-app.js");
  const source = fs.readFileSync(scriptPath, "utf8");
  const intervalCallbacks = [];
  let appRenderCount = 0;

  const app = {
    children: [],
    querySelectorAll(selector) {
      if (selector === "*") return this.children;
      if (selector === "input, select, textarea") return this.children.filter(node => node.tagName === "TEXTAREA");
      if (selector === "details") return this.children.filter(node => node.tagName === "DETAILS");
      return [];
    },
  };
  function replaceAppContents() {
    const preview = {
      children: [],
      clientHeight: 260,
      clientWidth: 420,
      parentElement: app,
      scrollHeight: 1200,
      scrollLeft: 0,
      scrollTop: 0,
      scrollWidth: 420,
      querySelectorAll() { return []; },
    };
    const draft = {
      children: [],
      defaultValue: "server value",
      parentElement: app,
      tagName: "TEXTAREA",
      type: "",
      value: "server value",
    };
    const details = {children: [], open: true, parentElement: app, tagName: "DETAILS"};
    app.children = [preview, draft, details];
  }
  Object.defineProperty(app, "innerHTML", {
    get: () => "",
    set: () => {
      appRenderCount += 1;
      replaceAppContents();
    },
  });

  const overlay = {children: [], innerHTML: "", querySelectorAll() { return []; }};
  const toastRoot = {appendChild() {}};
  const window = {addEventListener() {}, scrollX: 0, scrollY: 0, scrollTo() {}};
  const document = {
    activeElement: null,
    hidden: false,
    addEventListener() {},
    createElement() {
      return {className: "", innerHTML: "", remove() {}};
    },
    getElementById(id) {
      if (id === "app") return app;
      if (id === "overlay-root") return overlay;
      if (id === "toast-root") return toastRoot;
      return null;
    },
    querySelector() { return null; },
  };

  const responses = new Map([
    ["/api/settings", {}],
    ["/api/stats", {db: {}}],
    ["/api/snowluma/status", {configured: true, connected: true, online: true, good: true, logs: []}],
    ["/api/auto-reply/status", {enabled: false, phase: "idle", logs: [], trace_summaries: []}],
    ["/api/conversations?limit=5000", []],
    ["/api/persona/files", {files: [], profile: null, corrections: []}],
    ["/api/conversation-personas", []],
  ]);

  const context = vm.createContext({
    console,
    document,
    window,
    history: {pushState() {}},
    location: {href: "http://localhost/", search: ""},
    localStorage: {getItem() { return null; }, setItem() {}},
    fetch: async url => {
      const body = String(url).startsWith("/api/snowluma/targets?")
        ? {targets: []}
        : responses.get(String(url)) ?? {};
      return {ok: true, status: 200, async json() { return body; }};
    },
    requestAnimationFrame(callback) { callback(); },
    setInterval(callback) { intervalCallbacks.push(callback); return intervalCallbacks.length; },
    setTimeout() { return 0; },
    clearTimeout() {},
    URL,
    URLSearchParams,
  });

  vm.runInContext(source, context, {filename: scriptPath});
  for (let i = 0; i < 8; i += 1) {
    await new Promise(resolve => setImmediate(resolve));
  }

  assert.equal(intervalCallbacks.length, 1, "expected one background polling interval");
  document.activeElement = {tagName: "SELECT"};
  const rendersBeforePoll = appRenderCount;
  await intervalCallbacks[0]();

  assert.equal(
    appRenderCount,
    rendersBeforePoll,
    "background polling must not replace the app while a form control is focused",
  );

  document.activeElement = null;
  app.children[0].scrollTop = 148;
  app.children[1].value = "unfinished reply draft";
  app.children[2].open = false;
  await intervalCallbacks[0]();
  assert.equal(
    appRenderCount,
    rendersBeforePoll + 1,
    "background polling should render normally after the form interaction ends",
  );
  assert.equal(
    app.children[0].scrollTop,
    148,
    "background polling must preserve a Markdown preview's scroll position",
  );
  assert.equal(
    app.children[1].value,
    "unfinished reply draft",
    "background polling must preserve an unsubmitted text field",
  );
  assert.equal(
    app.children[2].open,
    false,
    "background polling must preserve collapsed detail panels",
  );
}

main().then(
  () => console.log("live UI polling regression test passed"),
  error => {
    console.error(error);
    process.exitCode = 1;
  },
);
