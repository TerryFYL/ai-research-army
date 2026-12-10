#!/usr/bin/env python3
"""Build 100% synthetic .md, .docx, and .pdf clinical manuscript fixtures using pure Python stdlib."""
from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

BASE = Path(__file__).resolve().parent / "synthetic_inputs"

MD_CONTENT = """# Triglyceride-Glucose Index and Incident Carotid Plaque in Adults: A Cross-Sectional Study

## Abstract
Background: Insulin resistance is linked to atherosclerosis.
Methods: We enrolled a total of 412 adults during a single routine health checkup in 2025.
Results: Higher TyG index was associated with plaque (OR = 1.42, 95% CI: 0.94-2.15, P = 0.018).
Conclusions: Lowering the TyG index prevents carotid plaque formation in clinical practice.

## Introduction
Carotid plaque is a well-known marker of subclinical atherosclerosis.

## Methods
This cross-sectional survey included adults attending an annual checkup. Logistic regression adjusted for age and sex.

## Results
A total of 412 participants were analyzed. Subgroup regression had P = 0.000.

| Variable | Plaque (n = 186) | No Plaque (n = 214) | P value |
| --- | --- | --- | --- |
| Diabetes OR (95% CI) | 1.42 (0.94-2.15) | 1.00 (Ref) | 0.018 |

## Discussion
Our study proves that reducing TyG prevents incident carotid plaque.
"""


def _build_minimal_docx(path: Path) -> None:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    paras = [
        "Triglyceride-Glucose Index and Incident Carotid Plaque: A Cross-Sectional Study",
        "Abstract",
        "We enrolled N = 412 adults in a single checkup. OR = 1.42 (95% CI: 0.94-2.15), P = 0.018. Lowering TyG prevents plaque.",
        "Introduction",
        "Narrative framing that sounds persuasive.",
        "Methods",
        "Single-timepoint cross-sectional checkup.",
        "Results",
        "Final analysis included N = 412 adults.",
        "Discussion",
        "Lowering TyG prevents carotid plaque.",
    ]
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    p_xml = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paras)
    tbl_xml = (
        "<w:tbl>"
        "<w:tr><w:tc><w:p><w:r><w:t>Group</w:t></w:r></w:p></w:tc>"
        "<w:tc><w:p><w:r><w:t>Plaque (n = 186)</w:t></w:r></w:p></w:tc>"
        "<w:tc><w:p><w:r><w:t>Control (n = 214)</w:t></w:r></w:p></w:tc></w:tr>"
        "<w:tr><w:tc><w:p><w:r><w:t>Diabetes</w:t></w:r></w:p></w:tc>"
        "<w:tc><w:p><w:r><w:t>1.42 (0.94-2.15)</w:t></w:r></w:p></w:tc>"
        "<w:tc><w:p><w:r><w:t>0.018</w:t></w:r></w:p></w:tc></w:tr>"
        "</w:tbl>"
    )
    doc_xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{w_ns}"><w:body>{p_xml}{tbl_xml}</w:body></w:document>'
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)


def _build_minimal_pdf(path: Path) -> None:
    lines = [
        "Triglyceride-Glucose Index and Carotid Plaque: A Cross-Sectional Study",
        "Abstract",
        "We enrolled N = 412 adults. Subgroup OR = 1.42 (95% CI: 0.94-2.15), P = 0.018.",
        "Introduction",
        "Persuasive background story.",
        "Methods",
        "Cross-sectional single visit design.",
        "Results",
        "Analysis included N = 412 participants with P = 0.000.",
        "Discussion",
        "Lowering TyG prevents plaque.",
    ]
    tj_ops = " T* ".join(f"({line.replace('(', '\\(').replace(')', '\\)')}) Tj" for line in lines)
    stream = f"BT /F1 11 Tf 50 750 Td 16 TL {tj_ops} ET".encode("ascii")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream\nendobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    path.write_bytes(bytes(out))


def build_all() -> list[Path]:
    BASE.mkdir(parents=True, exist_ok=True)
    md_p = BASE / "synthetic_study.md"
    docx_p = BASE / "synthetic_study.docx"
    pdf_p = BASE / "synthetic_study.pdf"
    md_p.write_text(MD_CONTENT, encoding="utf-8")
    _build_minimal_docx(docx_p)
    _build_minimal_pdf(pdf_p)
    return [md_p, docx_p, pdf_p]


if __name__ == "__main__":
    for fp in build_all():
        print(fp)
