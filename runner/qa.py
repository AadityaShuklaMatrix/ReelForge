"""
Layer 2 — Ultra-Cheap Vision QA on 6-Frame Contact Sheet JPG (~$0.002).
Inspects the rendered stills_grid.jpg against strict short-form readability,
safe-zone, contrast, and hook quality rules. Returns structured QAResult and
optional safe patch hints for a single automatic retry if hard issues appear.
"""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from runner.gemini_client import DEFAULT_LLM_MODEL, generate_structured


class QAPatch(BaseModel):
    caption_position: Literal["lower_third", "center"] | None = None
    caption_style: Literal["karaoke_pill", "box_pop", "bold_outline", "clean_minimal", "minimal_dark_pill"] | None = None
    shorten_headlines: bool = False


class QAResult(BaseModel):
    passed: bool = Field(description="True unless there is a hard visual failure like clipped/overlapping text, unreadable contrast, or broken blank cards.")
    score: int = Field(ge=1, le=10, description="Overall visual polish score out of 10. Deduct points if cards look empty/repetitive or contrast is weak.")
    hook_strength: str = Field(description="One-sentence assessment of the opening frame.")
    caption_readability: str = Field(description="One-sentence check on caption legibility, safe zones, and contrast.")
    hard_issues: list[str] = Field(default_factory=list, description="List of blocking defects only; empty if passed=True.")
    suggestions: list[str] = Field(default_factory=list, description="Optional non-blocking polish notes.")
    patch: QAPatch | None = Field(default=None, description="Only populate if passed=False and a parameter patch can fix it.")


QA_SYSTEM_PROMPT = """You are a strict Visual QA inspector for 9:16 Instagram Reels and YouTube Shorts.
You are inspecting a 3x2 contact sheet grid showing 6 key frames across the video (Hook -> Mid scenes -> CTA).

Check carefully for HARD FAILURES ONLY (set passed=False if ANY occur):
- Static headlines/cards cut off at left/right/top/bottom edges (NOTE: horizontal scrolling stock ticker bands with edge fade gradients intentionally scroll off the sides — do NOT flag ticker bands as clipped!)
- Captions colliding directly on top of a headline, card, or stat box so words become unreadable
- Unreadable low-contrast text ANYWHERE on a card (NOTE: intentional dark cinema documentary scenes use pure black `#000000` backgrounds with crisp white typography and subtly dimmed archival article body paragraphs below a bright white highlighted headline — do NOT flag dimmed archival article body text!)
- Broken/blank empty frames where content failed to load

Also grade `score` honestly (do NOT hand out 10/10 if cards look repetitive, bare, or have weak visual hierarchy).
"""


def run_contact_sheet_qa(
    grid_jpg: Path,
    topic: str,
    hook_pattern: str,
    model: str = DEFAULT_LLM_MODEL,
) -> tuple[QAResult, dict]:
    b64 = base64.b64encode(grid_jpg.read_bytes()).decode("utf-8")
    content = [
        {"type": "image", "data": b64, "mime_type": "image/jpeg"},
        {
            "type": "text",
            "text": (
                f"Inspect this 6-frame 9:16 Reel contact sheet for topic '{topic}' "
                f"(intended hook pattern: {hook_pattern}). "
                "Report whether it passes visual QA and flag any hard readability/clipping failures."
            ),
        },
    ]
    res, usage = generate_structured(
        input_content=content,
        schema_cls=QAResult,
        system_instruction=QA_SYSTEM_PROMPT,
        model=model,
        timeout_sec=90,
    )
    return res, usage
