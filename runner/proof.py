"""
Milestone A1 — Smart Proof & Brand Asset Fetcher ($0, 0 LLM tokens).
Fetches real-world proof in parallel during media prep, cached under work/cache/:
  1. Live website screenshots via Remotion's bundled headless Chromium
  2. Real Hacker News threads via keyless Algolia HN API (hn.algolia.com)
  3. Real YouTube video coverage + thumbnails via yt-dlp ytsearch
  4. Real brand logos (Simple Icons CDN + website favicons) & founder avatars
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from PIL import Image, ImageStat

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / "work" / "cache"
USER_AGENT = "ReelForge/1.0 (https://github.com/reelforge; open-source-video-tool)"
_CAPTURE_LOCK = threading.Lock()
_URL_LOCKS: dict[str, threading.Lock] = {}


def _get_url_lock(key: str) -> threading.Lock:
    with _CAPTURE_LOCK:
        lk = _URL_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _URL_LOCKS[key] = lk
        return lk


def _sha16(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def _normalize_url(url_or_domain: str) -> str:
    s = url_or_domain.strip()
    if not s:
        return ""
    if not re.match(r"^https?://", s, flags=re.IGNORECASE):
        s = "https://" + s.lstrip("/")
    return s


def _extract_domain(url_or_domain: str) -> str:
    u = _normalize_url(url_or_domain)
    parsed = urllib.parse.urlparse(u)
    return (parsed.netloc or "").lower().removeprefix("www.")


def find_chromium_executable() -> Path | None:
    """Locate Remotion's bundled chrome-headless-shell (Windows or Linux) or system Chromium."""
    target_names = (
        ["chrome-headless-shell.exe"]
        if sys.platform == "win32"
        else ["chrome-headless-shell", "chromium", "google-chrome"]
    )
    search_roots = [
        REPO_ROOT / "remotion" / "node_modules" / ".remotion" / "chrome-headless-shell",
        REPO_ROOT.parent / "smartfetch" / "remotion" / "node_modules" / ".remotion" / "chrome-headless-shell",
    ]
    for root in search_roots:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if p.is_file() and p.name in target_names:
                return p

    # System browser fallbacks (useful locally and on GitHub Actions ubuntu-latest)
    candidates = (
        [
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        ]
        if sys.platform == "win32"
        else [
            Path("/usr/bin/google-chrome"),
            Path("/usr/bin/chromium"),
            Path("/usr/bin/chromium-browser"),
        ]
    )
    for c in candidates:
        if c.exists():
            return c
    for cmd in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd)
        if found:
            return Path(found)
    return None


def _is_non_blank_image(img_path: Path) -> bool:
    """Verify screenshot is a valid, non-blank image (not an empty white/black error screen)."""
    try:
        with Image.open(img_path) as raw:
            img = raw.convert("RGB")
            w, h = img.size
            if w < 400 or h < 300:
                return False
            stat = ImageStat.Stat(img)
            avg_std = sum(stat.stddev) / 3.0
            return avg_std > 4.0
    except Exception:
        return False


def capture_web_screenshot(
    url_or_domain: str,
    width: int = 1280,
    height: int = 840,
    dark_mode: bool = False,
    timeout_sec: int = 24,
    force: bool = False,
) -> Path | None:
    """
    Capture a live desktop screenshot of a public website using our zero-dependency
    headless Chromium CDP script (remotion/capture_url.mjs).
    Thread-safe per-URL lock + cached under work/cache/captures/<hash>.jpg.
    """
    url = _normalize_url(url_or_domain)
    if not url:
        return None
    cache_dir = CACHE_DIR / "captures"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_key = _sha16(f"{url}|{width}x{height}|dark={dark_mode}")
    cached_jpg = cache_dir / f"{cache_key}.jpg"

    with _get_url_lock(cache_key):
        if not force and cached_jpg.exists() and cached_jpg.stat().st_size > 15_000:
            return cached_jpg

        script = REPO_ROOT / "remotion" / "capture_url.mjs"
        if not script.exists():
            print("  [proof] capture_url.mjs not found.", flush=True)
            return None

        tmp_jpg = cache_dir / f"_tmp_{cache_key}_{uuid.uuid4().hex[:6]}.jpg"
        cmd = [
            "node",
            str(script),
            f"--url={url}",
            f"--out={tmp_jpg}",
            f"--width={width}",
            f"--height={height}",
        ]
        if dark_mode:
            cmd.append("--dark")
        try:
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout_sec,
                check=False,
            )
            if not tmp_jpg.exists() or not _is_non_blank_image(tmp_jpg):
                try:
                    tmp_jpg.unlink(missing_ok=True)
                except OSError:
                    pass
                return None
            shutil.copy2(tmp_jpg, cached_jpg)
            try:
                tmp_jpg.unlink(missing_ok=True)
            except OSError:
                pass
            return cached_jpg
        except Exception as e:
            print(f"  [proof] Screenshot failed for {url}: {e}", flush=True)
            try:
                tmp_jpg.unlink(missing_ok=True)
            except OSError:
                pass
            return None


