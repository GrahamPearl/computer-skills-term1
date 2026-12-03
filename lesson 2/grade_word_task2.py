import re
import sys
import zipfile
from pathlib import Path
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml import parse_xml
from docx.oxml.ns import qn


def check_margins(doc: Document) -> bool:
    """Return True if Narrow margins (~0.5 inches) are configured on any section."""
    for sec in doc.sections:
        margins = [
            sec.top_margin.inches,
            sec.bottom_margin.inches,
            sec.left_margin.inches,
            sec.right_margin.inches,
        ]
        if all(abs(m - 0.5) < 0.08 for m in margins):
            return True
    return False


def check_orientation(doc: Document) -> bool:
    """Return True if Landscape orientation is applied."""
    return any(sec.orientation == WD_ORIENT.LANDSCAPE for sec in doc.sections)


def check_paragraph_spacing_indent(doc: Document) -> bool:
    """Return True if the body paragraph has both an indent and spacing before/after."""
    for p in doc.paragraphs:
        if "artificial intelligence tools" in p.text.lower():
            pf = p.paragraph_format
            has_indent = (pf.left_indent is not None and pf.left_indent.inches > 0.05) or (
                pf.right_indent is not None and pf.right_indent.inches > 0.05
            )
            has_spacing = (pf.space_after is not None and pf.space_after.pt >= 6) or (
                pf.space_before is not None and pf.space_before.pt >= 6
            )
            if has_indent and has_spacing:
                return True
    return False


def check_page_or_section_break(doc: Document) -> bool:
    """Return True if an explicit page break (<w:br w:type='page'/>) or section break exists."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    for br in doc.element.body.findall(".//w:br", namespaces=ns):
        if br.get(qn("w:type")) == "page":
            return True
    return len(doc.sections) > 1


def check_footnote(file_path: Path) -> tuple[bool, bool]:
    """Inspect word/document.xml and word/footnotes.xml for footnote reference and text."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    has_ref = False
    has_text = False
    with zipfile.ZipFile(file_path, "r") as zf:
        if "word/document.xml" in zf.namelist():
            doc_xml = parse_xml(zf.read("word/document.xml"))
            refs = [
                el
                for el in doc_xml.findall(".//w:footnoteReference", namespaces=ns)
                if int(el.get(qn("w:id"), "0")) > 0
            ]
            has_ref = len(refs) > 0
        if "word/footnotes.xml" in zf.namelist():
            fn_xml = zf.read("word/footnotes.xml").decode("utf-8", errors="ignore").lower()
            if "always double-check" in fn_xml or "dates, numbers" in fn_xml:
                has_text = True
    return has_ref, has_text


def check_reference_element(file_path: Path) -> bool:
    """Inspect OpenXML for Citation, Bibliography, Table of Contents, or Caption fields."""
    with zipfile.ZipFile(file_path, "r") as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8", errors="ignore").upper()
        if any(k in doc_xml for k in ("CITATION", "BIBLIOGRAPHY", "TOC", "SEQ FIGURE", "SEQ TABLE")):
            return True
        for name in zf.namelist():
            if name.startswith("customXml/item") and name.endswith(".xml"):
                content = zf.read(name).decode("utf-8", errors="ignore").lower()
                if "bibliography" in content or "digital literacy guide" in content:
                    return True
    return False


