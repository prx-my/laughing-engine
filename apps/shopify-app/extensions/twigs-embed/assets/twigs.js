// Twigs app embed: runs the store's A/B tests. Each test is files named <flag>/<variant>.css|js and
// <flag>/track.js (runs for every visitor and sends the test's events).
// ?twigs_off=1 shows the store without tests; ?twigs_preview=<token>&variant=<key> shows a chat's draft.
(function () {
  var TWIGS = "https://twig.vertexfold.com"; // shortcut: one Twigs server; make it a block setting if there are more
  var FLAGSMITH = "https://cdn.jsdelivr.net/npm/@flagsmith/flagsmith@12.6.0/index.js";
  var q = new URLSearchParams(location.search);
  if (q.has("twigs_off")) return;
  var shop = window.Shopify && window.Shopify.shop; // this store's .myshopify.com name, set by Shopify
  var preview = shop && q.get("twigs_preview");
  var noop = function () {};

  function published() {
    var el = document.getElementById("twigs-config");
    try { return Promise.resolve(JSON.parse((el && el.textContent) || "null")); } catch (e) { return Promise.resolve(null); }
  }

  function draft() {
    var url = TWIGS + "/api/shopify/preview/" + encodeURIComponent(preview) + "?shop=" + encodeURIComponent(shop);
    return fetch(url, { credentials: "omit" })
      .then(function (r) { return r.ok ? r.json() : null; });
  }

  function visitor() { // a stable anonymous id, so a visitor keeps their version and their events count
    var id = null;
    try { id = localStorage.getItem("twigs_id"); } catch (e) {}
    if (!id) {
      id = "v-" + (window.crypto && crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36));
      try { localStorage.setItem("twigs_id", id); } catch (e) {}
    }
    return id;
  }

  function loadFlagsmith() {
    return new Promise(function (ok, no) {
      var s = document.createElement("script");
      s.src = FLAGSMITH;
      s.async = true;
      s.onload = function () { var fs = window.index && window.index.default; fs ? ok(fs) : no(new Error("Flagsmith didn't load")); };
      s.onerror = no;
      document.head.appendChild(s);
    });
  }

  function flagsOf(files) {
    var seen = {};
    Object.keys(files).forEach(function (name) { seen[name.split("/")[0]] = true; });
    return Object.keys(seen);
  }

  function run(files, flag, variant, track) {
    var api = { flag: flag, variant: variant, track: track };
    var css = files[flag + "/" + variant + ".css"];
    if (css) {
      var style = document.createElement("style");
      style.setAttribute("data-twigs", flag);
      style.textContent = css;
      document.head.appendChild(style);
    }
    var scripts = [flag + "/" + variant + ".js"];
    if (variant !== "track") scripts.push(flag + "/track.js"); // a variant named "track" must not run twice
    scripts.forEach(function (name) {
      if (!files[name]) return;
      try { new Function("twigs", files[name])(api); } catch (e) { console.warn("Twigs: " + name, e); }
    });
  }

  (preview ? draft() : published()).then(function (cfg) {
    if (!cfg || !cfg.files) return;
    var flags = flagsOf(cfg.files);
    if (preview) { // previews never wait for Flagsmith or send events
      // ?variant= shows that version of the chat's own test; a chat without its own test yet (e.g. it is
      // looking at one already published) shows it on any test that has that version
      var forced = cfg.preview && cfg.preview.flag, version = q.get("variant");
      flags.forEach(function (f) {
        var has = version && (cfg.files[f + "/" + version + ".js"] || cfg.files[f + "/" + version + ".css"]);
        run(cfg.files, f, version && (forced ? f === forced : has) ? version : "control", noop);
      });
      return;
    }
    if (!cfg.env || !flags.length) return;
    return loadFlagsmith().then(function (fs) {
      // Flagsmith holds events and sends them every 10 s, so a click that opens another page (or a quick
      // bounce) would lose them. Send right away, with keepalive so the browser finishes the request
      // after the page has gone.
      var send = function () { try { fs.flushEvents && fs.flushEvents(); } catch (e) {} };
      var keepalive = function (url, opts) { return fetch(url, Object.assign({}, opts, { keepalive: true })); };
      return fs.init({ environmentID: cfg.env, identity: visitor(), enableEvents: true, cacheFlags: true, fetch: keepalive }).then(function () {
        var track = function (event, value) {
          try { fs.trackEvent(event, value == null ? undefined : { value: value }); } catch (e) {}
          send();
        };
        flags.forEach(function (f) {
          var got = fs.getExperimentFlag ? fs.getExperimentFlag(f) : null;
          run(cfg.files, f, (got && got.variant) || "control", track);
        });
        send(); // who saw which version
        addEventListener("pagehide", send);
      });
    });
  }).catch(function (e) { console.warn("Twigs", e); }); // Flagsmith down: everyone sees the store as it is
})();
