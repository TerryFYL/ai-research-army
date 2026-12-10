#!/usr/bin/env python3
"""Offline zero-upload parser & symbolic arithmetic auditor for .docx, .md, and .pdf manuscripts.

Security invariant: ZERO network modules (no urllib, requests, httpx, or socket).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any
from zipfile import ZipFile

WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

SECTION_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Abstract", ("abstract", "summary", "摘要")),
    ("Introduction", ("introduction", "background", "引言", "背景")),
    ("Methods", ("methods", "materials and methods", "methodology", "study design", "participants", "patients and methods", "方法", "对象与方法", "研究方法")),
    ("Results", ("results", "findings", "结果")),
    ("Discussion", ("discussion", "讨论")),
    ("Limitations", ("limitations", "strengths and limitations", "局限性")),
    ("Conclusions", ("conclusion", "conclusions", "结论")),
    ("Declarations", ("declarations", "ethics", "ethical approval", "funding", "competing interests", "data availability", "伦理", "声明", "利益冲突")),
    ("References", ("references", "bibliography", "参考文献")),
)


def detect_heading(line: str) -> str | None:
    cleaned = re.sub(r"^[#\d.\sIⅤVⅩX()（）-]+", "", line.strip()).rstrip(":：").strip().lower()
    if not cleaned or len(cleaned) > 52:
        return None
    for canonical, aliases in SECTION_PATTERNS:
        if cleaned in aliases:
            return canonical
    return None


def parse_markdown_text(text: str) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    lines = text.splitlines()
    title = ""
    paragraphs: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    current_sec = "Preamble"
    sec_counts: dict[str, int] = {}
    t_idx = 0
    i = 0
    while i < len(lines):
        raw = lines[i].strip()
        if not raw:
            i += 1
            continue
        if not title and current_sec == "Preamble" and not raw.startswith("|"):
            title = raw.lstrip("#").strip()
        if raw.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*[-:]+", lines[i + 1].strip()):
            t_idx += 1
            t_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                t_lines.append(lines[i].strip())
                i += 1
            rows = [[c.strip() for c in r.strip("|").split("|")] for k, r in enumerate(t_lines) if k != 1]
            tables.append({"table_id": f"Table {t_idx}", "headers": rows[0] if rows else [], "rows": rows[1:]})
            continue
        maybe = detect_heading(raw)
        if maybe and (raw.startswith("#") or len(raw.split()) <= 7):
            current_sec = maybe
            i += 1
            continue
        sec_counts[current_sec] = sec_counts.get(current_sec, 0) + 1
        paragraphs.append(
            {
                "section": current_sec,
                "index": sec_counts[current_sec],
                "locator": f"{current_sec} ¶{sec_counts[current_sec]}",
                "text": raw,
            }
        )
        i += 1
    return title or "Untitled Manuscript", paragraphs, tables


def parse_docx_file(path: Path) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    with ZipFile(path) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find(f"{WORD_NS}body")
    if body is None:
        raise ValueError("DOCX missing word/body")

    title = ""
    current_sec = "Preamble"
    sec_counts: dict[str, int] = {}
    paragraphs: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    t_idx = 0

    for child in list(body):
        if child.tag == f"{WORD_NS}p":
            txt = "".join(t.text or "" for t in child.iter(f"{WORD_NS}t")).strip()
            if not txt:
                continue
            if not title and current_sec == "Preamble":
                title = txt
            maybe = detect_heading(txt)
            if maybe and len(txt.split()) <= 7:
                current_sec = maybe
                continue
            sec_counts[current_sec] = sec_counts.get(current_sec, 0) + 1
            paragraphs.append(
                {
                    "section": current_sec,
                    "index": sec_counts[current_sec],
                    "locator": f"{current_sec} ¶{sec_counts[current_sec]}",
                    "text": txt,
                }
            )
        elif child.tag == f"{WORD_NS}tbl":
            t_idx += 1
            matrix: list[list[str]] = []
            for row in child.findall(f"{WORD_NS}tr"):
                cells = [
                    re.sub(r"\s+", " ", "".join(t.text or "" for t in tc.iter(f"{WORD_NS}t")).strip())
                    for tc in row.findall(f"{WORD_NS}tc")
                ]
                if any(cells):
                    matrix.append(cells)
            if matrix:
                tables.append({"table_id": f"Table {t_idx}", "headers": matrix[0], "rows": matrix[1:]})
    return title or path.stem, paragraphs, tables


def _extract_pdf_pages_offline(path: Path) -> tuple[list[str], str]:
    # 1. pypdf / PyPDF2 if installed
    for mod_name in ("pypdf", "PyPDF2"):
        try:
            mod = __import__(mod_name)
            reader = mod.PdfReader(str(path))
            pages = [(page.extract_text() or "").strip() for page in reader.pages]
            if any(pages):
                return pages, mod_name
        except (ImportError, OSError, ValueError, AttributeError):
            continue

    # 2. PyMuPDF (fitz) if installed
    try:
        fitz = __import__("fitz")
        doc = fitz.open(str(path))
        pages = [page.get_text("text").strip() for page in doc]
        if any(pages):
            return pages, "pymupdf"
    except (ImportError, OSError, ValueError, AttributeError, RuntimeError):
        fitz = None

    # 3. macOS built-in Quartz PDFKit via JXA osascript (zero pip dependencies)
    if sys.platform == "darwin" and shutil.which("osascript"):
        jxa = (
            'ObjC.import("Foundation"); ObjC.import("Quartz");'
            "function run(argv){"
            "var u=$.NSURL.fileURLWithPath($(argv[0]));"
            "var d=$.PDFDocument.alloc.initWithURL(u);"
            "if(!d) return JSON.stringify([]);"
            "var n=d.pageCount, out=[];"
            "for(var i=0;i<n;i++){var s=d.pageAtIndex(i).string; out.push(s?ObjC.unwrap(s):'');}"
            "return JSON.stringify(out);}"
        )
        proc = subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa, str(path.resolve())], check=False, capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout.strip():
            pages = [p.strip() for p in json.loads(proc.stdout.strip())]
            if any(pages):
                return pages, "macos_pdfkit"

    # 4. Poppler pdftotext CLI if installed
    if shutil.which("pdftotext"):
        proc = subprocess.run(["pdftotext", str(path), "-"], check=False, capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout.strip():
            return [p.strip() for p in proc.stdout.split("\f") if p.strip()], "pdftotext"

    # 5. Pure-stdlib PDF stream parser fallback (handles uncompressed & FlateDecode text streams)
    raw = path.read_bytes()
    chunks: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.DOTALL):
        blob = m.group(1)
        try:
            blob = zlib.decompress(blob)
        except zlib.error:
            blob = m.group(1)
        for lit in re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", blob):
            chunks.append(lit.replace(rb"\(", b"(").replace(rb"\)", b")").decode("latin-1", errors="ignore"))
        for arr in re.findall(rb"\[(.*?)\]\s*TJ", blob, re.DOTALL):
            parts = [p.decode("latin-1", errors="ignore") for p in re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)", arr)]
            if parts:
                chunks.append("".join(parts))
    if chunks:
        return ["\n".join(chunks)], "stdlib_pdf_stream"
    raise ValueError("Unable to extract text from PDF locally (install pypdf or pdftotext for scanned/complex PDFs)")


def parse_pdf_file(path: Path) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]], str]:
    pages, engine = _extract_pdf_pages_offline(path)
    title = ""
    current_sec = "Preamble"
    sec_counts: dict[str, int] = {}
    paragraphs: list[dict[str, Any]] = []
    for p_num, page_text in enumerate(pages, start=1):
        for raw_line in page_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if not title and current_sec == "Preamble":
                title = line
            maybe = detect_heading(line)
            if maybe and len(line.split()) <= 7:
                current_sec = maybe
                continue
            sec_counts[current_sec] = sec_counts.get(current_sec, 0) + 1
            paragraphs.append(
                {
                    "section": current_sec,
                    "index": sec_counts[current_sec],
                    "page": p_num,
                    "locator": f"Page {p_num} · {current_sec} ¶{sec_counts[current_sec]}",
                    "text": line,
                }
            )
    return title or path.stem, paragraphs, [], engine


def run_symbolic_audit(paragraphs: list[dict[str, Any]], tables: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministic symbolic checks independent of any LLM (Source 0)."""
    alerts: list[dict[str, str]] = []
    n_mentions: list[dict[str, Any]] = []

    for p in paragraphs:
        txt = p["text"]
        loc = p["locator"]
        for m_n in re.finditer(r"\b(?:N|n|total of|enrolled|included)\s*[=:]?\s*(\d{2,6})\b", txt):
            n_mentions.append({"locator": loc, "section": p["section"], "n": int(m_n.group(1)), "snippet": txt[:100]})

        for m_p in re.finditer(r"\b[Pp]\s*([=<>])\s*(\d+\.\d+)\b", txt):
            op, val_s = m_p.group(1), m_p.group(2)
            val = float(val_s)
            if op == "=" and val == 0.0:
                alerts.append({"code": "INVALID_ZERO_P_VALUE", "locator": loc, "detail": f"报告了数学不可能的精确零值 P = {val_s}（应写 P < 0.001）"})
            elif val > 1.0:
                alerts.append({"code": "IMPOSSIBLE_P_GT_1", "locator": loc, "detail": f"P 值越界 (>1): P {op} {val_s}"})

        # Ratio estimate (OR/HR/RR) CI vs P-value consistency check (supports both `OR 1.42 (95% CI ...)` and `OR = 1.42, 95% CI ...`)
        for m_est in re.finditer(
            r"\b(OR|HR|RR|aOR|aHR)\s*[=:]?\s*(\d+\.\d+)\s*(?:\(\s*|\s*,\s*)(?:95%\s*CI[:\s]*)?(\d+\.\d+)\s*(?:[-–—]|to)\s*(\d+\.\d+)\s*\)?"
            r"(?:[^.;\n]{0,35}?\b[Pp]\s*([=<>])\s*(\d+\.\d+))?",
            txt,
        ):
            kind, est_s, lo_s, hi_s, p_op, p_s = m_est.groups()
            est, lo, hi = float(est_s), float(lo_s), float(hi_s)
            if not (lo <= est <= hi):
                alerts.append({"code": "ESTIMATE_OUTSIDE_CI", "locator": loc, "detail": f"{kind}={est_s} 落在其自身置信区间 [{lo_s}, {hi_s}] 之外"})
            if p_s is not None:
                pv = float(p_s)
                crosses_null = lo <= 1.0 <= hi
                is_sig = (p_op == "<" and pv <= 0.05) or (p_op == "=" and pv < 0.05)
                if crosses_null and is_sig:
                    alerts.append(
                        {
                            "code": "CI_CROSSES_NULL_BUT_P_SIG",
                            "locator": loc,
                            "detail": f"{kind}={est_s} (95% CI {lo_s}–{hi_s}) 跨过无效线 1.0，但同时标注显著 P {p_op} {p_s}",
                        }
                    )

    # Check table group n sums & table cell CI/P contradictions
    for tbl in tables:
        tid = tbl["table_id"]
        header_ns = [int(m) for h in tbl["headers"] for m in re.findall(r"[Nn]\s*=\s*(\d+)", h)]
        if len(header_ns) >= 2:
            n_mentions.append({"locator": f"{tid} headers", "section": "Tables", "group_ns": header_ns, "sum_group_n": sum(header_ns)})
        for r_i, row in enumerate(tbl["rows"], start=1):
            joined = " | ".join(row)
            loc = f"{tid}, Row {r_i}"
            for m_est in re.finditer(r"(\d+\.\d+)\s*\(\s*(\d+\.\d+)\s*[-–—]\s*(\d+\.\d+)\s*\)", joined):
                est, lo, hi = float(m_est.group(1)), float(m_est.group(2)), float(m_est.group(3))
                if not (lo <= est <= hi):
                    alerts.append({"code": "TABLE_ESTIMATE_OUTSIDE_CI", "locator": loc, "detail": f"表格点估计 {est} 落在区间 [{lo}, {hi}] 之外"})
                m_p_cell = re.search(r"(?:^|\|\s*)(0\.\d+|<0\.001)\s*(?:\||$)", joined)
                if m_p_cell and not m_p_cell.group(1).startswith("<"):
                    pv = float(m_p_cell.group(1))
                    if (lo <= 1.0 <= hi) and pv < 0.05:
                        alerts.append(
                            {
                                "code": "TABLE_CI_P_CONTRADICTION",
                                "locator": loc,
                                "detail": f"表格区间 ({lo}–{hi}) 跨过 1.0，同行 P={pv} 却 <0.05，疑似抄表错行或统计量不匹配",
                            }
                        )

    declared_totals = {item["n"] for item in n_mentions if "n" in item and item["section"] in {"Abstract", "Results"}}
    for item in n_mentions:
        if "sum_group_n" in item and declared_totals and item["sum_group_n"] not in declared_totals:
            alerts.append(
                {
                    "code": "SAMPLE_SIZE_DENOMINATOR_DRIFT",
                    "locator": item["locator"],
                    "detail": f"表格各组样本量之和 ({item['group_ns']} -> {item['sum_group_n']}) 与正文/摘要声明总样本量 {sorted(declared_totals)} 不一致",
                }
            )

    return {"sample_size_traces": n_mentions, "symbolic_alerts": alerts, "alerts_count": len(alerts)}


