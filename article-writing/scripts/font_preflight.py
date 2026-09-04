#!/usr/bin/env python3
"""Validate the bundled Fangzheng fonts and report renderer availability."""

from __future__ import annotations

import argparse
import html
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

from console_io import configure_standard_streams


configure_standard_streams()


EXPECTED = {
    "方正小标宋_GBK_0.TTF": {
        "family": "方正小标宋_GBK",
        "aliases": {"方正小标宋_GBK", "FZXiaoBiaoSong-B05"},
    },
    "方正楷体_GBK.TTF": {
        "family": "方正楷体_GBK",
        "aliases": {"方正楷体_GBK", "FZKai-Z03"},
    },
    "方正仿宋_GBK_0.TTF": {
        "family": "方正仿宋_GBK",
        "aliases": {"方正仿宋_GBK", "FZFangSong-Z02"},
    },
}


def _decode_name(raw: bytes, platform_id: int) -> str:
    encoding = "utf-16-be" if platform_id in (0, 3) else "mac_roman"
    try:
        return raw.decode(encoding).replace("\x00", "").strip()
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace").replace("\x00", "").strip()


def read_ttf_names(path: Path) -> set[str]:
    """Read family/full/PostScript names from an sfnt TTF without fontTools."""
    data = path.read_bytes()
    if len(data) < 12:
        raise ValueError("file is too short to be a TTF")
    num_tables = struct.unpack_from(">H", data, 4)[0]
    name_offset = None
    name_length = None
    for idx in range(num_tables):
        pos = 12 + idx * 16
        if pos + 16 > len(data):
            raise ValueError("truncated TTF table directory")
        tag, _checksum, offset, length = struct.unpack_from(">4sIII", data, pos)
        if tag == b"name":
            name_offset, name_length = offset, length
            break
    if name_offset is None or name_offset + name_length > len(data):
        raise ValueError("missing or truncated TTF name table")

    _format, count, string_offset = struct.unpack_from(">HHH", data, name_offset)
    records_start = name_offset + 6
    strings_start = name_offset + string_offset
    names: set[str] = set()
    for idx in range(count):
        pos = records_start + idx * 12
        if pos + 12 > name_offset + name_length:
            raise ValueError("truncated TTF name record")
        platform_id, _encoding_id, _language_id, name_id, length, offset = struct.unpack_from(
            ">HHHHHH", data, pos
        )
        if name_id not in (1, 2, 4, 6, 16, 17):
            continue
        start = strings_start + offset
        end = start + length
        if start < 0 or end > name_offset + name_length:
            continue
        value = _decode_name(data[start:end], platform_id)
        if value:
            names.add(value)
    return names


def system_has_family(family: str) -> bool | None:
    fc_list = shutil.which("fc-list")
    if not fc_list:
        return None
    result = subprocess.run(
        [fc_list, f":family={family}", "--format", "%{family}\n"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and family.casefold() in result.stdout.casefold()


def write_fontconfig(path: Path, assets_dir: Path) -> None:
    escaped = html.escape(str(assets_dir.resolve()), quote=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "<?xml version=\"1.0\"?>\n"
        "<!DOCTYPE fontconfig SYSTEM \"fonts.dtd\">\n"
        "<fontconfig>\n"
        f"  <dir>{escaped}</dir>\n"
        "  <cachedir prefix=\"xdg\">fontconfig</cachedir>\n"
        "</fontconfig>\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="检查 article-writing 资产字体的内部族名及系统可用性。"
    )
    parser.add_argument(
        "--assets-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "assets" / "fonts",
        help="字体资产目录（默认使用技能内 assets/fonts）。",
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 输出检查结果。")
    parser.add_argument(
        "--emit-fontconfig",
        type=Path,
        help="写出仅加载资产目录的任务本地 Fontconfig 配置。",
    )
    parser.add_argument("--force", action="store_true", help="覆盖已有 Fontconfig 文件。")
    args = parser.parse_args()

    if args.emit_fontconfig and args.emit_fontconfig.exists() and not args.force:
        print(
            f"检查失败：Fontconfig 输出已存在：{args.emit_fontconfig}；如需覆盖请使用 --force",
            file=sys.stderr,
        )
        return 1

    results = []
    failed = False
    for filename, contract in EXPECTED.items():
        font_path = args.assets_dir / filename
        item = {
            "file": str(font_path),
            "expected_family": contract["family"],
            "asset_valid": False,
            "system_available": None,
            "names": [],
            "error": None,
        }
        if not font_path.is_file():
            item["error"] = "字体资产不存在"
            failed = True
        else:
            try:
                names = read_ttf_names(font_path)
                item["names"] = sorted(names)
                item["asset_valid"] = bool(names & contract["aliases"])
                if not item["asset_valid"]:
                    item["error"] = "内部族名与格式合同不匹配"
                    failed = True
                item["system_available"] = system_has_family(contract["family"])
            except (OSError, ValueError, struct.error) as exc:
                item["error"] = str(exc)
                failed = True
        results.append(item)

    if args.emit_fontconfig and not failed:
        try:
            write_fontconfig(args.emit_fontconfig, args.assets_dir)
        except OSError as exc:
            print(f"检查失败：无法写出 Fontconfig：{exc}", file=sys.stderr)
            return 1

    payload = {
        "ok": not failed,
        "assets_dir": str(args.assets_dir.resolve()),
        "fontconfig": str(args.emit_fontconfig.resolve()) if args.emit_fontconfig else None,
        "fonts": results,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in results:
            asset = "通过" if item["asset_valid"] else "失败"
            system = {True: "已安装", False: "未安装", None: "无法检测"}[
                item["system_available"]
            ]
            print(f"{item['expected_family']}: 资产{asset}；系统{system}")
            if item["error"]:
                print(f"  错误：{item['error']}")
        if args.emit_fontconfig and not failed:
            print(f"已写出任务本地 Fontconfig：{args.emit_fontconfig}")
        if not failed and any(item["system_available"] is False for item in results):
            print("提示：系统缺少部分字体；渲染时应使用资产目录或上述 Fontconfig。")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
