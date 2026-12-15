"""Blood N Brickz automatic drive check (runs on GitHub after every push; asked for by Mo on 15 Dec).

It drives the same Manchester route as the in-game ?drivecheck (from Piccadilly Gardens, 4.0 km at 80 mph, High), at
2,000 m and at 650 m, and times the game's own work in every frame: moving the world and streaming the city in. GitHub's
free machines have no graphics card, so frames aren't drawn (drawing in software takes 1-2 s a frame and says nothing
about a real PC); this check catches stutters made by the game's code, and the in-game ?drivecheck on a real PC checks
the graphics card. Players never run it: it only reads the game files in this repository.

Passes when, at both distances, no frame of the game's own work and no frame's streaming takes over 50 ms (frames right
beside one of the browser's full memory clean-ups are reported, not judged, as in the game's own draw test), and the game
loads and drives with no page errors.

Usage: python3 .github/drive_check.py [path/to/index.html]
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

HTML = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "index.html")
ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--js-flags=--expose-gc"]
V = 35.7632            # 80 mph in m/s
METRES = 4000          # the in-game drive check's route length
DRAWS = [2000, 650]

DRIVE = """async ([v, draw, metres]) => {
  const w = __game.mcr.world(), G = __game.debug.G, sp = w.data.spawn, r = w.route(sp.x, sp.z, sp.x + 3600, sp.z + 2600), pts = r.pts, cum = [0];
  for (let k = 1; k < pts.length; k++) cum.push(cum[k - 1] + Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]));
  const L = Math.min(metres, cum[cum.length - 1]), at = (s) => { let k = 1; while (k < cum.length - 1 && cum[k] < s) k++; const t = (s - cum[k - 1]) / ((cum[k] - cum[k - 1]) || 1); return [pts[k - 1][0] + (pts[k][0] - pts[k - 1][0]) * t, pts[k - 1][1] + (pts[k][1] - pts[k - 1][1]) * t]; };
  const cam = (s) => { const a = at(s), b = at(Math.min(L, s + 25)), y = w.land.terrain(a[0], a[1]) + 3; G.benchCam = [a[0], y, a[1], b[0], y - 1, b[1]]; G.focus = { x: a[0], z: a[1] }; };
  __game.draw.set(draw); cam(0); w.primeAt(at(0)[0], at(0)[1], draw); __game.step(2, 1 / 60, null, { noRender: true });
  if (window.gc) window.gc();
  const dt = 1 / 60, ms = [], km = [], stream = [], gc = [];
  for (let s = 0, f = 0; s < L; s += v * dt, f++) {
    cam(s); const h0 = performance.memory.usedJSHeapSize, t0 = performance.now(); __game.step(1, dt, null, { noRender: true }); const e = performance.now() - t0;
    if (h0 - performance.memory.usedJSHeapSize > 50 * 1048576) gc.push(f);  // the browser's full memory clean-up finished here
    ms.push(e); km.push(s / 1000); stream.push(w.st.streamMs || 0);
    if (f % 600 === 0) await new Promise((res) => setTimeout(res, 0));
  }
  const nearGc = (f) => gc.some((g) => f >= g - 6 && f <= g + 1), r1 = (x) => Math.round(x * 10) / 10;
  const own = [], atGc = []; ms.forEach((x, f) => (nearGc(f) ? atGc : own).push({ ms: x, km: km[f], stream: stream[f] }));
  const srt = own.map((o) => o.ms).sort((a, b) => a - b), p99 = srt[Math.floor(srt.length * 0.99)] || 0;
  return { draw, metres: Math.round(L), frames: ms.length, maxMs: r1(srt[srt.length - 1] || 0), p99Ms: r1(p99), avgMs: r1(ms.reduce((a, b) => a + b, 0) / ms.length),
    over50: own.filter((o) => o.ms > 50).length, maxStreamMs: r1(Math.max(0, ...stream)), cleanUps: gc.length, maxMsAtCleanUp: r1(Math.max(0, ...atGc.map((o) => o.ms))),
    slowest: own.sort((a, b) => b.ms - a.ms).slice(0, 5).map((o) => ({ ms: r1(o.ms), km: Math.round(o.km * 100) / 100, stream: r1(o.stream) })) };
}"""

async def main():
    errs, runs = [], []
    async with async_playwright() as p:
        br = await p.chromium.launch(args=ARGS)
        pg = await (await br.new_context(viewport={"width": 1280, "height": 720})).new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        await pg.goto("file://" + HTML + "?test&main")
        await pg.wait_for_function("window.__game && !document.getElementById('loader')", timeout=900000, polling=500)
        await pg.wait_for_function("__game.cloud.state().done", timeout=120000, polling=250)
        build = await pg.evaluate("(() => { try { return __game.version ? __game.version() : null; } catch (e) { return null; } })()")
        await pg.evaluate("__game.begin(); __game.setSetting('preset', 'high'); __game.setSetting('resAuto', false); __game.setSetting('auto', false)")
        for d in DRAWS:
            r = await pg.evaluate(DRIVE, [V, d, METRES]); runs.append(r)
            print(json.dumps(r), flush=True)
        await br.close()
    ok = bool(runs) and all(r["over50"] == 0 and r["maxStreamMs"] <= 50 for r in runs) and not errs
    lines = ["## Blood N Brickz drive check (the game's own work)", "",
             f"Route: Manchester from Piccadilly Gardens, {METRES / 1000:.1f} km at 80 mph, High, frames not drawn (no graphics card here)", "",
             "| Draw distance | Frames | Slowest frame | 99% under | Average | Over 50 ms | Most streaming | Clean-ups (worst frame beside one) |",
             "|---|---|---|---|---|---|---|---|"]
    for r in runs:
        lines.append(f"| {r['draw']:,} m | {r['frames']:,} | {r['maxMs']} ms | {r['p99Ms']} ms | {r['avgMs']} ms | {r['over50']} | {r['maxStreamMs']} ms | {r['cleanUps']} ({r['maxMsAtCleanUp']} ms) |")
    for r in runs:
        if r["slowest"]: lines.append(f"\nSlowest at {r['draw']:,} m: " + ", ".join(f"{q['ms']} ms at {q['km']} km (streaming {q['stream']} ms)" for q in r["slowest"]))
    if errs: lines.append("\nPage errors: " + "; ".join(errs[:3]))
    lines.append("\n**" + ("PASSED" if ok else "NOT PASSED") + "**: " + ("no frame of the game's own work over 50 ms" if ok else "see the table above"))
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f: f.write(text + "\n")
    with open("drive-check-result.json", "w") as f: json.dump({"ok": ok, "runs": runs, "errors": errs}, f, indent=1)
    sys.exit(0 if ok else 1)

asyncio.run(main())
