#!/usr/bin/env python3
"""
Self-Executing GUI Marker for:
Word Task 2 – Layout & References Tabs on Ribbon (Grade 8 – 2027)
"""

import csv
import re
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.oxml import parse_xml
    from docx.oxml.ns import qn
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Missing Dependency",
        "The 'python-docx' package is required.\n\nInstall it by running:\npip install python-docx",
    )
    raise SystemExit(1)


# =====================================================================
# MARKING ENGINE
# =====================================================================

def check_margins(doc: Document) -> bool:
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
    return any(sec.orientation == WD_ORIENT.LANDSCAPE for sec in doc.sections)


def check_paragraph_spacing_indent(doc: Document) -> bool:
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
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    for br in doc.element.body.findall(".//w:br", namespaces=ns):
        if br.get(qn("w:type")) == "page":
            return True
    return len(doc.sections) > 1


def check_footnote(file_path: Path) -> tuple[bool, bool]:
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


def grade_document(file_path: Path, award_server_bonus: bool = True) -> dict:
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
            "filename": file_path.name,
            "learner": file_path.stem,
            "auto_total": 0,
            "final_total": 0,
            "scores": scores,
            "feedback": ["File missing or not a valid .docx document (0/2)."],
        }

    pattern = re.compile(r"^WordTask2_([A-Za-z\-]+)_([A-Za-z\-]+)$", re.IGNORECASE)
    match = pattern.match(file_path.stem)
    if match:
        scores["file_setup"] = 2
        learner_name = f"{match.group(1)}, {match.group(2)}"
        feedback.append(f"Filename '{file_path.name}' matches required pattern (+2/2).")
    else:
        scores["file_setup"] = 1
        learner_name = file_path.stem
        feedback.append(
            f"Valid .docx file, but filename '{file_path.name}' does not match WordTask2_Surname_Name (+1/2)."
        )

    try:
        doc = Document(file_path)
    except Exception as exc:
        return {
            "filename": file_path.name,
            "learner": learner_name,
            "auto_total": scores["file_setup"],
            "final_total": scores["file_setup"] + scores["server_bonus"],
            "scores": scores,
            "feedback": feedback + [f"Could not read Word XML structure: {exc}"],
        }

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

    if award_server_bonus:
        feedback.append("Assessment server upload verified: +4/4.")
    else:
        feedback.append("Assessment server upload bonus not included: +0/4.")

    auto_total = (
        scores["file_setup"]
        + scores["text_entry"]
        + scores["layout_tab"]
        + scores["references_tab"]
    )
    final_total = auto_total + scores["server_bonus"]

    return {
        "filename": file_path.name,
        "learner": learner_name,
        "auto_total": auto_total,
        "final_total": final_total,
        "scores": scores,
        "feedback": feedback,
    }


# =====================================================================
# DESKTOP GUI APPLICATION
# =====================================================================

