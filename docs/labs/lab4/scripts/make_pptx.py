# -*- coding: utf-8 -*-
"""make_pptx.py —— 把 Markdown 课件转成 PPTX（每节一页），用于验证 PPTX 输入。"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "..", "prototype", "backend"))
from pptx import Presentation  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402


def md_to_pptx(md_path: str, out_path: str) -> None:
    text = open(md_path, encoding="utf-8").read()
    title = ""
    sections = []
    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            cur = {"name": line[3:].strip(), "lines": []}
            sections.append(cur)
        elif cur is not None and line.startswith("- "):
            cur["lines"].append(line[2:].strip())

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(10), Inches(7.5)

    cover = prs.slides.add_slide(prs.slide_layouts[5])
    cover.shapes.title.text = title or "课件"

    for sec in sections:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = sec["name"]
        tf = slide.placeholders[1].text_frame
        tf.text = sec["lines"][0] if sec["lines"] else ""
        for line in sec["lines"][1:]:
            p = tf.add_paragraph()
            p.text = line
            p.font.size = Pt(16)

    prs.save(out_path)
    print("saved", out_path, "sections", len(sections))


if __name__ == "__main__":
    base = r"C:\Users\14697\Documents\deepseek-harness\default-workspace\docs\labs\lab4\课件"
    md_to_pptx(os.path.join(base, "数据结构_栈与队列.md"),
               os.path.join(base, "数据结构_栈与队列.pptx"))