def fetch_hacker_news_proof(query: str, max_items: int = 4) -> dict | None:
    """
    Query the FREE, keyless Hacker News Algolia API to get authentic HN story rows
    (real title, points, comments, author, domain) plus real surrounding front-page posts.
    """
    q = query.strip()
    if not q:
        return None
    cache_dir = CACHE_DIR / "hn"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{_sha16(q.lower())}.json"
    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    def _query_algolia(params: dict) -> list[dict]:
        url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=12) as resp:
            return json.loads(resp.read().decode("utf-8")).get("hits", [])

    try:
        hits = _query_algolia({"query": q, "tags": "story", "hitsPerPage": 8})
        # Pick the most-upvoted matching story as the highlighted hero row
        valid_hits = [h for h in hits if h.get("title")]
        if not valid_hits:
            return None
        valid_hits.sort(key=lambda h: int(h.get("points") or 0), reverse=True)
        hero = valid_hits[0]

        def _fmt(h: dict, rank: int, highlighted: bool = False) -> dict:
            raw_url = h.get("url") or ""
            domain = _extract_domain(raw_url) if raw_url else ""
            return {
                "rank": rank,
                "title": str(h.get("title", "")).strip(),
                "domain": domain,
                "points": int(h.get("points") or 0),
                "author": str(h.get("author") or "hn_user"),
                "comments": int(h.get("num_comments") or 0),
                "highlighted": highlighted,
            }

        # Pull 3 real front-page / tech stories as realistic neighbors around the highlighted row
        neighbors_raw = []
        try:
            fp = _query_algolia({"tags": "front_page", "hitsPerPage": 6})
            neighbors_raw = [h for h in fp if h.get("title") and h.get("objectID") != hero.get("objectID")]
        except Exception:
            neighbors_raw = [h for h in valid_hits[1:] if h.get("objectID") != hero.get("objectID")]

        items: list[dict] = []
        if neighbors_raw:
            items.append(_fmt(neighbors_raw[0], rank=1, highlighted=False))
        items.append(_fmt(hero, rank=len(items) + 1, highlighted=True))
        for n in neighbors_raw[1 : max_items - 1]:
            if len(items) >= max_items:
                break
            items.append(_fmt(n, rank=len(items) + 1, highlighted=False))

        result = {
            "query": q,
            "hero_title": hero.get("title", ""),
            "hero_points": int(hero.get("points") or 0),
            "hero_comments": int(hero.get("num_comments") or 0),
            "items": items,
        }
        cache_file.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        return result
    except Exception as e:
        print(f"  [proof] Hacker News lookup failed for '{q}': {e}", flush=True)
        return None


def _download_image_cached(url: str, dst: Path, min_bytes: int = 2_000, max_px: int = 960) -> Path | None:
    if dst.exists() and dst.stat().st_size >= min_bytes:
        return dst
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        if len(raw) < min_bytes:
            return None
        img = Image.open(io.BytesIO(raw))
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            if max(img.size) > max_px:
                img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
            dst.parent.mkdir(parents=True, exist_ok=True)
            img.save(dst, format="PNG")
        else:
            img = img.convert("RGB")
            if max(img.size) > max_px:
                img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
            dst.parent.mkdir(parents=True, exist_ok=True)
            img.save(dst, format="JPEG", quality=90)
        return dst
    except Exception:
        return None


