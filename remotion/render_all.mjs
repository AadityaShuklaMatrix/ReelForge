/**
 * Single-Bundle Parallel Stills + Fast MP4 Renderer for ReelForge.
 * Works identically on Windows (--gl=angle) and headless Linux CI (--gl=swangle).
 *
 * Flags:
 *   --props=<path>      Path to compiled render_props.json (required)
 *   --out-dir=<dir>     Directory for stills_grid.jpg and MP4 output (required)
 *   --stills-only       Render 6 parallel key frames -> stills_grid.jpg and exit
 *   --with-stills       Render 6 parallel stills AND full MP4 from one single Webpack bundle
 *   --draft             Render 0.5x ultrafast draft MP4
 *   --concurrency=N     Worker concurrency (default: 6)
 */
import fs from "node:fs";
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
const concurrency = Number(getArg("--concurrency=", "6"));
const glMode = process.platform === "win32" ? "angle" : "swangle";

fs.mkdirSync(outDir, { recursive: true });
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf8").replace(/^\uFEFF/, ""));

const t0 = Date.now();
console.log(`  [remotion] Bundling ReelForgeShort (gl=${glMode})...`);
const serveUrl = await bundle({
  entryPoint: path.join(__dirname, "src", "index.ts"),
  publicDir: path.join(__dirname, "public"),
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
console.log(`  [remotion] Bundled in ${((Date.now() - t0) / 1000).toFixed(2)}s`);

const comp = await selectComposition({
  serveUrl,
  id: "ReelForgeShort",
  inputProps,
  browserExecutable,
});

if (withStills) {
  const scenes = inputProps.scenes || [];
  const total = comp.durationInFrames;
  // Pick 6 representative frames spread across scenes (preferring active caption moments)
  const rawFrames = [];
  for (let i = 0; i < 6; i++) {
    if (scenes.length > 0) {
      const sc = scenes[Math.min(scenes.length - 1, Math.floor((i * scenes.length) / 6))];
      const offset = Math.min(sc.durationFrames - 10, Math.max(12, Math.floor(sc.durationFrames * 0.45)));
      rawFrames.push(sc.startFrame + offset);
    } else {
      rawFrames.push(Math.floor(((i + 0.5) * total) / 6));
    }
  }
  const frames = rawFrames.map((f) => Math.min(total - 1, Math.max(0, f)));

  const stillsDir = path.join(outDir, "stills");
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
          jpegQuality: 90,
        })
      )
    );
  } finally {
    await browser.close({ silent: true });
  }
  console.log(`  [remotion] Rendered 6 parallel stills (${frames.join(", ")}) in ${((Date.now() - ts) / 1000).toFixed(2)}s`);

  const gridPath = path.join(outDir, "stills_grid.jpg");
  execFileSync(
    "ffmpeg",
    [
      "-y", "-loglevel", "error",
      "-i", path.join(stillsDir, "still_%d.jpg"),
      "-vf", "scale=360:-1,tile=3x2",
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
    crf: isDraft ? 22 : 18,
    x264Preset: isDraft ? "ultrafast" : "veryfast",
    scale: isDraft ? 0.5 : 1,
    imageFormat: "jpeg",
    jpegQuality: isDraft ? 85 : 92,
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