def parse_any_manuscript(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    raw_bytes = path.read_bytes()
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    engine = "native_stdlib"
    if suffix in {".md", ".markdown", ".txt"}:
        title, paragraphs, tables = parse_markdown_text(raw_bytes.decode("utf-8-sig"))
        fmt = "md"
    elif suffix == ".docx":
        title, paragraphs, tables = parse_docx_file(path)
        fmt = "docx"
    elif suffix == ".pdf":
        title, paragraphs, tables, engine = parse_pdf_file(path)
        fmt = "pdf"
    else:
        raise ValueError(f"Unsupported input format {suffix!r}; supported: .docx, .md, .pdf")

    blind_paras = [p for p in paragraphs if p["section"] in {"Methods", "Results"}]
    symbolic = run_symbolic_audit(paragraphs, tables)
    return {
        "manuscript_title": title,
        "source_filename": path.name,
        "input_format": fmt,
        "extractor_engine": engine,
        "sha256": sha256_hex,
        "network_upload_bytes": 0,
        "stats": {
            "paragraph_count": len(paragraphs),
            "table_count": len(tables),
            "sections_detected": list(dict.fromkeys(p["section"] for p in paragraphs)),
        },
        "symbolic_audit": symbolic,
        "blind_methods_slice": {
            "notice": "Introduction, Preamble/Authors, and Discussion physically stripped to prevent narrative sycophancy.",
            "paragraphs": blind_paras,
            "tables": tables,
        },
        "full_slice": {"paragraphs": paragraphs, "tables": tables},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Offline zero-upload manuscript parser (.docx / .md / .pdf).")
    ap.add_argument("input", type=Path, help="Local path to .docx, .md, or .pdf manuscript")
    ap.add_argument("--slice", choices=("all", "blind", "full"), default="all", help="Output physical slice for isolated seat")
    ap.add_argument("--out", type=Path, help="Optional output JSON path")
    args = ap.parse_args()
    payload = parse_any_manuscript(args.input)
    if args.slice == "blind":
        payload = {k: payload[k] for k in ("manuscript_title", "input_format", "symbolic_audit", "blind_methods_slice")}
    elif args.slice == "full":
        payload = {k: payload[k] for k in ("manuscript_title", "input_format", "symbolic_audit", "full_slice")}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