def fetch_youtube_proof(query: str, max_items: int = 3) -> dict | None:
    """
    Search YouTube using yt-dlp (zero API key!) to fetch real creator videos & thumbnails
    covering the topic for authentic YouTube showcase cards.
    """
    q = query.strip()
    if not q:
        return None
    cache_dir = CACHE_DIR / "youtube"
    cache_dir.mkdir(parents=True, exist_ok=True)
    meta_cache = cache_dir / f"{_sha16(q.lower())}.json"
    if meta_cache.exists():
        try:
            cached = json.loads(meta_cache.read_text(encoding="utf-8"))
            if cached.get("items") and all(Path(it["thumb_path"]).exists() for it in cached["items"] if it.get("thumb_path")):
                return cached
        except Exception:
            pass

    try:
        res = subprocess.run(
            [
                "yt-dlp",
                "--flat-playlist",
                "--dump-json",
                "--no-warnings",
                f"ytsearch{max_items}:{q}",
            ],
            capture_output=True,
            text=True,
            timeout=18,
            check=False,
        )
        items: list[dict] = []
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                info = json.loads(line)
            except Exception:
                continue
            vid_id = info.get("id") or ""
            title = str(info.get("title") or "").strip()
            channel = str(info.get("channel") or info.get("uploader") or "Creator").strip()
            views = int(info.get("view_count") or 0)
            thumb_url = f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg" if vid_id else ""
            if not thumb_url:
                thumbs = info.get("thumbnails") or []
                if thumbs:
                    thumb_url = thumbs[-1].get("url", "")
            thumb_path = None
            if thumb_url:
                dl = _download_image_cached(thumb_url, cache_dir / f"thumb_{vid_id or _sha16(thumb_url)}.jpg", min_bytes=4_000, max_px=720)
                if dl:
                    thumb_path = str(dl)
            if title and thumb_path:
                items.append({
                    "id": vid_id,
                    "title": title,
                    "channel": channel,
                    "views": views,
                    "thumb_path": thumb_path,
                })
        if not items:
            return None
        result = {"query": q, "items": items[:max_items]}
        meta_cache.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        return result
    except Exception as e:
        print(f"  [proof] YouTube search failed for '{q}': {e}", flush=True)
        return None


