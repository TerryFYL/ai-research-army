#!/usr/bin/env python3
"""Local zero-network multi-CLI channel detector & single-model de-correlated subagent planner."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

KNOWN_CLIS: tuple[tuple[str, str, str], ...] = (
    ("claude", "anthropic_claude", "claude -p"),
    ("codex", "openai_gpt", "codex exec --sandbox read-only"),
    ("gemini", "google_gemini", "gemini -p"),
    ("mcode", "minimax", "mcode exec --input -"),
    ("zcode", "zhipu_glm", "zcode -p"),
)


def detect_channels(custom_path: str | None = None) -> dict[str, Any]:
    discovered: list[dict[str, str]] = []
    families: list[str] = []
    for binary, family, invoke_hint in KNOWN_CLIS:
        resolved = shutil.which(binary, path=custom_path)
        if resolved:
            discovered.append({"binary": binary, "family": family, "path": resolved, "invoke_hint": invoke_hint})
            if family not in families:
                families.append(family)

    if len(families) >= 2:
        mode = "MULTI_CLI_HETEROGENEOUS"
        rationale = (
            f"检测到 {len(families)} 个异源模型家族 ({', '.join(families)})："
            "由不同模型家族分别独立承担『盲除叙事方法学席』、『全稿证据—主张席』与『反方证伪仲裁席』。"
        )
    else:
        mode = "SINGLE_MODEL_DECORRELATED_3_SEAT"
        rationale = (
            "当前环境仅检测到单一模型宿主：启用『三层异质去相关协议』——"
            "① Python 符号算术源（非神经网络异质源）+ "
            "② 物理独立子代理上下文（Seat A 物理切除 Intro/Discussion 防叙事顺从 vs Seat B 全稿越界核查，禁止同一会话扮演多角色）+ "
            "③ 独立反方证伪仲裁子代理（剔除无精确坐标的套话）。"
        )

    prompts_dir = Path(__file__).resolve().parent.parent / "prompts"
    seats = [
        {
            "seat_id": "source_0_symbolic",
            "isolation": "separate_python_process",
            "input_slice": "raw_manuscript (.docx/.md/.pdf)",
            "focus": "表文样本量 N 跳变、OR/HR 置信区间与 P 值数学矛盾、P 值越界、图表孤儿引用",
        },
        {
            "seat_id": "seat_a_blind_methods",
            "isolation": "fresh_subagent_or_cli_process_no_shared_history",
            "input_slice": "blind_methods_slice (仅 Methods + Results + Tables，物理剥离 Intro/Discussion)",
            "prompt_file": str(prompts_dir / "seat_a_blind_methods.md"),
            "assigned_family": families[0] if families else "host_subagent_isolated_1",
        },
        {
            "seat_id": "seat_b_claim_alignment",
            "isolation": "fresh_subagent_or_cli_process_no_shared_history",
            "input_slice": "full_slice (Abstract + Intro + Methods + Results + Discussion + Tables)",
            "prompt_file": str(prompts_dir / "seat_b_claim_alignment.md"),
            "assigned_family": families[1] if len(families) >= 2 else "host_subagent_isolated_2",
        },
        {
            "seat_id": "seat_c_devil_arbiter",
            "isolation": "fresh_subagent_or_cli_process_no_shared_history",
            "input_slice": "symbolic_audit + seat_a_json + seat_b_json + coordinate_index",
            "prompt_file": str(prompts_dir / "seat_c_devil_arbiter.md"),
            "assigned_family": families[2] if len(families) >= 3 else (families[0] if families else "host_subagent_isolated_3"),
        },
    ]
    orthogonality_checks = {
        "context_sharing_allowed": False,
        "seat_a_sees_intro_or_discussion": False,
        "seat_b_checks_cross_section_overreach": True,
        "seat_c_requires_exact_locator_or_drops": True,
        "symbolic_engine_independent_of_llm": True,
    }
    return {
        "review_mode": mode,
        "distinct_model_families": families,
        "discovered_clis": discovered,
        "rationale": rationale,
        "execution_seats": seats,
        "orthogonality_verification": orthogonality_checks,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Detect local review CLIs & output de-correlated isolation plan.")
    ap.add_argument("--out", type=Path, help="Optional JSON output file")
    args = ap.parse_args()
    plan = detect_channels()
    rendered = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
