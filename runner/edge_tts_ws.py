"""
Zero-aiohttp, Zero-asyncio Synchronous Edge Neural TTS client over `websockets.sync.client`.
Avoids both aiohttp C-extension crashes and Python 3.14 Windows asyncio ProactorEventLoop
crashes (0xC0000005), working identically on Windows and headless Linux CI ($0, no API key).
Streams both MP3 audio AND exact WordBoundary timestamps in one WebSocket turn.
"""
from __future__ import annotations

import email.utils
import json
import secrets
import struct
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from xml.sax.saxutils import escape, unescape

from websockets.sync.client import connect as ws_connect

BASE_URL = "speech.platform.bing.com/consumer/speech/synthesize/readaloud"
TRUSTED_CLIENT_TOKEN = "6A5AA1D4EAFF4E9FB37E23D68491D6F4"
CHROMIUM_VERSION = "143.0.3650.75"
CHROMIUM_MAJOR = CHROMIUM_VERSION.split(".", 1)[0]
SEC_MS_GEC_VERSION = f"2-{CHROMIUM_VERSION}"
WIN_EPOCH = 11644473600

# Pure-Python v2 Sec-MS-GEC digest constants (matches Edge 143+ protocol)
_U32 = 0xFFFFFFFF
_SHA256_INIT = (0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19)
_SHA256_ST = (0xFD9FBEA2, 0x91243CE7, 0xBE499094, 0xCD2E1E0A, 0x6C006F49, 0x04BD35AB, 0xFEB0A7E4, 0x03EFFBD2)
_SHA256_SCH = (0xEB24BF9E, 0x1558691F, 0xA0C09EE2, 0x0CFA32BA, 0xA622EE8C, 0xD1DD9491, 0xC0DD25A0, 0xF9E70AB6, 0xF0C31573, 0x7058CE4E, 0x7188E606, 0x00E5AB33, 0xD258B060, 0x72766564)
_SHA256_K = (
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
)
_SHA256_ADJ = 0xC9DC06A7
_SHA256_K_BLK = (*_SHA256_K[:14], _SHA256_ADJ, *_SHA256_K[15:])
_CS64_COEFF = (
    (0xE82E91B1, 0xB32700D0), (0x44DE24C6, 0x88DFF51D), (0x3BEB65BC, 0x29514038), (0xC89C5933, 0xB328CBDF),
    (0x8D1EC211, 0xD405B4D5), (0x314EF5D5, 0x26E55F3C), (0xE92491B1, 0x607801C6), (0xF0A5B9D5, 0x82B2C1FB),
    (0x06064CF3, 0xFA51A3DA), (0xDA79FA60, 0x207CC464), (0xBED20560, 0x3C3C74F3), (0x89F9C9F8, 0xD2D14B61),
    (0x35FA38C6, 0xBB04A2C1), (0xCB49E3C6, 0xC5626167),
)


def _rol16(v: int) -> int:
    v &= _U32
    return ((v << 16) | (v >> 16)) & _U32


def _s0(v: int) -> int:
    return ((v >> 7) ^ (v << 25) ^ (v >> 18) ^ (v << 14) ^ (v >> 3)) & _U32


def _s1(v: int) -> int:
    return ((v >> 17) ^ (v << 15) ^ (v >> 19) ^ (v << 13) ^ (v >> 10)) & _U32


def _sha256_rounds(st: tuple[int, ...], w: list[int], start: int = 0) -> tuple[int, ...]:
    a, b, c, d, e, f, g, h = st
    ks = _SHA256_K_BLK if start == 14 else _SHA256_K
    for i in range(start, 64):
        re_ = e * 0x100000001
        ra_ = a * 0x100000001
        t1 = (h + ((re_ >> 6) ^ (re_ >> 11) ^ (re_ >> 25)) + (g ^ (e & (f ^ g))) + ks[i] + w[i]) & _U32
        t2 = (((ra_ >> 2) ^ (ra_ >> 13) ^ (ra_ >> 22)) + ((a & b) | (c & (a | b)))) & _U32
        a, b, c, d, e, f, g, h = (t1 + t2) & _U32, a, b, c, (d + t1) & _U32, e, f, g
    return a, b, c, d, e, f, g, h


def _expand(w: list[int], start: int = 16) -> None:
    for i in range(start, 64):
        w.append((_s1(w[i - 2]) + w[i - 7] + _s0(w[i - 15]) + w[i - 16]) & _U32)


