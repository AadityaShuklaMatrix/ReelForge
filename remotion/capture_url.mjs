/**
 * Ultra-fast, zero-dependency headless Chromium CDP website screenshotter.
 * Uses Remotion's bundled chrome-headless-shell + Node 24's built-in WebSocket.
 * Never hangs on streaming SPAs or open analytics sockets (hard max load cap).
 *
 * Usage:
 *   node capture_url.mjs --url=https://cursor.directory --out=shot.jpg [--width=1280] [--height=840] [--dark]
 */
import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const localNm = path.join(__dirname, "node_modules");
const sharedNm = path.resolve(__dirname, "..", "..", "smartfetch", "remotion", "node_modules");
const activeNm = fs.existsSync(path.join(localNm, ".remotion")) ? localNm : sharedNm;

function findBrowser() {
  const root = path.join(activeNm, ".remotion", "chrome-headless-shell");
  const target = process.platform === "win32" ? "chrome-headless-shell.exe" : "chrome-headless-shell";
  if (fs.existsSync(root)) {
    const stack = [root];
    while (stack.length > 0) {
      const dir = stack.pop();
      for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
        const full = path.join(dir, ent.name);
        if (ent.isDirectory()) stack.push(full);
        else if (ent.isFile() && ent.name === target) return full;
      }
    }
  }
  const fallbacks = process.platform === "win32"
    ? [
        "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
        "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
      ]
    : ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"];
  return fallbacks.find((p) => fs.existsSync(p));
}

function getArg(prefix, fallback = null) {
  const found = process.argv.slice(2).find((a) => a.startsWith(prefix));
  return found ? found.slice(prefix.length) : fallback;
}

const url = getArg("--url=");
const out = getArg("--out=");
const width = Number(getArg("--width=", "1280"));
const height = Number(getArg("--height=", "840"));
const dark = process.argv.includes("--dark");

if (!url || !out) {
  console.error("Usage: node capture_url.mjs --url=<url> --out=<out.jpg>");
  process.exit(2);
}

const browserPath = findBrowser();
if (!browserPath) {
  console.error("No headless Chromium binary found.");
  process.exit(1);
}

const isShell = browserPath.toLowerCase().includes("chrome-headless-shell");
const args = [
  ...(isShell ? [] : ["--headless=new"]),
  "--remote-debugging-port=0",
  "--no-sandbox",
  "--disable-gpu",
  "--disable-dev-shm-usage",
  "--hide-scrollbars",
  "--disable-extensions",
  "--mute-audio",
  `--window-size=${width},${height}`,
  "about:blank",
];

const proc = spawn(browserPath, args, { stdio: ["ignore", "pipe", "pipe"] });
const hardKill = setTimeout(() => {
  try { proc.kill("SIGKILL"); } catch {}
  process.exit(1);
}, 20000);

function waitForWsUrl() {
  return new Promise((resolve, reject) => {
    let buf = "";
    const onData = (chunk) => {
      buf += chunk.toString("utf8");
      const m = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        proc.stderr.off("data", onData);
        resolve(m[1]);
      }
    };
    proc.stderr.on("data", onData);
    proc.once("exit", (code) => reject(new Error(`Browser exited early (${code})`)));
  });
}

async function run() {
  const browserWsUrl = await waitForWsUrl();
  const port = new URL(browserWsUrl).port;
  const targetsResp = await fetch(`http://127.0.0.1:${port}/json/list`);
  const targets = await targetsResp.json();
  const pageTarget = targets.find((t) => t.type === "page") || targets[0];
  if (!pageTarget?.webSocketDebuggerUrl) {
    throw new Error("No debuggable page target found");
  }

  const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.addEventListener("open", res, { once: true });
    ws.addEventListener("error", rej, { once: true });
  });

  let nextId = 1;
  const pending = new Map();
  let loadResolve = null;
  const loadPromise = new Promise((r) => { loadResolve = r; });

  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(String(ev.data));
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)));
      else resolve(msg.result);
    } else if (msg.method === "Page.loadEventFired" && loadResolve) {
      loadResolve();
      loadResolve = null;
    }
  });

  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = nextId++;
      pending.set(id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });

  await send("Page.enable");
  await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", {
    width,
    height,
    deviceScaleFactor: 1.5,
    mobile: false,
  });
  if (dark) {
    await send("Emulation.setEmulatedMedia", {
      features: [{ name: "prefers-color-scheme", value: "dark" }],
    });
  }

  await send("Page.navigate", { url });
  // Wait for load event OR max 6 seconds so streaming sites never hang
  await Promise.race([loadPromise, new Promise((r) => setTimeout(r, 6000))]);
  // Brief settle for web fonts & animations
  await new Promise((r) => setTimeout(r, 1400));

  const shot = await send("Page.captureScreenshot", {
    format: "jpeg",
    quality: 92,
  });
  fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
  fs.writeFileSync(path.resolve(out), Buffer.from(shot.data, "base64"));

  ws.close();
  clearTimeout(hardKill);
  try { proc.kill(); } catch {}
  console.log(`Captured ${url} -> ${out}`);
  process.exit(0);
}

run().catch((err) => {
  clearTimeout(hardKill);
  try { proc.kill(); } catch {}
  console.error("capture_url error:", err.message || err);
  process.exit(1);
});
