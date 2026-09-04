#!/usr/bin/env python3
"""Report whether the portable article-writing runtime is ready."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import sys
from pathlib import Path

from console_io import configure_standard_streams


configure_standard_streams()


MIN_PYTHON = (3, 10)
SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FONTS_DIR = SKILL_ROOT / "assets" / "fonts"
EXPECTED_FONTS = (
    "方正小标宋_GBK_0.TTF",
    "方正楷体_GBK.TTF",
    "方正仿宋_GBK_0.TTF",
)


def executable(name: str) -> str | None:
    value = shutil.which(name)
    return str(Path(value).resolve()) if value else None


def collect(fonts_dir: Path) -> dict[str, object]:
    python_ok = sys.version_info[:2] >= MIN_PYTHON
    docx_available = importlib.util.find_spec("docx") is not None
    fonts = []
    fonts_ok = True
    for filename in EXPECTED_FONTS:
        path = fonts_dir / filename
        exists = path.is_file() and path.stat().st_size > 0
        fonts_ok = fonts_ok and exists
        fonts.append({"name": filename, "path": str(path.resolve()), "available": exists})

    office = executable("soffice") or executable("libreoffice")
    pdftoppm = executable("pdftoppm")
    renderer_ok = bool(office and pdftoppm)
    core_ok = python_ok and docx_available and fonts_ok
    return {
        "ok": core_ok,
        "core_ok": core_ok,
        "renderer_ok": renderer_ok,
        "skill_root": str(SKILL_ROOT),
        "platform": platform.platform(),
        "python": {
            "version": platform.python_version(),
            "executable": str(Path(sys.executable).resolve()),
            "minimum": ".".join(map(str, MIN_PYTHON)),
            "ok": python_ok,
        },
        "python_docx": {"available": docx_available, "requirement": "python-docx>=1.2.0,<2.0"},
        "fonts_dir": str(fonts_dir.resolve()),
        "fonts": fonts,
        "commands": {
            "libreoffice": office,
            "pdftoppm": pdftoppm,
            "fc_list": executable("fc-list"),
        },
        "network": "not-probed",
    }


def print_human(report: dict[str, object]) -> None:
    python_info = report["python"]
    docx_info = report["python_docx"]
    commands = report["commands"]
    assert isinstance(python_info, dict)
    assert isinstance(docx_info, dict)
    assert isinstance(commands, dict)
    print(f"技能根目录：{report['skill_root']}")
    print(
        f"Python：{python_info['version']} "
        f"({'通过' if python_info['ok'] else '失败，需要 3.10+'})"
    )
    print(f"python-docx：{'通过' if docx_info['available'] else '缺失'}")
    for font in report["fonts"]:
        assert isinstance(font, dict)
        print(f"字体 {font['name']}：{'通过' if font['available'] else '缺失'}")
    print(f"LibreOffice：{commands['libreoffice'] or '未发现'}")
    print(f"pdftoppm：{commands['pdftoppm'] or '未发现'}")
    print(f"核心环境：{'通过' if report['core_ok'] else '失败'}")
    print(f"视觉渲染环境：{'通过' if report['renderer_ok'] else '不可用'}")
    print("网络：未主动探测；研究当前事实时需由客户端提供网络访问。")
    if not docx_info["available"]:
        print("处理建议：安装技能根目录 requirements.txt。", file=sys.stderr)
    if not report["renderer_ok"]:
        print("处理建议：安装 LibreOffice 与 Poppler，或使用客户端的 DOCX 逐页预览。", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 article-writing 的公开、可移植运行依赖。")
    parser.add_argument(
        "--fonts-dir",
        type=Path,
        default=DEFAULT_FONTS_DIR,
        help="字体目录；默认使用技能包内 assets/fonts。",
    )
    parser.add_argument("--json", action="store_true", help="输出 JSON。")
    parser.add_argument(
        "--require-renderer",
        action="store_true",
        help="将 LibreOffice/Poppler 渲染能力作为成功条件。",
    )
    args = parser.parse_args()
    report = collect(args.fonts_dir)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human(report)
    if not report["core_ok"]:
        return 1
    if args.require_renderer and not report["renderer_ok"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
