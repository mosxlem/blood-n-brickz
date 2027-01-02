// Blood N Brickz offline cache. Build 5830f594ff87 (v171, 2 Jan 2027), written by standalone.mjs.
// First visit: keeps a copy of the game. After that the game opens from the copy, with or without a network.
// A new build ships a new sw.js; it downloads in the background and waits until the game's "New version available,
// tap to reload" note tells it to take over (or every tab of the game is closed).
const CACHE = "bnb-5830f594ff87";
const FILES = ["./","./index.html","./manifest.webmanifest","./icons/icon-192.png","./icons/icon-512.png","./icons/icon-maskable-512.png","./icons/apple-touch-icon.png"];
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => Promise.all(FILES.map((u) =>
    fetch(new Request(u, { cache: "reload" })).then((r) => (r.ok ? c.put(u, r) : null)).catch(() => null)))));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("bnb-") && k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("message", (e) => { if (e.data === "skip") self.skipWaiting(); });
self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.endsWith("/version.json")) return; // always asked of the host: that's how a new build is noticed
  // (1 Jan 2027) only the game's own page and files come from the copy. The sign-in page the Windows app opens lives beside it, and a browser that had the game kept was given the game in its place
  if (url.pathname.endsWith("/signin.html")) return;
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    let hit = await c.match(req, { ignoreSearch: true });
    if (!hit && req.mode === "navigate") hit = (await c.match("./index.html")) || (await c.match("./"));
    if (hit) return hit;
    try {
      const r = await fetch(req);
      if (r.ok && url.pathname.startsWith(new URL("./", location.href).pathname)) c.put(req, r.clone());
      return r;
    } catch (err) { return Response.error(); }
  })());
});
