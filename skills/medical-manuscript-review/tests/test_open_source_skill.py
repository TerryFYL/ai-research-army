"""Automated verification suite for the open-source medical-manuscript-review Skill."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_ROOT))

from examples.build_synthetic_inputs import build_all
from scripts.detect_review_channels import detect_channels
from scripts.parse_manuscript import parse_any_manuscript
from scripts.render_xiaoer_report import render_html

FORBIDDEN_NETWORK_MODULES = {"urllib", "urllib3", "requests", "httpx", "aiohttp", "socket", "ftplib"}
FORBIDDEN_MARKETING_TOKENS = (
    "扫码支付",
    "付费解锁",
    "立即购买",
    "限时优惠",
    "点击购买",
)


def test_three_formats_offline_parse_and_symbolic_audit() -> None:
    md_p, docx_p, pdf_p = build_all()

    for path, expected_fmt in ((md_p, "md"), (docx_p, "docx"), (pdf_p, "pdf")):
        parsed = parse_any_manuscript(path)
        assert parsed["input_format"] == expected_fmt
        assert parsed["network_upload_bytes"] == 0
        # Blind slice MUST physically strip Introduction and Discussion
        blind_secs = {p["section"] for p in parsed["blind_methods_slice"]["paragraphs"]}
        assert "Introduction" not in blind_secs
        assert "Discussion" not in blind_secs
        assert "Methods" in blind_secs and "Results" in blind_secs

        codes = {a["code"] for a in parsed["symbolic_audit"]["symbolic_alerts"]}
        assert "CI_CROSSES_NULL_BUT_P_SIG" in codes
        if expected_fmt in {"md", "docx"}:
            assert "SAMPLE_SIZE_DENOMINATOR_DRIFT" in codes


def test_multi_cli_and_single_model_decorrelation_routing(tmp_path: Path) -> None:
    # Empty PATH -> forces SINGLE_MODEL_DECORRELATED_3_SEAT fallback
    single = detect_channels(custom_path=str(tmp_path))
    assert single["review_mode"] == "SINGLE_MODEL_DECORRELATED_3_SEAT"
    assert single["orthogonality_verification"]["context_sharing_allowed"] is False
    assert single["orthogonality_verification"]["seat_a_sees_intro_or_discussion"] is False
    assert len(single["execution_seats"]) == 4

    # Simulated 2 distinct CLIs -> triggers MULTI_CLI_HETEROGENEOUS
    for name in ("claude", "codex"):
        stub = tmp_path / name
        stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        stub.chmod(0o755)
    multi = detect_channels(custom_path=str(tmp_path))
    assert multi["review_mode"] == "MULTI_CLI_HETEROGENEOUS"
    assert set(multi["distinct_model_families"]) == {"anthropic_claude", "openai_gpt"}


def test_zero_network_zero_proprietary_data_and_zero_marketing() -> None:
    for py_file in (SKILL_ROOT / "scripts").glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in FORBIDDEN_NETWORK_MODULES
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in FORBIDDEN_NETWORK_MODULES

    for fpath in SKILL_ROOT.rglob("*"):
        rel_parts = fpath.relative_to(SKILL_ROOT).parts
        if (
            not fpath.is_file()
            or any(p.startswith(".") or p == "__pycache__" for p in rel_parts)
            or fpath.suffix in {".docx", ".pdf", ".pyc"}
            or fpath.name == "test_open_source_skill.py"
        ):
            continue
        txt = fpath.read_text(encoding="utf-8")
        for banned in FORBIDDEN_MARKETING_TOKENS:
            assert banned.lower() not in txt.lower(), f"Found banned token {banned!r} in {fpath}"


def test_xiaoer_html_report_zero_external_links_and_concise() -> None:
    sample_json = SKILL_ROOT / "examples" / "sample_findings.json"
    html = render_html(json.loads(sample_json.read_text(encoding="utf-8")))
    out_html = SKILL_ROOT / "examples" / "sample_report.html"
    assert out_html.is_file()
    assert out_html.read_text(encoding="utf-8") == html
    # Strictly zero external http(s):// CDN / stylesheet / font / tracking URLs
    assert not re.search(r"https?://", html, re.IGNORECASE)
    assert "--cherry: #FFE5E5" in html and "--lime: #c8ff00" in html
    assert "拒稿死因核验单" in html and "Fatal #01" in html
