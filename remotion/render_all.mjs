/**
 * Cached-Bundle Parallel Stills + Fast MP4 Renderer for ReelForge.
 * Works identically on Windows (--gl=angle) and headless Linux CI (--gl=swangle).
 * Caches the Webpack bundle in remotion/.bundle_cache/<src_hash>/ so repeat runs
 * (and Step 5b after Step 5a) skip 20-30s of duplicate bundling!
 *
 * Flags:
 *   --props=<path>      Path to compiled render_props.json (required)
 *   --out-dir=<dir>     Directory for stills_grid.jpg and MP4 output (required)
 *   --stills-only       Render 6 parallel key frames -> stills_grid.jpg and exit
 *   --with-stills       Render 6 parallel stills AND full MP4 from the same bundle
 *   --draft             Render 0.5x ultrafast draft MP4
 *   --concurrency=N     Worker concurrency (default: 8 on Windows, 6 on Linux)
 */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const localNm = path.join(__dirname, "node_modules");
const sharedNm = path.resolve(__dirname, "..", "..", "smartfetch", "remotion", "node_modules");
const activeNm = fs.existsSync(path.join(localNm, "@remotion", "bundler")) ? localNm : sharedNm;

const req = createRequire(path.join(activeNm, "_resolve.cjs"));
const { bundle } = req("@remotion/bundler");
const { openBrowser, renderMedia, renderStill, selectComposition } = req("@remotion/renderer");

function findBundledBrowser(nmDir) {
  const root = path.join(nmDir, ".remotion", "chrome-headless-shell");
  if (!fs.existsSync(root)) return undefined;
  const target = process.platform === "win32" ? "chrome-headless-shell.exe" : "chrome-headless-shell";
  const stack = [root];
  while (stack.length > 0) {
    const dir = stack.pop();
    for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) stack.push(full);
      else if (ent.isFile() && ent.name === target) return full;
    }
  }
  return undefined;
}
const browserExecutable = findBundledBrowser(activeNm);

function computeSourceHash() {
  const hash = crypto.createHash("sha256");
  const walk = (dir) => {
    if (!fs.existsSync(dir)) return;
    for (const ent of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) walk(full);
      else if (ent.isFile()) {
        hash.update(path.relative(__dirname, full));
        hash.update(fs.readFileSync(full));
      }
    }
  };
  walk(path.join(__dirname, "src"));
  walk(path.join(__dirname, "public", "fonts"));
  const pkgPath = path.join(__dirname, "package.json");
  if (fs.existsSync(pkgPath)) hash.update(fs.readFileSync(pkgPath));
  return hash.digest("hex").slice(0, 12);
}

function syncJobMediaIntoBundle(bundleDir, jobId) {
  if (!jobId) return;
  const srcMedia = path.join(__dirname, "public", "media", jobId);
  const dstMedia = path.join(bundleDir, "public", "media", jobId);
  if (!fs.existsSync(srcMedia)) return;
  fs.mkdirSync(path.dirname(dstMedia), { recursive: true });
  fs.rmSync(dstMedia, { recursive: true, force: true });
  fs.cpSync(srcMedia, dstMedia, { recursive: true });
}

function getArg(prefix, fallback = null) {
  const found = process.argv.slice(2).find((a) => a.startsWith(prefix));
  return found ? found.slice(prefix.length) : fallback;
}

const flags = new Set(process.argv.slice(2));
const propsPath = getArg("--props=");
const outDir = getArg("--out-dir=");
if (!propsPath || !outDir) {
  console.error("Usage: node render_all.mjs --props=<render_props.json> --out-dir=<exports_dir>");
  process.exit(2);
}

const stillsOnly = flags.has("--stills-only");
const withStills = flags.has("--with-stills") || stillsOnly;
const isDraft = flags.has("--draft");
const cpuCount = Math.max(
  1,
  typeof os.availableParallelism === "function" ? os.availableParallelism() : os.cpus().length
);
const defaultConc = Math.min(process.platform === "win32" ? 10 : 6, cpuCount);
const rawConc = Number(getArg("--concurrency=", String(defaultConc)));
const concurrency = Math.max(
  1,
  Math.min(Number.isFinite(rawConc) && rawConc > 0 ? Math.floor(rawConc) : defaultConc, cpuCount)
);
const glMode = process.platform === "win32" ? "angle" : "swangle";

fs.mkdirSync(outDir, { recursive: true });
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf8").replace(/^\uFEFF/, ""));

const t0 = Date.now();
const srcHash = computeSourceHash();
const cacheRoot = path.join(__dirname, ".bundle_cache");
const cacheDir = path.join(cacheRoot, srcHash);
const markerFile = path.join(cacheDir, "index.html");

