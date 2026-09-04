#!/usr/bin/env python3
"""Build deterministic archives for Codex, Claude Code, and Baidu DuMate."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path, PurePosixPath

from console_io import configure_standard_streams


configure_standard_streams()


SKILL_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_ROOT.parent
REQUIRED = (
    "SKILL.md",
    "requirements.txt",
    "scripts/check_environment.py",
    "scripts/console_io.py",
    "scripts/build_article_docx.py",
    "scripts/validate_article_docx.py",
    "scripts/render_article_docx.py",
    "references/compatibility.md",
    "tests/cases.json",
)
EXCLUDED_NAMES = {".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".zip"}


def included_files(target: str) -> list[Path]:
    missing = [name for name in REQUIRED if not (SKILL_ROOT / name).is_file()]
    if missing:
        raise ValueError("技能包缺少必需文件：" + ", ".join(missing))
    files = []
    for path in SKILL_ROOT.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(SKILL_ROOT)
        if "__pycache__" in relative.parts:
            continue
        if path.name in EXCLUDED_NAMES or path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        if relative.as_posix() in {"LICENSE", "NOTICE"}:
            continue
        if target in {"claude-code", "dumate"} and relative.parts[0] == "agents":
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(SKILL_ROOT).as_posix())


def archive_root(target: str) -> PurePosixPath:
    if target == "claude-code":
        return PurePosixPath(".claude/skills") / SKILL_ROOT.name
    return PurePosixPath(SKILL_ROOT.name)


def license_source(name: str) -> Path:
    candidates = (SKILL_ROOT / name, REPO_ROOT / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ValueError(f"缺少 {name}，无法创建公开发布包")


def write_bytes(archive: zipfile.ZipFile, data: bytes, member: PurePosixPath) -> None:
    info = zipfile.ZipInfo(str(member), date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def package(output: Path, target: str, force: bool) -> int:
    output = output.resolve()
    if output.suffix.lower() != ".zip":
        raise ValueError("输出文件扩展名必须是 .zip")
    if output.exists() and not force:
        raise ValueError(f"输出文件已存在：{output}；如需覆盖请使用 --force")
    output.parent.mkdir(parents=True, exist_ok=True)
    files = included_files(target)
    root = archive_root(target)
    temporary = output.with_name(output.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    try:
        with zipfile.ZipFile(temporary, "w") as archive:
            for source in files:
                relative = PurePosixPath(source.relative_to(SKILL_ROOT).as_posix())
                write_bytes(archive, source.read_bytes(), root / relative)
            write_bytes(archive, license_source("LICENSE").read_bytes(), root / "LICENSE")
            write_bytes(archive, license_source("NOTICE").read_bytes(), root / "NOTICE")
        temporary.replace(output)
    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise
    return len(files) + 2


def main() -> int:
    parser = argparse.ArgumentParser(description="生成三端可安装的 Article_Writing ZIP。")
    parser.add_argument("output", type=Path, help="输出 ZIP 路径。")
    parser.add_argument(
        "--target",
        choices=("codex", "claude-code", "dumate"),
        required=True,
        help="目标客户端。",
    )
    parser.add_argument("--force", action="store_true", help="覆盖已有 ZIP。")
    args = parser.parse_args()
    try:
        count = package(args.output, args.target, args.force)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"打包失败：{exc}", file=sys.stderr)
        return 1
    digest = hashlib.sha256(args.output.resolve().read_bytes()).hexdigest()
    print(f"打包通过（{args.target}）：{count} 个文件 → {args.output.resolve()}")
    print(f"SHA256：{digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