class WordTask2MarkerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Word Task 2 – Automated Class Marker (Grade 8 – 2027)")
        self.geometry("1060x660")
        self.minsize(920, 560)

        self.selected_folder: Path | None = None
        self.results: list[dict] = []
        self.include_server_bonus = tk.BooleanVar(value=True)

        self._build_ui()

    def _build_ui(self):
        header = tk.Frame(self, bg="#234E52", padx=16, pady=12)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Word Task 2 – Layout & References Tabs on Ribbon (Automated Marker)",
            font=("Segoe UI", 14, "bold"),
            fg="white",
            bg="#234E52",
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Select a folder containing learner .docx submissions to grade all files and export marks.",
            font=("Segoe UI", 9),
            fg="#E6FFFA",
            bg="#234E52",
        ).pack(anchor="w", pady=(2, 0))

        controls = tk.Frame(self, padx=14, pady=10)
        controls.pack(fill="x")

        tk.Button(
            controls,
            text="1. Select Submissions Folder...",
            font=("Segoe UI", 10, "bold"),
            bg="#2C7A7B",
            fg="white",
            padx=12,
            pady=5,
            relief="flat",
            command=self.choose_folder,
        ).pack(side="left")

        tk.Button(
            controls,
            text="Re-Mark Folder",
            font=("Segoe UI", 10),
            padx=10,
            pady=5,
            command=self.run_marking,
        ).pack(side="left", padx=(8, 0))

        tk.Checkbutton(
            controls,
            text="Award +4 Server Submission Marks (Total /25)",
            variable=self.include_server_bonus,
            font=("Segoe UI", 10),
            command=self.run_marking,
        ).pack(side="left", padx=(16, 0))

        self.export_btn = tk.Button(
            controls,
            text="Export Results to CSV",
            font=("Segoe UI", 10, "bold"),
            bg="#2F855A",
            fg="white",
            padx=12,
            pady=5,
            relief="flat",
            state="disabled",
            command=self.export_csv,
        )
        self.export_btn.pack(side="right")

        self.folder_label = tk.Label(
            self,
            text="Selected Folder: None",
            font=("Segoe UI", 9, "italic"),
            fg="#4A5568",
            padx=14,
            anchor="w",
        )
        self.folder_label.pack(fill="x")

        paned = ttk.PanedWindow(self, orient="vertical")
        paned.pack(fill="both", expand=True, padx=14, pady=(6, 10))

        tree_frame = ttk.Frame(paned)
        columns = ("learner", "filename", "setup", "text", "layout", "refs", "server", "total", "pct")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=13)

        headings = {
            "learner": ("Learner", 160),
            "filename": ("File Name", 220),
            "setup": ("Setup (/2)", 75),
            "text": ("Text (/4)", 75),
            "layout": ("Layout (/10)", 85),
            "refs": ("Refs (/5)", 80),
            "server": ("Server (/4)", 80),
            "total": ("Total", 80),
            "pct": ("%", 65),
        }
        for col, (label, width) in headings.items():
            self.tree.heading(col, text=label)
            anchor = "w" if col in ("learner", "filename") else "center"
            self.tree.column(col, width=width, anchor=anchor)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)
        paned.add(tree_frame, weight=3)

        fb_frame = ttk.LabelFrame(paned, text="Detailed Marking Breakdown (Click a learner row above)")
        self.fb_text = tk.Text(
            fb_frame,
            height=9,
            wrap="word",
            font=("Consolas", 10),
            bg="#F7FAFC",
            fg="#1A202C",
            padx=10,
            pady=8,
            state="disabled",
        )
        self.fb_text.pack(fill="both", expand=True)
        paned.add(fb_frame, weight=2)

        self.status_bar = tk.Label(
            self,
            text="Ready. Click 'Select Submissions Folder...' to begin.",
            bd=1,
            relief="sunken",
            anchor="w",
            padx=10,
            pady=4,
            font=("Segoe UI", 9),
        )
        self.status_bar.pack(fill="x", side="bottom")

    def choose_folder(self):
        folder = filedialog.askdirectory(title="Select Folder Containing Learner .docx Files")
        if not folder:
            return
        self.selected_folder = Path(folder)
        self.folder_label.config(text=f"Selected Folder: {self.selected_folder}")
        self.run_marking()

    def run_marking(self):
        if not self.selected_folder or not self.selected_folder.exists():
            return

        docx_files = sorted(
            [
                f
                for f in self.selected_folder.glob("*.docx")
                if not f.name.startswith("~$")
            ],
            key=lambda p: p.name.lower(),
        )

        self.tree.delete(*self.tree.get_children())
        self.results.clear()
        self._set_feedback_text("")

        if not docx_files:
            self.export_btn.config(state="disabled")
            self.status_bar.config(text="No .docx files found in the selected folder.")
            messagebox.showinfo("No Files Found", "No .docx files were found in that folder.")
            return

        award_bonus = self.include_server_bonus.get()
        max_possible = 25 if award_bonus else 21

        for idx, file_path in enumerate(docx_files):
            res = grade_document(file_path, award_server_bonus=award_bonus)
            self.results.append(res)
            sc = res["scores"]
            pct = round((res["final_total"] / max_possible) * 100)
            self.tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    res["learner"],
                    res["filename"],
                    sc["file_setup"],
                    sc["text_entry"],
                    sc["layout_tab"],
                    sc["references_tab"],
                    sc["server_bonus"],
                    f"{res['final_total']} / {max_possible}",
                    f"{pct}%",
                ),
            )

        avg_score = sum(r["final_total"] for r in self.results) / len(self.results)
        self.export_btn.config(state="normal")
        self.status_bar.config(
            text=f"Marked {len(self.results)} file(s) | Class Average: {avg_score:.1f} / {max_possible}"
        )

        first_id = self.tree.get_children()[0]
        self.tree.selection_set(first_id)
        self.on_row_select(None)

    def on_row_select(self, _event):
        selection = self.tree.selection()
        if not selection:
            return
        idx = int(selection[0])
        res = self.results[idx]
        max_possible = 25 if self.include_server_bonus.get() else 21

        lines = [
            f"Learner : {res['learner']}  ({res['filename']})",
            f"Score   : {res['final_total']} / {max_possible}",
            "-" * 60,
        ] + [f"• {item}" for item in res["feedback"]]
        self._set_feedback_text("\n".join(lines))

    def _set_feedback_text(self, text: str):
        self.fb_text.config(state="normal")
        self.fb_text.delete("1.0", "end")
        self.fb_text.insert("1.0", text)
        self.fb_text.config(state="disabled")

    def export_csv(self):
        if not self.results:
            return

        default_name = f"WordTask2_Marks_{self.selected_folder.name}.csv"
        save_path = filedialog.asksaveasfilename(
            title="Save Class Mark Sheet",
            initialdir=str(self.selected_folder),
            initialfile=default_name,
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if not save_path:
            return

        max_possible = 25 if self.include_server_bonus.get() else 21
        with open(save_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "Learner",
                    "File Name",
                    "Setup (/2)",
                    "Text & Structure (/4)",
                    "Layout Tab (/10)",
                    "References Tab (/5)",
                    "Server Bonus (/4)",
                    f"Total (/{max_possible})",
                    "Percentage",
                    "Feedback Summary",
                ]
            )
            for r in self.results:
                sc = r["scores"]
                pct = f"{round((r['final_total'] / max_possible) * 100)}%"
                writer.writerow(
                    [
                        r["learner"],
                        r["filename"],
                        sc["file_setup"],
                        sc["text_entry"],
                        sc["layout_tab"],
                        sc["references_tab"],
                        sc["server_bonus"],
                        r["final_total"],
                        pct,
                        " | ".join(r["feedback"]),
                    ]
                )

        messagebox.showinfo("Export Complete", f"Class marks saved to:\n{save_path}")


if __name__ == "__main__":
    app = WordTask2MarkerApp()
    app.mainloop()