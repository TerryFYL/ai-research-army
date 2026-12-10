#!/usr/bin/env python3
"""Render ultra-concise, zero-external-link HTML report in Xiaoer (xiaoer-artstudio-design) style."""
from __future__ import annotations

import argparse
import json
from html import escape
from pathlib import Path
from typing import Any

WAVY_SVG = (
    '<svg width="168" height="10" viewBox="0 0 168 10" fill="none" aria-hidden="true" class="wavy">'
    '<path d="M2 6 Q 16 1, 30 6 T 58 6 T 86 6 T 114 6 T 142 6 T 166 5" '
    'stroke="#1a1a1a" stroke-width="1.4" stroke-linecap="round" fill="none"/></svg>'
)

DOTTED_DIVIDER_SVG = (
    '<svg width="100%" height="12" viewBox="0 0 680 12" fill="none" aria-hidden="true" class="divider">'
    + "".join(
        f'<circle cx="{16 + i * 26}" cy="{6 + ((-1) ** i)}" r="1.45" fill="#1a1a1a" opacity="0.55"/>'
        for i in range(26)
    )
    + "</svg>"
)

BOTANICAL_CORNER_SVG = (
    '<svg width="68" height="68" viewBox="0 0 68 68" fill="none" aria-hidden="true" class="float-leaf">'
    '<path d="M16 54 Q 24 30, 50 16" stroke="#1a1a1a" stroke-width="1.35" stroke-linecap="round"/>'
    '<ellipse cx="34" cy="27" rx="8" ry="4.5" transform="rotate(-28 34 27)" fill="#DDECC8" stroke="#1a1a1a" stroke-width="1.2"/>'
    '<ellipse cx="44" cy="20" rx="7" ry="4" transform="rotate(-18 44 20)" fill="#FFF8BE" stroke="#1a1a1a" stroke-width="1.2"/>'
    '<ellipse cx="25" cy="39" rx="7.5" ry="4.2" transform="rotate(-38 25 39)" fill="#FFE5E5" stroke="#1a1a1a" stroke-width="1.2"/>'
    "</svg>"
)

CSS_STYLES = """
:root {
  --ink-1: #111111; --ink-line: #1a1a1a; --ink-2: #444444; --ink-muted: #888888;
  --canvas: #ffffff; --wash: #f6f6f3;
  --cherry: #FFE5E5; --cream: #FEFCE0; --mint: #DDECC8; --sky: #E4F5FA;
  --lime: #c8ff00;
  --serif: 'Iowan Old Style', 'Palatino Linotype', Georgia, 'Songti SC', 'STSong', 'Noto Serif CJK SC', serif;
  --hand: 'Bradley Hand', 'Segoe Print', 'Snell Roundhand', 'Chalkboard SE', 'Kaiti SC', cursive;
  --sans: system-ui, -apple-system, 'Helvetica Neue', 'PingFang SC', 'Hiragino Sans GB', sans-serif;
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--canvas); color: var(--ink-1);
  font: 400 14.5px/1.82 var(--sans); -webkit-font-smoothing: antialiased;
}
main { max-width: 760px; margin: 0 auto; padding: clamp(44px, 7vh, 84px) clamp(22px, 5vw, 48px) 76px; position: relative; }
.float-leaf { position: absolute; top: 38px; right: 36px; animation: breathe 5.4s ease-in-out infinite; }
.plus-spin { display: inline-block; font: 400 18px/1 var(--hand); margin-right: 6px; animation: slowspin 18s linear infinite; }
@keyframes breathe { 0%, 100% { transform: translateY(0px) rotate(0deg); } 50% { transform: translateY(-6px) rotate(2deg); } }
@keyframes slowspin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
.eyebrow { font-size: 11.5px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink-muted); }
.hand-note { font: 400 22px/1.25 var(--hand); color: var(--ink-2); margin: 0 0 4px; }
h1 { font: 400 italic clamp(26px, 3.6vw, 34px)/1.28 var(--serif); margin: 6px 0 10px; color: var(--ink-1); }
.manuscript-meta { font-size: 13.5px; color: var(--ink-2); margin: 0 0 18px; }
.verdict-bar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px;
  padding: 14px 18px; border: 1.3px solid var(--ink-line); border-radius: 14px; background: var(--wash);
}
.lime-pill {
  background: var(--lime); color: var(--ink-1); border: 1.2px solid var(--ink-line);
  padding: 2px 11px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
}
.source-strip {
  margin-top: 14px; padding: 10px 15px; border-radius: 12px; background: var(--sky);
  border: 1px dashed rgba(26,26,26,0.35); font-size: 12.5px; color: var(--ink-2);
  display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 14px;
}
.wavy { display: block; margin: 8px 0 22px; }
.divider { display: block; margin: 30px 0 26px; }
.cards { display: grid; gap: 16px; }
.card {
  border: 1.3px solid var(--ink-line); border-radius: 16px; padding: 18px 22px;
  transition: opacity 0.2s ease;
}
.card.fatal { background: var(--cherry); }
.card.major { background: var(--cream); }
.card-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 8px; }
.card-hand { font: 400 19px/1.2 var(--hand); color: var(--ink-1); }
.corrob { font-size: 11.5px; color: var(--ink-2); background: rgba(255,255,255,0.72); padding: 1px 9px; border-radius: 999px; border: 1px solid rgba(26,26,26,0.2); }
.card h2 { font: 400 19px/1.38 var(--serif); margin: 6px 0 10px; color: var(--ink-1); }
.rows { display: grid; gap: 6px; font-size: 13.8px; color: var(--ink-2); }
.rows div strong { color: var(--ink-1); font-weight: 600; margin-right: 6px; }
.locator { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; background: rgba(255,255,255,0.68); padding: 1px 6px; border-radius: 5px; color: var(--ink-1); }
.fix-box { background: var(--mint); border: 1.3px solid var(--ink-line); border-radius: 16px; padding: 18px 22px; }
.fix-box ol { margin: 8px 0 0; padding-left: 20px; color: var(--ink-1); font-size: 14px; }
.fix-box li { margin: 5px 0; }
footer { margin-top: 34px; font-size: 12px; color: var(--ink-muted); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; }
""".strip()