def grade_document(file_path: Path, award_server_bonus: bool = False) -> dict:
    scores = {
        "file_setup": 0,      # / 2
        "text_entry": 0,      # / 4
        "layout_tab": 0,      # / 10
        "references_tab": 0,  # / 5
        "server_bonus": 4 if award_server_bonus else 0,  # / 4
    }
    feedback = []

    if not file_path.exists() or file_path.suffix.lower() != ".docx":
        return {
            "total": 0,
            "max_auto": 21,
            "max_total": 25,
            "scores": scores,
            "feedback": ["File missing or not a valid .docx document (0/2)."],
        }

    pattern = re.compile(r"^WordTask2_[A-Za-z\-]+_[A-Za-z\-]+$", re.IGNORECASE)
    if pattern.match(file_path.stem):
        scores["file_setup"] = 2
        feedback.append(f"Filename '{file_path.name}' matches required pattern (+2/2).")
    else:
        scores["file_setup"] = 1
        feedback.append(
            f"Valid .docx file, but filename '{file_path.name}' does not match WordTask2_Surname_Name (+1/2)."
        )

    doc = Document(file_path)
    non_empty = [p for p in doc.paragraphs if p.text.strip()]
    full_text = "\n".join(p.text.strip() for p in non_empty).lower()

    # 2. Text Entry & Structure (4 marks)
    checks = [
        "smart fact-checking & ai study habits in 2027" in full_text,
        "artificial intelligence tools" in full_text and "invent facts" in full_text,
        "quick verification checklist" in full_text,
        "compare at least two reliable sources" in full_text,
    ]
    c_score = sum(checks)
    text_pts = round((c_score / 4) * 2)
    scores["text_entry"] += text_pts
    feedback.append(f"Text content check: {c_score}/4 key sections found (+{text_pts}/2).")

    if len(non_empty) >= 5:
        scores["text_entry"] += 2
        feedback.append("Clean paragraph separation detected (+2/2).")
    elif len(non_empty) >= 3:
        scores["text_entry"] += 1
        feedback.append("Partial paragraph separation detected (+1/2).")
    else:
        feedback.append("Missing clear paragraph breaks (+0/2).")

    # 3. Layout Tab Settings (10 marks)
    if check_margins(doc):
        scores["layout_tab"] += 2
        feedback.append("Layout -> Margins set to Narrow (+2/2).")
    else:
        feedback.append("Layout -> Narrow Margins not detected (+0/2).")

    if check_orientation(doc):
        scores["layout_tab"] += 2
        feedback.append("Layout -> Orientation set to Landscape (+2/2).")
    else:
        feedback.append("Layout -> Landscape Orientation not detected (+0/2).")

    if check_paragraph_spacing_indent(doc):
        scores["layout_tab"] += 3
        feedback.append("Layout -> Body Paragraph Indent & Spacing After applied (+3/3).")
    else:
        feedback.append("Layout -> Body Paragraph Indent and/or Spacing After missing (+0/3).")

    if check_page_or_section_break(doc):
        scores["layout_tab"] += 3
        feedback.append("Layout -> Page or Section Break applied before checklist (+3/3).")
    else:
        feedback.append("Layout -> Page or Section Break not detected (+0/3).")

    # 4. References Tab Settings (5 marks)
    fn_ref, fn_txt = check_footnote(file_path)
    if fn_ref and fn_txt:
        scores["references_tab"] += 3
        feedback.append("References -> Footnote reference + expected text verified (+3/3).")
    elif fn_ref:
        scores["references_tab"] += 2
        feedback.append("References -> Footnote reference inserted, text differs from prompt (+2/3).")
    else:
        feedback.append("References -> Footnote not detected (+0/3).")

    if check_reference_element(file_path):
        scores["references_tab"] += 2
        feedback.append("References -> Citation / Bibliography / TOC / Caption verified (+2/2).")
    else:
        feedback.append("References -> Citation / Bibliography / TOC element not detected (+0/2).")

    auto_total = (
        scores["file_setup"]
        + scores["text_entry"]
        + scores["layout_tab"]
        + scores["references_tab"]
    )
    return {
        "total": auto_total + scores["server_bonus"],
        "max_auto": 21,
        "max_total": 25,
        "scores": scores,
        "feedback": feedback,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python grade_word_task2.py WordTask2_Surname_Name.docx")
        sys.exit(1)

    target = Path(sys.argv[1])
    res = grade_document(target, award_server_bonus=False)

    print(f"\n=== Marking Report: {target.name} ===")
    for item in res["feedback"]:
        print(f"- {item}")
    print("\nSection Totals (Automated):")
    for k, v in res["scores"].items():
        if k != "server_bonus":
            print(f"  {k}: {v}")
    print(f"\nAutomated Score: {res['total']} / {res['max_auto']} (4 marks reserved for server submission check)")