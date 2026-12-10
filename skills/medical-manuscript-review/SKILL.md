---
name: medical-manuscript-review
description: >
  Local, zero-upload strict pre-submission peer-review Skill for medical and clinical manuscripts (.docx, .md, .pdf).
  Identifies fatal rejection triggers using symbolic arithmetic verification + multi-CLI blind review (or single-model
  3-seat physically isolated subagent de-correlation) and renders a concise, standalone Xiaoer-style editorial HTML report.
---

# Medical Manuscript Fatal-Flaw Review (Local · Zero-Upload)

A pure-methodology, open-source peer-review Skill that finds **only the 3–5 core defects that actually cause rejection** in clinical and biomedical manuscripts — running 100% locally on your machine with **0 bytes uploaded to external servers**.

## 1. Supported Inputs (`.docx` · `.md` · `.pdf`)

Run the zero-network local parser first to extract section-indexed paragraphs, structured tables, a **narrative-blinded slice** (`Methods + Results + Tables` only), and **Source 0 deterministic arithmetic alerts**:

```bash
python3 <SKILL_DIR>/scripts/parse_manuscript.py /path/to/manuscript.docx --slice blind --out /tmp/ms_blind.json
python3 <SKILL_DIR>/scripts/parse_manuscript.py /path/to/manuscript.docx --slice full  --out /tmp/ms_full.json
```

- **Word (`.docx`)**: Parsed offline via stdlib XML (`word/document.xml`) preserving paragraph & table cell coordinates.
- **Markdown (`.md` / `.txt`)**: Parsed offline preserving headings and pipe tables.
- **PDF (`.pdf`)**: Parsed offline via local `pypdf` / `pymupdf` / macOS native `PDFKit` / `pdftotext` / stdlib stream fallback with `Page N` coordinates.

## 2. Multi-Source & Single-Model De-Correlated Review Protocol

Probe available local CLI model families before launching review seats:

```bash
python3 <SKILL_DIR>/scripts/detect_review_channels.py
```

### Case A — `>= 2` Distinct Model Families Installed (`MULTI_CLI_HETEROGENEOUS`)
Dispatch each seat below to a **different model CLI** as separate processes with zero shared context.

### Case B — Only `1` Model Available (`SINGLE_MODEL_DECORRELATED_3_SEAT`)
**CRITICAL RULE**: Never role-play Reviewer 1, Reviewer 2, and Editor sequentially inside the **same conversation window** (autoregressive anchoring causes later personas to echo the first persona). Instead, decouple errors across **3 orthogonal mechanisms**:

1. **Source 0 — Symbolic Code Auditor (Non-Neural Source)**:
   Read `symbolic_audit` from `/tmp/ms_parsed.json` (checks sample-size `N` drift between prose and table group sums, `OR/HR` 95% CI vs P-value mathematical contradictions, point estimates outside CIs, and `P = 0.000`).
2. **Seat A — Blinded-to-Narrative Methodologist (Isolated Subagent #1)**:
   Spawn a fresh subagent/task with **no conversation history**. Feed it **ONLY** `blind_methods_slice` (`Methods + Results + Tables` — `Introduction` and `Discussion` are physically stripped so the model cannot be charmed by the author's framing) + `<SKILL_DIR>/prompts/seat_a_blind_methods.md`.
3. **Seat B — Claim-to-Evidence Prosecutor (Isolated Subagent #2)**:
   Spawn a second fresh subagent/task with **no conversation history**. Feed it `full_slice` + `<SKILL_DIR>/prompts/seat_b_claim_alignment.md` to catch causal verbs on observational designs, spin between `Results` and `Abstract`, and missing ethics/registration/validation disclosures.
4. **Seat C — Adversarial Falsification Arbiter (Isolated Subagent #3)**:
   Spawn a third fresh subagent/task with `<SKILL_DIR>/prompts/seat_c_devil_arbiter.md`. Pass `symbolic_audit` + Seat A JSON + Seat B JSON + raw coordinate index. Seat C **drops any claim lacking an exact page/paragraph/table coordinate** and **prunes generic boilerplate limitations** already acknowledged by the authors, converging to **3–5 fatal/major findings** in strict JSON (`/tmp/ms_findings.json`).

## 3. Render Minimalist Standalone HTML Report

Generate the single-file, zero-CDN HTML report (styled after Xiaoer's Japanese-editorial `xiaoer-artstudio-design` grammar — breathing whitespace, 3 typographic voices, pastel severity cards, hand-drawn SVG dividers):

```bash
python3 <SKILL_DIR>/scripts/render_xiaoer_report.py /tmp/ms_findings.json --out ./manuscript_fatal_flaw_report.html
```

Reference golden sample: `<SKILL_DIR>/examples/sample_report.html`.

## 4. Non-Negotiable Quality Guardrails

- **No fabrication**: Every finding must cite an exact manuscript coordinate (`Page`, `Section ¶`, or `Table Row`) verifiable in the parsed text.
- **No fluff**: Do not pad reports with copy-editing nitpicks or generic "multi-center RCT needed" clichés. If a manuscript has only 2 real flaws, report only 2.
- **Zero telemetry / zero marketing**: Never upload manuscript text over the network and never inject commercial links or promotional text into reports.