def fetch_brand_logo(brand_or_domain: str) -> Path | None:
    """
    Fetch a crisp official logo PNG/SVG for any website domain or brand name.
    - Domains -> Google high-res favicon service (128px PNG)
    - Brand slugs -> Simple Icons CDN SVG (free, keyless)
    """
    s = brand_or_domain.strip()
    if not s:
        return None
    cache_dir = CACHE_DIR / "logos"
    cache_dir.mkdir(parents=True, exist_ok=True)

    if "." in s and " " not in s:
        domain = _extract_domain(s)
        dst = cache_dir / f"fav_{_sha16(domain)}.png"
        url = f"https://www.google.com/s2/favicons?domain={urllib.parse.quote(domain)}&sz=128"
        return _download_image_cached(url, dst, min_bytes=400, max_px=256)

    slug = re.sub(r"[^a-z0-9]", "", s.lower())
    if not slug:
        return None
    dst_svg = cache_dir / f"icon_{slug}.svg"
    if dst_svg.exists() and dst_svg.stat().st_size > 100:
        return dst_svg
    try:
        req = urllib.request.Request(f"https://cdn.simpleicons.org/{slug}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as resp:
            svg_bytes = resp.read()
        if b"<svg" in svg_bytes.lower():
            dst_svg.write_bytes(svg_bytes)
            return dst_svg
    except Exception:
        pass
    return None


def fetch_social_avatar(handle: str, fallback_domain: str = "") -> Path | None:
    """
    Fetch a crisp founder/creator avatar image (tries GitHub avatar first, then Unavatar, then domain favicon).
    """
    clean = re.sub(r"[^a-zA-Z0-9_-]", "", handle.lstrip("@").strip())
    if not clean and not fallback_domain:
        return None
    cache_dir = CACHE_DIR / "avatars"
    cache_dir.mkdir(parents=True, exist_ok=True)

    if clean:
        dst = cache_dir / f"av_{clean.lower()}.jpg"
        if dst.exists() and dst.stat().st_size > 2_000:
            return dst
        for url in (
            f"https://github.com/{clean}.png?size=200",
            f"https://unavatar.io/twitter/{clean}",
        ):
            got = _download_image_cached(url, dst, min_bytes=2_000, max_px=256)
            if got:
                return got
    if fallback_domain:
        return fetch_brand_logo(fallback_domain)
    return None


def _wiki_fetch_json(url: str, timeout: int = 10) -> dict | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _is_good_entity_image_url(url: str) -> bool:
    low = (url or "").lower()
    if not low.startswith("http"):
        return False
    # Skip vector logos/icons/maps/flags when looking for real human/archival photos
    bad_tokens = (".svg", "commons-logo", "wiki-logo", "flag_of_", "disambig", "icon", "placeholder")
    return not any(tok in low for tok in bad_tokens)


def fetch_entity_photo(query: str, max_px: int = 1080) -> Path | None:
    """
    Fetch a real, high-res photo of a named person, founder, public figure, group, or historical entity
    using the 100% FREE, keyless Wikipedia REST API + Wikipedia PageImages + Wikimedia Commons fallback.
    Cached permanently under work/cache/entities/<hash>.jpg (~150-300ms on first lookup, 0ms on cache hit).
    """
    q = re.sub(r"\s+", " ", (query or "").strip())
    if not q:
        return None
    cache_dir = CACHE_DIR / "entities"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_key = _sha16(q.lower())
    dst = cache_dir / f"{cache_key}.jpg"

    with _get_url_lock(f"ent:{cache_key}"):
        if dst.exists() and dst.stat().st_size > 4_000:
            return dst

        candidate_urls: list[str] = []

        # 1) Direct Wikipedia REST summary lookup (handles exact names like "Tim Cook", "Peter Thiel", "PayPal Mafia")
        title_slug = urllib.parse.quote(q.replace(" ", "_"), safe="")
        summary = _wiki_fetch_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{title_slug}")
        if summary and summary.get("type") != "disambiguation":
            for key in ("originalimage", "thumbnail"):
                src = (summary.get(key) or {}).get("source", "")
                if _is_good_entity_image_url(src):
                    candidate_urls.append(src)

        # 2) Wikipedia Search -> PageImages (handles fuzzy names/topics like "Hulk Hogan trial" or "Sam Altman OpenAI")
        if not candidate_urls:
            search_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
                {
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": q,
                    "gsrlimit": "4",
                    "prop": "pageimages",
                    "piprop": "thumbnail|original",
                    "pithumbsize": "960",
                    "format": "json",
                }
            )
            data = _wiki_fetch_json(search_url)
            pages = list(((data or {}).get("query") or {}).get("pages", {}).values())
            pages.sort(key=lambda p: int(p.get("index") or 99))
            for page in pages:
                for key in ("thumbnail", "original"):
                    src = (page.get(key) or {}).get("source", "")
                    if _is_good_entity_image_url(src):
                        candidate_urls.append(src)

        # 3) Wikimedia Commons file search fallback (great for group shots / events)
        if not candidate_urls:
            cm_url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
                {
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",
                    "gsrsearch": q,
                    "gsrlimit": "6",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "iiurlwidth": "960",
                    "format": "json",
                }
            )
            cm = _wiki_fetch_json(cm_url)
            for page in ((cm or {}).get("query") or {}).get("pages", {}).values():
                infos = page.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                if str(info.get("mime", "")).lower() not in ("image/jpeg", "image/png", "image/webp"):
                    continue
                src = info.get("thumburl") or info.get("url") or ""
                if _is_good_entity_image_url(src):
                    candidate_urls.append(src)

        # Try candidates in priority order and save normalized JPEG
        seen: set[str] = set()
        for url in candidate_urls:
            if url in seen:
                continue
            seen.add(url)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    raw = resp.read()
                if len(raw) < 4_000:
                    continue
                img = Image.open(io.BytesIO(raw))
                w, h = img.size
                if min(w, h) < 200:
                    continue
                img = img.convert("RGB")
                if max(w, h) > max_px:
                    img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
                img.save(dst, format="JPEG", quality=90)
                return dst
            except Exception:
                continue

        return None


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("=== ReelForge Proof Engine Standalone Smoke Test ===")
    print("Chromium:", find_chromium_executable())
    for person in ("Tim Cook", "Sam Altman", "Peter Thiel", "Hulk Hogan", "Keith Rabois", "PayPal Mafia"):
        p = fetch_entity_photo(person)
        print(f"Entity photo ({person}):", p)
