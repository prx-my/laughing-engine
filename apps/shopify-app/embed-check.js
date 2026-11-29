// Runs the storefront embed (twigs.js) in a fake page: previews, live visitors through Flagsmith, events.
// node apps/shopify-app/embed-check.js apps/shopify-app/extensions/twigs-embed/assets/twigs.js
// Runs twigs.js against a fake page: preview mode (forced variant) and published mode (Flagsmith picks).
const fs = require("fs"), assert = require("assert");
const src = fs.readFileSync(process.argv[2], "utf8");
function page(search, config, flagsmith, shop) {
  const fetched = [];
  const head = [], events = [], ran = [];
  const doc = {
    head: { appendChild: (el) => { head.push(el); if (el.src) setTimeout(() => { g.index = { default: flagsmith }; el.onload(); }); } },
    createElement: () => ({ setAttribute() {} }),
    getElementById: () => ({ textContent: JSON.stringify(config) }),
  };
  const g = { document: doc, location: { search }, localStorage: { getItem: () => null, setItem() {} },
    fetch: async (u) => { fetched.push(u); return { ok: true, json: async () => config }; }, console, URLSearchParams, Promise, crypto: { randomUUID: () => "u" } };
  g.window = g; g.addEventListener = () => {}; g.Shopify = shop ? { shop } : undefined; globalThis.ran = ran;
  new Function(...Object.keys(g), src)(...Object.values(g));
  return { head, ran, events, fetched };
}
const files = { "f1/new.css": "h1{}", "f1/new.js": "ran.push('new:'+twigs.variant)", "f1/track.js": "ran.push('track'); twigs.track('cta_click')",
                "f2/new.js": "ran.push('f2new')" };
(async () => {
  // preview: f1 forced to new, f2 control, no Flagsmith, no events
  let p = page("?twigs_preview=t&variant=new", { files, preview: { flag: "f1" } }, null, "s.myshopify.com");
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual(p.ran, ["new:new", "track"]);
  assert.strictEqual(p.head.filter((e) => e.textContent === "h1{}").length, 1);
  assert.deepStrictEqual(p.fetched, ["https://twig.vertexfold.com/api/shopify/preview/t?shop=s.myshopify.com"]);
  // no Shopify.shop on the page: a preview link is ignored, nothing is fetched
  p = page("?twigs_preview=t&variant=new", { files }, { init: async () => {}, getExperimentFlag: () => null, trackEvent() {} });
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual(p.fetched, []);
  // a chat with no test of its own: ?variant= shows that version on any test that has it, others stay control
  p = page("?twigs_preview=t&variant=new", { files }, null, "s.myshopify.com");
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual(p.ran, ["new:new", "track", "f2new"]);
  p = page("?twigs_preview=t&variant=other", { files }, null, "s.myshopify.com");
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual(p.ran, ["track"]); // nobody has "other": all control
  // a variant named "track" runs its file once
  p = page("?twigs_preview=t&variant=track", { files: { "f1/track.js": "ran.push('t')" }, preview: { flag: "f1" } }, null, "s.myshopify.com");
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual(p.ran, ["t"]);
  // published: Flagsmith says f1=new, f2 control; events go to Flagsmith
  const tracked = [];
  let flushed = 0, listeners = {};
  const flagsmith = { init: async (o) => { assert.strictEqual(o.environmentID, "env"); assert.strictEqual(o.identity, "v-u"); assert.strictEqual(typeof o.fetch, "function"); }, flushEvents: () => { flushed++; },
    getExperimentFlag: (f) => ({ variant: f === "f1" ? "new" : "control" }), trackEvent: (e) => tracked.push(e) };
  p = page("", { env: "env", files }, flagsmith);
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual(p.ran, ["new:new", "track"]);
  assert.deepStrictEqual(tracked, ["cta_click"]);
  assert.ok(flushed >= 2, "events are sent right away, not every 10 s");
  // off
  p = page("?twigs_off=1", { env: "env", files }, flagsmith);
  await new Promise((r) => setTimeout(r, 20));
  assert.deepStrictEqual(p.ran, []);
  console.log("embed ok");
})();
