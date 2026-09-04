#!/usr/bin/env python3
"""Render a DOCX to per-page PNG files with an isolated LibreOffice profile."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from console_io import configure_standard_streams
from font_preflight import write_fontconfig


configure_standard_streams()

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FONTS_DIR = SKILL_ROOT / "assets" / "fonts"


def find_command(explicit: Path | None, names: tuple[str, ...], label: str) -> str:
    if explicit:
        resolved = explicit.expanduser().resolve()
        if not resolved.is_file():
            raise ValueError(f"指定的 {label} 不存在：{resolved}")
        return str(resolved)
    for name in names:
        value = shutil.which(name)
        if value:
            return str(Path(value).resolve())
    raise ValueError(f"未发现 {label}；请通过参数指定，或将其加入 PATH")


def run(command: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, env=env, capture_output=True, text=True, check=False)


def ensure_output_dir(output_dir: Path, docx: Path, force: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    existing = list(output_dir.glob("page-*.png")) + [output_dir / f"{docx.stem}.pdf"]
    existing = [path for path in existing if path.exists()]
    if existing and not force:
        names = ", ".join(path.name for path in existing[:5])
        raise ValueError(f"输出目录已有渲染产物：{names}；如需覆盖请使用 --force")
    if force:
        for path in existing:
            if path.is_file():
                path.unlink()


def render(
    docx: Path,
    output_dir: Path,
    office: str,
    pdftoppm: str,
    fonts_dir: Path,
    emit_pdf: bool,
    force: bool,
    dpi: int,
) -> dict[str, object]:
    if not docx.is_file():
        raise ValueError(f"DOCX 不存在：{docx}")
    if docx.suffix.lower() != ".docx":
        raise ValueError("输入文件扩展名必须是 .docx")
    if not fonts_dir.is_dir():
        raise ValueError(f"字体目录不存在：{fonts_dir}")
    ensure_output_dir(output_dir, docx, force)

    with tempfile.TemporaryDirectory(prefix="article-writing-render-") as temp_value:
        temp_dir = Path(temp_value)
        profile_dir = temp_dir / "libreoffice-profile"
        conversion_dir = temp_dir / "conversion"
        conversion_dir.mkdir()
        env = os.environ.copy()

        if shutil.which("fc-list"):
            config = temp_dir / "fontconfig.xml"
            write_fontconfig(config, fonts_dir)
            env["FONTCONFIG_FILE"] = str(config)

        office_result = run(
            [
                office,
                f"-env:UserInstallation={profile_dir.resolve().as_uri()}",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(conversion_dir),
                str(docx.resolve()),
            ],
            env,
        )
        pdf = conversion_dir / f"{docx.stem}.pdf"
        if office_result.returncode != 0 or not pdf.is_file() or pdf.stat().st_size == 0:
            detail = (office_result.stderr or office_result.stdout).strip()
            raise RuntimeError(f"LibreOffice 转换失败：{detail or '未生成 PDF'}")

        prefix = output_dir / "page"
        image_result = run(
            [pdftoppm, "-png", "-r", str(dpi), str(pdf), str(prefix)],
            env,
        )
        pages = sorted(output_dir.glob("page-*.png"))
        if image_result.returncode != 0 or not pages:
            detail = (image_result.stderr or image_result.stdout).strip()
            raise RuntimeError(f"pdftoppm 转换失败：{detail or '未生成 PNG'}")

        kept_pdf = None
        if emit_pdf:
            kept_pdf = output_dir / f"{docx.stem}.pdf"
            shutil.copy2(pdf, kept_pdf)

    return {
        "ok": True,
        "input": str(docx.resolve()),
        "output_dir": str(output_dir.resolve()),
        "pages": [str(path.resolve()) for path in pages],
        "pdf": str(kept_pdf.resolve()) if kept_pdf else None,
        "libreoffice": office,
        "pdftoppm": pdftoppm,
        "fonts_dir": str(fonts_dir.resolve()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="使用 LibreOffice 与 Poppler 将 DOCX 渲染为逐页 PNG。")
    parser.add_argument("docx", type=Path, help="输入 DOCX。")
    parser.add_argument("output_dir", type=Path, help="逐页 PNG 输出目录。")
    parser.add_argument("--libreoffice", type=Path, help="LibreOffice/soffice 可执行文件。")
    parser.add_argument("--pdftoppm", type=Path, help="pdftoppm 可执行文件。")
    parser.add_argument(
        "--fonts-dir",
        type=Path,
        default=DEFAULT_FONTS_DIR,
        help="字体目录；默认使用技能包内 assets/fonts。",
    )
    parser.add_argument("--emit-pdf", action="store_true", help="在输出目录保留中间 PDF。")
    parser.add_argument("--force", action="store_true", help="覆盖本脚本已有的渲染产物。")
    parser.add_argument("--dpi", type=int, default=150, help="PNG 分辨率，默认 150 DPI。")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果。")
    args = parser.parse_args()

    try:
        if not 72 <= args.dpi <= 600:
            raise ValueError("--dpi 必须在 72 到 600 之间")
        office = find_command(args.libreoffice, ("soffice", "libreoffice"), "LibreOffice")
        pdftoppm = find_command(args.pdftoppm, ("pdftoppm",), "pdftoppm")
        report = render(
            args.docx,
            args.output_dir,
            office,
            pdftoppm,
            args.fonts_dir,
            args.emit_pdf,
            args.force,
            args.dpi,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"渲染失败：{exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"渲染通过：{len(report['pages'])} 页 → {report['output_dir']}")
        if not args.emit_pdf:
            print("提示：PNG 仅完成生成，仍需逐页人工检查后才能声称通过视觉验收。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
