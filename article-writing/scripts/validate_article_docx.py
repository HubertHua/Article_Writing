#!/usr/bin/env python3
"""Validate article-writing DOCX files by inspecting their OOXML directly."""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from console_io import configure_standard_streams


configure_standard_streams()


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"w": W, "r": R, "pr": PKG_REL}
TITLE_FONT = "方正小标宋_GBK"
ABSTRACT_FONT = "方正楷体_GBK"
BODY_FONT = "方正仿宋_GBK"
SOURCE_HEADING = "数据及案例来源（供核验）"
DISALLOWED = {
    "songti sc",
    "stfangsong",
    "stkaiti",
    "simsun",
    "simfang",
    "fangsong",
    "kaiti",
    "宋体",
    "仿宋",
    "楷体",
}


def q(namespace: str, name: str) -> str:
    return f"{{{namespace}}}{name}"


def paragraph_text(paragraph: ET.Element) -> str:
    return "".join(node.text or "" for node in paragraph.iter(q(W, "t")))


def check_run(run: ET.Element, expected_font: str, expected_size: str, context: str) -> list[str]:
    errors = []
    text = "".join(node.text or "" for node in run.iter(q(W, "t")))
    if not text:
        return errors
    r_pr = run.find("w:rPr", NS)
    if r_pr is None:
        return [f"{context} 的文字 run 缺少直接格式：{text[:30]}"]
    fonts = r_pr.find("w:rFonts", NS)
    east_asia = fonts.get(q(W, "eastAsia")) if fonts is not None else None
    if east_asia != expected_font:
        errors.append(
            f"{context} 字体错误：期望 {expected_font}，实际 {east_asia or '未设置'}；文字：{text[:30]}"
        )
    if east_asia and east_asia.casefold() in DISALLOWED:
        errors.append(f"{context} 使用了未允许的替代字体：{east_asia}")
    for tag in ("sz", "szCs"):
        node = r_pr.find(f"w:{tag}", NS)
        actual = node.get(q(W, "val")) if node is not None else None
        if actual != expected_size:
            errors.append(
                f"{context} {tag} 错误：期望 {expected_size}，实际 {actual or '未设置'}；文字：{text[:30]}"
            )
    return errors


def check_spacing(paragraph: ET.Element, context: str) -> list[str]:
    p_pr = paragraph.find("w:pPr", NS)
    spacing = p_pr.find("w:spacing", NS) if p_pr is not None else None
    line = spacing.get(q(W, "line")) if spacing is not None else None
    rule = spacing.get(q(W, "lineRule")) if spacing is not None else None
    if line != "525" or rule != "exact":
        return [
            f"{context} 行距错误：期望 w:line=525、w:lineRule=exact，实际 {line or '未设置'}/{rule or '未设置'}"
        ]
    return []


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        with zipfile.ZipFile(path) as archive:
            document_xml = archive.read("word/document.xml")
            rels_xml = archive.read("word/_rels/document.xml.rels")
            core_xml = archive.read("docProps/core.xml") if "docProps/core.xml" in archive.namelist() else None
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        return [f"无法读取 DOCX：{exc}"]

    root = ET.fromstring(document_xml)
    rel_root = ET.fromstring(rels_xml)
    paragraphs = [p for p in root.findall(".//w:body/w:p", NS) if paragraph_text(p).strip()]
    if len(paragraphs) < 4:
        errors.append("文档至少应包含标题、摘要、正文和来源部分")
        return errors

    full_text = "\n".join(paragraph_text(p) for p in paragraphs)
    residue_patterns = {
        "TODO/XXX 占位符": r"\b(?:TODO|XXX)\b",
        "Markdown 链接语法": r"\[[^\]]+\]\(https?://[^)]+\)",
        "工具引用标记": r"(?:turn\d+(?:search|fetch|view)\d+|【[^】]*†[^】]+】)",
    }
    for label, pattern in residue_patterns.items():
        if re.search(pattern, full_text, flags=re.IGNORECASE):
            errors.append(f"发现{label}")

    if SOURCE_HEADING not in full_text:
        errors.append(f"缺少“{SOURCE_HEADING}”")

    for idx, paragraph in enumerate(paragraphs):
        context = f"第 {idx + 1} 个非空段落"
        if idx == 0:
            expected_font, expected_size = TITLE_FONT, "36"
        elif idx == 1:
            expected_font, expected_size = ABSTRACT_FONT, "32"
            errors.extend(check_spacing(paragraph, context))
        else:
            expected_font, expected_size = BODY_FONT, "32"
            errors.extend(check_spacing(paragraph, context))
        for run in paragraph.iter(q(W, "r")):
            errors.extend(check_run(run, expected_font, expected_size, context))
        p_pr = paragraph.find("w:pPr", NS)
        if p_pr is not None and p_pr.find("w:keepNext", NS) is not None:
            errors.append(f"{context} 含有不允许的 keepNext")

    relationships = {}
    for rel in rel_root.findall("pr:Relationship", NS):
        relationships[rel.get("Id")] = {
            "target": rel.get("Target"),
            "type": rel.get("Type", ""),
            "mode": rel.get("TargetMode"),
        }
    hyperlinks = root.findall(".//w:hyperlink", NS)
    if not hyperlinks:
        errors.append("来源部分没有真实超链接")
    for hyperlink in hyperlinks:
        rel_id = hyperlink.get(q(R, "id"))
        display = "".join(node.text or "" for node in hyperlink.iter(q(W, "t")))
        rel = relationships.get(rel_id)
        if not rel:
            errors.append(f"超链接关系无法解析：{rel_id or '无 r:id'}")
            continue
        if not rel["type"].endswith("/hyperlink") or rel["mode"] != "External":
            errors.append(f"关系 {rel_id} 不是外部超链接")
        if display != rel["target"]:
            errors.append(f"网址显示文本与目标不一致：{display} != {rel['target']}")
        if not re.match(r"^https?://", rel["target"] or ""):
            errors.append(f"超链接不是 HTTP(S) 地址：{rel['target']}")

    section = root.find(".//w:body/w:sectPr", NS)
    if section is None:
        errors.append("缺少节属性 sectPr")
    else:
        page_size = section.find("w:pgSz", NS)
        if page_size is None:
            errors.append("缺少页面尺寸")
        else:
            width = int(page_size.get(q(W, "w"), "0"))
            height = int(page_size.get(q(W, "h"), "0"))
            orient = page_size.get(q(W, "orient"), "portrait")
            if abs(width - 11906) > 40 or abs(height - 16838) > 40 or orient == "landscape":
                errors.append(f"页面不是 A4 纵向：{width}×{height}，方向 {orient}")
        margins = section.find("w:pgMar", NS)
        if margins is None:
            errors.append("缺少页边距")
        else:
            for side in ("top", "bottom", "left", "right"):
                value = int(margins.get(q(W, side), "0"))
                if not 720 <= value <= 2160:
                    errors.append(f"{side} 页边距不合理：{value} twips")

    if core_xml:
        core_text = ET.fromstring(core_xml)
        for tag in (
            "{http://purl.org/dc/elements/1.1/}creator",
            "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}lastModifiedBy",
        ):
            node = core_text.find(tag)
            if node is not None and (node.text or "").strip():
                errors.append(f"个人元数据未清除：{node.tag.rsplit('}', 1)[-1]}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="直接解析 OOXML 校验社情民意 DOCX。")
    parser.add_argument("docx", type=Path, help="待校验的 DOCX 文件。")
    args = parser.parse_args()
    errors = validate(args.docx)
    if errors:
        print(f"校验失败（{len(errors)} 项）：", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"校验通过：{args.docx}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
