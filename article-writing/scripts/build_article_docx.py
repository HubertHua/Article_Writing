#!/usr/bin/env python3
"""Build a contract-compliant 社情民意 DOCX from structured JSON or Markdown."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from console_io import configure_standard_streams


configure_standard_streams()

DOCX_IMPORT_ERROR: ModuleNotFoundError | None = None
try:
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.shared import Cm, Pt
except ModuleNotFoundError as exc:
    if exc.name != "docx":
        raise
    DOCX_IMPORT_ERROR = exc


TITLE_FONT = "方正小标宋_GBK"
ABSTRACT_FONT = "方正楷体_GBK"
BODY_FONT = "方正仿宋_GBK"
TITLE_PT = 18
BODY_PT = 16
LINE_PT = 26.25
SOURCE_HEADING = "数据及案例来源（供核验）"


@dataclass
class Source:
    institution: str
    title: str
    date: str
    claim: str
    accessed: str
    url: str


def clean_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} 必须是非空字符串")
    return value.strip()


def validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"来源网址不是有效的 HTTP(S) 地址：{url}")
    return url


def normalize_payload(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("JSON 顶层必须是对象")
    title = clean_text(raw.get("title"), "title")
    abstract = clean_text(raw.get("abstract"), "abstract")
    sections_raw = raw.get("sections")
    if not isinstance(sections_raw, list) or not sections_raw:
        raise ValueError("sections 必须是非空数组")
    sections = []
    for idx, item in enumerate(sections_raw, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"sections[{idx}] 必须是对象")
        heading = clean_text(item.get("heading"), f"sections[{idx}].heading")
        paragraphs_raw = item.get("paragraphs")
        if not isinstance(paragraphs_raw, list) or not paragraphs_raw:
            raise ValueError(f"sections[{idx}].paragraphs 必须是非空数组")
        paragraphs = [
            clean_text(text, f"sections[{idx}].paragraphs") for text in paragraphs_raw
        ]
        sections.append({"heading": heading, "paragraphs": paragraphs})

    sources_raw = raw.get("sources")
    if not isinstance(sources_raw, list) or not sources_raw:
        raise ValueError("sources 必须是非空数组")
    sources = []
    required = ("institution", "title", "date", "claim", "accessed", "url")
    for idx, item in enumerate(sources_raw, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"sources[{idx}] 必须是对象")
        values = {key: clean_text(item.get(key), f"sources[{idx}].{key}") for key in required}
        values["url"] = validate_url(values["url"])
        sources.append(Source(**values))
    return {"title": title, "abstract": abstract, "sections": sections, "sources": sources}


def parse_markdown(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = ""
    abstract_parts: list[str] = []
    sections: list[dict] = []
    sources: list[dict] = []
    current: dict | None = None
    in_sources = False
    paragraph_lines: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph_lines
        if paragraph_lines and current is not None and not in_sources:
            current["paragraphs"].append("".join(part.strip() for part in paragraph_lines))
        paragraph_lines = []

    for raw_line in lines:
        line = raw_line.strip()
        if line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        if line.startswith(">") and not sections:
            abstract_parts.append(line[1:].strip())
            continue
        if line.startswith("## "):
            flush_paragraph()
            heading = line[3:].strip()
            in_sources = heading == SOURCE_HEADING
            current = None
            if not in_sources:
                current = {"heading": heading, "paragraphs": []}
                sections.append(current)
            continue
        if in_sources and line.startswith("-"):
            parts = [part.strip() for part in line[1:].strip().split("|")]
            if len(parts) != 6:
                raise ValueError(
                    "Markdown 来源条目必须为：机构 | 材料名 | 发布日期 | 对应论据 | 访问日期 | URL"
                )
            sources.append(
                dict(zip(("institution", "title", "date", "claim", "accessed", "url"), parts))
            )
            continue
        if not line:
            flush_paragraph()
        elif current is not None and not in_sources:
            paragraph_lines.append(line)
    flush_paragraph()
    return normalize_payload(
        {
            "title": title,
            "abstract": "".join(abstract_parts),
            "sections": sections,
            "sources": sources,
        }
    )


def load_payload(path: Path) -> dict:
    if path.suffix.lower() == ".json":
        return normalize_payload(json.loads(path.read_text(encoding="utf-8")))
    if path.suffix.lower() in {".md", ".markdown"}:
        return parse_markdown(path)
    raise ValueError("输入文件必须是 .json、.md 或 .markdown")


def direct_run_format(run, font_name: str, size_pt: float) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    r_pr = run._r.get_or_add_rPr()
    r_fonts = r_pr.get_or_add_rFonts()
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        r_fonts.set(qn(f"w:{attr}"), font_name)
    r_fonts.set(qn("w:hint"), "eastAsia")
    for tag in ("w:sz", "w:szCs"):
        element = r_pr.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            r_pr.append(element)
        element.set(qn("w:val"), str(int(round(size_pt * 2))))
    language = r_pr.find(qn("w:lang"))
    if language is None:
        language = OxmlElement("w:lang")
        r_pr.append(language)
    language.set(qn("w:eastAsia"), "zh-CN")


def set_keep_next_off(paragraph) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    for element in p_pr.findall(qn("w:keepNext")):
        p_pr.remove(element)


def format_body_paragraph(paragraph, indent: bool = False) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    fmt.line_spacing = Pt(LINE_PT)
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.first_line_indent = Pt(32) if indent else Pt(0)
    set_keep_next_off(paragraph)


def add_text(paragraph, text: str, font_name: str, size_pt: float) -> None:
    run = paragraph.add_run(text)
    direct_run_format(run, font_name, size_pt)


def add_hyperlink(paragraph, url: str) -> None:
    relationship_id = paragraph.part.relate_to(
        url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = url
    run.append(text)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)
    # python-docx Run supplies the convenient .font facade; import lazily to wrap this XML run.
    from docx.text.run import Run

    direct_run_format(Run(run, paragraph), BODY_FONT, BODY_PT)


def apply_page_layout(document, template_path: Path | None) -> WD_ALIGN_PARAGRAPH:
    section = document.sections[0]
    title_alignment = WD_ALIGN_PARAGRAPH.CENTER
    if template_path:
        template = Document(str(template_path))
        template_section = template.sections[0]
        for attr in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
            value = getattr(template_section, attr)
            if value is not None:
                setattr(section, attr, value)
        for paragraph in template.paragraphs:
            if paragraph.text.strip():
                if paragraph.alignment is not None:
                    title_alignment = paragraph.alignment
                break
    else:
        section.top_margin = Cm(2.54)
        section.bottom_margin = Cm(2.54)
        section.left_margin = Cm(2.54)
        section.right_margin = Cm(2.54)
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    return title_alignment


def clear_metadata(document) -> None:
    props = document.core_properties
    for attr in ("author", "last_modified_by", "comments", "category", "keywords", "subject"):
        try:
            setattr(props, attr, "")
        except (AttributeError, ValueError):
            pass


def build(payload: dict, output: Path, template_path: Path | None) -> None:
    document = Document()
    title_alignment = apply_page_layout(document, template_path)
    clear_metadata(document)

    title_p = document.add_paragraph()
    title_p.alignment = title_alignment
    title_p.paragraph_format.space_before = Pt(0)
    title_p.paragraph_format.space_after = Pt(0)
    set_keep_next_off(title_p)
    add_text(title_p, payload["title"], TITLE_FONT, TITLE_PT)

    abstract_p = document.add_paragraph()
    format_body_paragraph(abstract_p, indent=False)
    abstract_text = payload["abstract"]
    if not re.match(r"^摘\s*要[：:]", abstract_text):
        abstract_text = f"摘要：{abstract_text}"
    add_text(abstract_p, abstract_text, ABSTRACT_FONT, BODY_PT)

    for section in payload["sections"]:
        heading_p = document.add_paragraph()
        format_body_paragraph(heading_p, indent=False)
        add_text(heading_p, section["heading"], BODY_FONT, BODY_PT)
        for text in section["paragraphs"]:
            body_p = document.add_paragraph()
            format_body_paragraph(body_p, indent=True)
            add_text(body_p, text, BODY_FONT, BODY_PT)

    source_heading_p = document.add_paragraph()
    format_body_paragraph(source_heading_p, indent=False)
    add_text(source_heading_p, SOURCE_HEADING, BODY_FONT, BODY_PT)
    for idx, source in enumerate(payload["sources"], start=1):
        source_p = document.add_paragraph()
        format_body_paragraph(source_p, indent=False)
        prefix = (
            f"{idx}. 发布机构：{source.institution}；材料名称：{source.title}；"
            f"发布日期：{source.date}；对应论据：{source.claim}；"
            f"访问日期：{source.accessed}；网址："
        )
        add_text(source_p, prefix, BODY_FONT, BODY_PT)
        add_hyperlink(source_p, source.url)

    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(output))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="从结构化 JSON 或 Markdown 生成社情民意信息 DOCX。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""JSON 顶层字段：
  title: 标题字符串
  abstract: 摘要字符串
  sections: [{"heading": "一、基本情况", "paragraphs": ["段落"]}]
  sources: [{"institution": "机构", "title": "材料名", "date": "发布日期",
             "claim": "对应论据", "accessed": "访问日期", "url": "https://..."}]

Markdown 结构：# 标题；> 摘要；## 正文章节；普通段落；
## 数据及案例来源（供核验）；每条来源使用：
- 机构 | 材料名 | 发布日期 | 对应论据 | 访问日期 | URL""",
    )
    parser.add_argument("input", type=Path, help="输入 .json 或 .md 文件。")
    parser.add_argument("output", type=Path, help="输出 .docx 文件。")
    parser.add_argument("--template", type=Path, help="可选范文 DOCX，用于页面边距和标题对齐。")
    parser.add_argument("--force", action="store_true", help="覆盖已有输出文件。")
    args = parser.parse_args()
    try:
        if DOCX_IMPORT_ERROR is not None:
            raise ValueError(
                "缺少 python-docx；请在所选 Python 环境中安装技能根目录 requirements.txt"
            )
        if not args.input.is_file():
            raise ValueError(f"输入文件不存在：{args.input}")
        if args.output.suffix.lower() != ".docx":
            raise ValueError("输出文件扩展名必须是 .docx")
        if args.output.exists() and not args.force:
            raise ValueError(f"输出文件已存在：{args.output}；如需覆盖请使用 --force")
        payload = load_payload(args.input)
        if args.template and not args.template.is_file():
            raise ValueError(f"范文不存在：{args.template}")
        build(payload, args.output, args.template)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"生成失败：{exc}", file=sys.stderr)
        return 1
    print(f"已生成：{args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