def render_html(data: dict[str, Any]) -> str:
    title = escape(str(data.get("manuscript_title") or "Untitled Clinical Manuscript"))
    fmt = escape(str(data.get("input_format") or "docx").upper())
    design = escape(str(data.get("study_design_detected") or "Clinical Observational Study"))
    mode_raw = str(data.get("review_mode") or "SINGLE_MODEL_DECORRELATED_3_SEAT")
    mode_label = "异源多模型互盲共识" if "MULTI_CLI" in mode_raw else "单模型三层异质去相关协议"
    verdict = escape(str(data.get("overall_verdict") or "Major Reject Risk"))
    verdict_note = escape(str(data.get("verdict_note") or ""))
    pruned = int(data.get("pruned_boilerplate_count") or 0)
    sources = " · ".join(escape(str(s)) for s in (data.get("sources_summary") or ["符号算术源", "盲除叙事席", "反方证伪仲裁"]))

    cards_html: list[str] = []
    for idx, item in enumerate(data.get("findings") or [], start=1):
        sev = str(item.get("severity") or "MAJOR").upper()
        cls = "fatal" if sev == "FATAL" else "major"
        tag_prefix = "Fatal" if sev == "FATAL" else "Major"
        cat = escape(str(item.get("category") or "方法学"))
        margin = escape(str(item.get("margin_note") or f"{tag_prefix} #{idx:02d} · {cat}"))
        corrob = " × ".join(escape(str(c)) for c in (item.get("corroborated_by") or ["独立核验"]))
        cards_html.append(
            f'<article class="card {cls}">'
            f'<div class="card-top"><span class="card-hand">{margin}</span>'
            f'<span class="corrob">{corrob}</span></div>'
            f'<h2>{escape(str(item.get("title") or ""))}</h2>'
            f'<div class="rows">'
            f'<div><strong>拒稿死因</strong>{escape(str(item.get("why_reject") or ""))}</div>'
            f'<div><strong>原文坐标</strong><span class="locator">{escape(str(item.get("evidence") or ""))}</span></div>'
            f'<div><strong>最小止血</strong>{escape(str(item.get("minimal_fix") or ""))}</div>'
            f"</div></article>"
        )

    fixes_li = "".join(f"<li>{escape(str(step))}</li>" for step in (data.get("fix_order") or []))
    return (
        '<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>拒稿死因核验单 · {title}</title>\n<style>{CSS_STYLES}</style>\n</head>\n<body>\n<main>\n"
        f"{BOTANICAL_CORNER_SVG}\n"
        '<div class="eyebrow"><span class="plus-spin">+</span>Pre-Submission Fatal Flaw Audit · Local Zero-Upload</div>\n'
        "<h1>拒稿死因核验单</h1>\n"
        f'<p class="manuscript-meta">稿件：{title} &nbsp;·&nbsp; 输入格式：<code>{fmt}</code> &nbsp;·&nbsp; 识别设计：{design}</p>\n'
        f'<section class="verdict-bar"><span class="lime-pill">{verdict}</span><span>{verdict_note}</span></section>\n'
        f'<div class="source-strip"><span>审稿链路：{escape(mode_label)}（{sources}）</span>'
        f"<span>反方仲裁已剔除套话：{pruned} 条</span></div>\n"
        f'{DOTTED_DIVIDER_SVG}\n'
        '<p class="hand-note">Core rejection triggers — only what truly blocks publication</p>\n'
        f"{WAVY_SVG}\n"
        f'<section class="cards">{"".join(cards_html)}</section>\n'
        f"{DOTTED_DIVIDER_SVG}\n"
        '<section class="fix-box"><p class="hand-note">Before you submit — minimal fix order</p>'
        f"<ol>{fixes_li}</ol></section>\n"
        "<footer><span>本地离线生成 · 原稿 0 字节上传 (0 Bytes Uploaded)</span>"
        "<span>Open-Source Medical Peer-Review Methodology (MIT)</span></footer>\n"
        "</main>\n</body>\n</html>\n"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Render minimalist Xiaoer-style HTML rejection audit report.")
    ap.add_argument("findings_json", type=Path, help="Input findings JSON file")
    ap.add_argument("--out", type=Path, required=True, help="Output standalone HTML path")
    args = ap.parse_args()
    data = json.loads(args.findings_json.read_text(encoding="utf-8"))
    html_out = render_html(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(html_out, encoding="utf-8")
    print(f"Rendered standalone report: {args.out}")


if __name__ == "__main__":
    main()
