// ISSUE-40 test harness: runs devtools_extract.js in Node with a made-up, empty page.
// usage: node devtools_extract_harness.js <devtools_extract.js> <scrollY before> <does scrollTo work: 1|0>
const fs = require("fs");
const [, , src, startY, works] = process.argv;
let scrollY = Number(startY);
const calls = [];
global.window = {
  get scrollY() { return scrollY; },
  scrollTo: (x, y) => { calls.push(typeof x === "object" ? x : [x, y]); if (works === "1") scrollY = typeof x === "object" ? x.top : y; },
  innerHeight: 800, innerWidth: 1280,
};
global.location = { href: "https://example.org/ridge-trail/", hostname: "example.org" };
global.navigator = { userAgent: "node-test" };
global.document = {
  title: "Ridge Trail",
  body: { innerText: "", textContent: "", contains: () => false, cloneNode() { return { innerText: "", textContent: "", querySelectorAll: () => [] }; } },
  documentElement: { lang: "en", scrollHeight: 2000, scrollWidth: 1280, clientWidth: 1280 },
  querySelectorAll: () => [], querySelector: () => null,
};
global.getComputedStyle = () => ({ visibility: "visible", display: "block", position: "static", fontSize: "16px", lineHeight: "normal",
  color: "rgb(0, 0, 0)", backgroundColor: "rgb(255, 255, 255)" });
global.performance = { getEntriesByType: () => [] };
global.PerformanceObserver = class { constructor() {} observe() {} disconnect() {} };
const fn = eval("(" + fs.readFileSync(src, "utf8").replace(/^\s*\/\/.*$/gm, "") + ")");
fn().then((r) => console.log(JSON.stringify({ calls, result: r })), (e) => console.log(JSON.stringify({ calls, crash: String(e), stack: String(e.stack).slice(0, 300) })));