let serveUrl;
if (fs.existsSync(markerFile)) {
  syncJobMediaIntoBundle(cacheDir, inputProps.jobId);
  serveUrl = cacheDir;
  console.log(`  [remotion] Bundle [CACHE HIT ${srcHash}] ready in ${((Date.now() - t0) / 1000).toFixed(2)}s (gl=${glMode})`);
} else {
  // Prune older stale caches so disk stays tiny
  if (fs.existsSync(cacheRoot)) {
    fs.rmSync(cacheRoot, { recursive: true, force: true });
  }
  fs.mkdirSync(cacheDir, { recursive: true });
  console.log(`  [remotion] Bundling ReelForgeShort [${srcHash}] (gl=${glMode})...`);
  serveUrl = await bundle({
    entryPoint: path.join(__dirname, "src", "index.ts"),
    publicDir: path.join(__dirname, "public"),
    outDir: cacheDir,
    webpackOverride: (cfg) => {
      const existing = cfg.resolve?.modules || ["node_modules"];
      return {
        ...cfg,
        resolve: {
          ...cfg.resolve,
          modules: [...existing, activeNm],
        },
      };
    },
  });
  console.log(`  [remotion] Bundled & cached in ${((Date.now() - t0) / 1000).toFixed(2)}s`);
}

const comp = await selectComposition({
  serveUrl,
  id: "ReelForgeShort",
  inputProps,
  browserExecutable,
});

if (withStills) {
  const scenes = inputProps.scenes || [];
  const total = comp.durationInFrames;
  // Render 1 representative still per scene (up to 9 in a 3x3 grid, or 6 in 3x2) with zero duplicates
  const stillCount = scenes.length >= 7 ? 9 : 6;
  const tileLayout = stillCount === 9 ? "3x3" : "3x2";
  const rawFrames = [];
  for (let i = 0; i < stillCount; i++) {
    if (scenes.length > 0) {
      const idx = Math.min(scenes.length - 1, Math.round((i * (scenes.length - 1)) / Math.max(1, stillCount - 1)));
      const sc = scenes[idx];
      const hasTrigger = sc.calloutTriggerFrame !== null && sc.calloutTriggerFrame !== undefined;
      let offset = hasTrigger
        ? Math.min(sc.durationFrames - 8, sc.calloutTriggerFrame + 16)
        : Math.min(sc.durationFrames - 10, Math.max(12, Math.floor(sc.durationFrames * 0.62)));
      let cand = sc.startFrame + offset;
      if (rawFrames.includes(cand)) {
        cand = Math.min(sc.startFrame + sc.durationFrames - 6, cand + Math.max(15, Math.floor(sc.durationFrames * 0.25)));
      }
      rawFrames.push(cand);
    } else {
      rawFrames.push(Math.floor(((i + 0.5) * total) / stillCount));
    }
  }
  const frames = rawFrames.map((f) => Math.min(total - 1, Math.max(0, f)));

  const stillsDir = path.join(outDir, "stills");
  fs.rmSync(stillsDir, { recursive: true, force: true });
  fs.mkdirSync(stillsDir, { recursive: true });

  const ts = Date.now();
  const browser = await openBrowser("chrome", { browserExecutable, chromiumOptions: { gl: glMode } });
  try {
    await Promise.all(
      frames.map((f, i) =>
        renderStill({
          composition: comp,
          serveUrl,
          inputProps,
          puppeteerInstance: browser,
          frame: f,
          output: path.join(stillsDir, `still_${i}.jpg`),
          imageFormat: "jpeg",
          jpegQuality: 86,
        })
      )
    );
  } finally {
    await browser.close({ silent: true });
  }
  console.log(`  [remotion] Rendered ${stillCount} parallel stills (${frames.join(", ")}) in ${((Date.now() - ts) / 1000).toFixed(2)}s`);

  const gridPath = path.join(outDir, "stills_grid.jpg");
  execFileSync(
    "ffmpeg",
    [
      "-y", "-loglevel", "error",
      "-i", path.join(stillsDir, "still_%d.jpg"),
      "-vf", `scale=360:-1,tile=${tileLayout}`,
      "-frames:v", "1", "-q:v", "3",
      gridPath,
    ],
    { stdio: "inherit" }
  );
  console.log(`  [remotion] QA grid -> ${gridPath}`);
}

if (!stillsOnly) {
  const outMp4 = path.join(outDir, isDraft ? "draft_video_silent.mp4" : "full_video_silent.mp4");
  const tr = Date.now();
  console.log(
    `  [remotion] Rendering ${isDraft ? "0.5x draft" : "1080x1920 final"} (${comp.durationInFrames} frames, concurrency=${concurrency})...`
  );
  await renderMedia({
    composition: comp,
    serveUrl,
    inputProps,
    browserExecutable,
    codec: "h264",
    crf: isDraft ? 24 : 18,
    x264Preset: isDraft ? "ultrafast" : "veryfast",
    scale: isDraft ? 0.5 : 1,
    imageFormat: "jpeg",
    jpegQuality: isDraft ? 78 : 86,
    chromiumOptions: { gl: glMode },
    concurrency,
    outputLocation: outMp4,
  });
  const dt = (Date.now() - tr) / 1000;
  console.log(
    `  [remotion] Rendered ${comp.durationInFrames} frames in ${dt.toFixed(1)}s (${(comp.durationInFrames / dt).toFixed(1)} fps) -> ${outMp4}`
  );
}
process.exit(0);