def _gec_v2_token(utc_ts: float) -> str:
    ticks = utc_ts + WIN_EPOCH
    ticks -= ticks % 300
    ticks *= 10_000_000.0
    data = f"{ticks:.0f}{TRUSTED_CLIENT_TOKEN}".encode("ascii")

    # Modified SHA-256 digest
    hdr = data[:7]
    w0 = [0] * 14 + [int.from_bytes(hdr[:3], "big"), int.from_bytes(hdr[3:7], "big")]
    for i in range(16, 30):
        val = _SHA256_SCH[i - 16]
        if i - 2 >= 14:
            val += (_s1(w0[i - 2]) ^ 0x000B92C0) if i == 16 else _s1(w0[i - 2])
        if i - 7 >= 14:
            val += w0[i - 7]
        if i - 15 >= 14:
            val += (_s0(w0[i - 15]) ^ 0x059C0B80) if i == 29 else _s0(w0[i - 15])
        w0.append(val & _U32)
    w0.append((_s1(w0[28]) + w0[23] + _s0(w0[15]) + w0[14] + _SHA256_ADJ - _SHA256_K[14]) & _U32)
    _expand(w0, 31)
    st = tuple((x + y) & _U32 for x, y in zip(_SHA256_INIT, _sha256_rounds(_SHA256_ST, w0, 14)))

    length = 57 + len(data)
    padded = data[7:] + b"\x80" + b"\x00" * ((55 - length) % 64) + struct.pack(">Q", length * 8)
    for off in range(0, len(padded), 64):
        w = list(struct.unpack(">16I", padded[off : off + 64]))
        _expand(w)
        st = tuple((x + y) & _U32 for x, y in zip(st, _sha256_rounds(st, w)))
    digest = struct.pack(">8I", *st)

    # CS64 prefix
    ka, kb = struct.unpack_from("<II", digest)
    ka |= 1
    kb |= 1
    fac = ((ka * 0x82893933) & _U32, (kb * 0x82893933) & _U32)
    terms = [(c * fac[i % 2]) & _U32 for i, (c, _) in enumerate(_CS64_COEFF)]
    offs = [o for _, o in _CS64_COEFF]
    raw_b = b"\x00" + data
    raw_b += b"\x00" * ((-len(raw_b)) % 4)
    le_w = list(struct.unpack(f"<{len(raw_b) // 4}I", raw_b))
    if len(le_w) % 2:
        le_w.append(0)
    for i, wd in enumerate(le_w):
        tm = wd * (ka if i % 2 == 0 else kb)
        of = _rol16(wd) * (0xEF0569FB if i % 2 == 0 else 0xC31713DB)
        if i == 0:
            tm += 0xF2F90B1A * fac[0]
            of += 0x0B1A0000
        terms.append(tm & _U32)
        offs.append(of & _U32)
    swap_acc = swap_last = state = acc = 0
    for i in range(0, len(terms), 2):
        x, y = terms[i], terms[i + 1]
        q = (_rol16((offs[i] + x) & _U32) * 0x76F50F34) & _U32
        swap_acc += (_rol16(q) * 0xC3EFEA97 + q) & _U32
        q = (_rol16((offs[i + 1] + y) & _U32) * 0x1881CE3C) & _U32
        swap_last = (_rol16(q) * 0x35BD1EC9 + q) & _U32
        swap_acc = (swap_acc + swap_last) & _U32
        state = (state * ka + x) & _U32
        state = (_rol16(state) * 0xCF98B111) & _U32
        state = (_rol16(state) * 0x87085B9F) & _U32
        state = (_rol16(state) * 0x12CEB96D) & _U32
        state = (_rol16(state) * 0x257E1D83) & _U32
        acc += state
        t = (state * kb + y) & _U32
        t = (_rol16(t) * 0xA27416F5) & _U32
        t = (_rol16(t) * 0xD38396FF) & _U32
        state = (_rol16((_rol16(t) * 0x7C932B89) & _U32) * 0xBFA49F69) & _U32
        acc = (acc + state) & _U32
    cs64 = struct.pack("<II", (swap_last ^ state) & _U32, (swap_acc ^ acc) & _U32).hex().upper()
    return f"{cs64}-{digest.hex().upper()}"


def _server_utc_epoch() -> float:
    """Fetch real UTC timestamp from Bing's HTTP Date header so local clock skew never breaks Sec-MS-GEC."""
    req = urllib.request.Request("https://speech.platform.bing.com/", method="HEAD")
    date_hdr = None
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            date_hdr = resp.headers.get("Date")
    except urllib.error.HTTPError as e:
        date_hdr = e.headers.get("Date") if e.headers else None
    except Exception:
        date_hdr = None
    if date_hdr:
        try:
            return email.utils.parsedate_to_datetime(date_hdr).timestamp()
        except Exception:
            pass
    return time.time()


def _js_date_str() -> str:
    return time.strftime("%a %b %d %Y %H:%M:%S GMT+0000 (Coordinated Universal Time)", time.gmtime())


def _clean_text(text: str) -> str:
    cleaned = "".join(ch if (ord(ch) >= 32 or ch in "\t\n\r") else " " for ch in text)
    return escape(cleaned.strip())


def _synthesize_edge_tts_once(
    text: str,
    voice: str,
    out_mp3: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    volume: str = "+0%",
) -> list[dict]:
    """Single synchronous WebSocket synthesis attempt."""
    utc_ts = _server_utc_epoch()
    gec = _gec_v2_token(utc_ts)
    conn_id = uuid.uuid4().hex
    url = (
        f"wss://{BASE_URL}/edge/v1"
        f"?TrustedClientToken={TRUSTED_CLIENT_TOKEN}"
        f"&ConnectionId={conn_id}"
        f"&Sec-MS-GEC={gec}"
        f"&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}"
    )
    headers = {
        "Pragma": "no-cache",
        "Cache-Control": "no-cache",
        "Origin": "chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold",
        "User-Agent": (
            f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            f"(KHTML, like Gecko) Chrome/{CHROMIUM_MAJOR}.0.0.0 Safari/537.36 Edg/{CHROMIUM_MAJOR}.0.0.0"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Cookie": f"muid={secrets.token_hex(16).upper()};",
    }

    req_id = uuid.uuid4().hex
    ts_str = _js_date_str()
    ssml = (
        "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'>"
        f"<voice name='{voice}'>"
        f"<prosody pitch='{pitch}' rate='{rate}' volume='{volume}'>"
        f"{_clean_text(text)}"
        "</prosody>"
        "</voice>"
        "</speak>"
    )

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    words: list[dict] = []
    audio_chunks: list[bytes] = []

    with ws_connect(url, additional_headers=headers, open_timeout=15, close_timeout=10) as ws:
        cfg_msg = (
            f"X-Timestamp:{ts_str}\r\n"
            "Content-Type:application/json; charset=utf-8\r\n"
            "Path:speech.config\r\n\r\n"
            '{"context":{"synthesis":{"audio":{"metadataoptions":{'
            '"sentenceBoundaryEnabled":"false","wordBoundaryEnabled":"true"'
            '},"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}\r\n'
        )
        ws.send(cfg_msg)

        ssml_msg = (
            f"X-RequestId:{req_id}\r\n"
            "Content-Type:application/ssml+xml\r\n"
            f"X-Timestamp:{ts_str}Z\r\n"
            "Path:ssml\r\n\r\n"
            f"{ssml}"
        )
        ws.send(ssml_msg)

        for msg in ws:
            if isinstance(msg, bytes):
                if len(msg) < 2:
                    continue
                hdr_len = int.from_bytes(msg[:2], "big")
                hdr_raw = msg[2 : 2 + hdr_len]
                payload = msg[2 + hdr_len :]
                if b"Path:audio" in hdr_raw and payload:
                    audio_chunks.append(payload)
            else:
                if "Path:audio.metadata" in msg:
                    body = msg.split("\r\n\r\n", 1)[-1]
                    try:
                        meta = json.loads(body)
                        for m in meta.get("Metadata", []):
                            if m.get("Type") == "WordBoundary":
                                d = m.get("Data") or {}
                                txt = unescape(str((d.get("text") or {}).get("Text") or "")).strip()
                                if not txt:
                                    continue
                                s_sec = float(d.get("Offset", 0)) / 10_000_000.0
                                d_sec = float(d.get("Duration", 500_000)) / 10_000_000.0
                                words.append(
                                    {
                                        "text": txt,
                                        "startSec": round(s_sec, 4),
                                        "endSec": round(s_sec + max(0.05, d_sec), 4),
                                    }
                                )
                    except Exception:
                        pass
                elif "Path:turn.end" in msg:
                    break

    if not audio_chunks:
        raise RuntimeError(f"Edge TTS returned 0 audio bytes for voice '{voice}'")
    out_mp3.write_bytes(b"".join(audio_chunks))
    return words


def synthesize_edge_tts(
    text: str,
    voice: str,
    out_mp3: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    volume: str = "+0%",
) -> list[dict]:
    """Synchronously synthesize text to MP3 with 1 clean reconnect on transient WebSocket resets."""
    last_err: Exception | None = None
    for attempt in range(1, 3):
        try:
            return _synthesize_edge_tts_once(text, voice, out_mp3, rate=rate, pitch=pitch, volume=volume)
        except Exception as e:
            last_err = e
            if attempt < 2:
                time.sleep(0.8)
    raise RuntimeError(f"Edge TTS failed after 2 attempts: {last_err}") from last_err


if __name__ == "__main__":
    import sys

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("work/cache/audio/_test_ws_edge.mp3")
    w = synthesize_edge_tts(
        "Hello from ReelForge backup neural voice! Everything is working smoothly.",
        "en-US-BrianMultilingualNeural",
        out,
    )
    print(f"OK! {out} ({out.stat().st_size} bytes, {len(w)} word timings)")
