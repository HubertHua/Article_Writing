#!/usr/bin/env python3
"""Create a deterministic, client-neutral article-writing skill archive."""

from __future__ import annotations

import argparse
import hashlib
import re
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
    "scripts/build_article_docx.py",
    "scripts/validate_article_docx.py",
    "scripts/render_article_docx.py",
    "references/compatibility.md",
)
EXCLUDED_NAMES = {".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".zip"}
WORKBUDDY_DESCRIPTION_EN = (
    "Research and draft evidence-backed Chinese public-opinion submissions, "
    "then build and validate a formally formatted DOCX."
)


def license_source(name: str) -> Path:
    candidates = (SKILL_ROOT / name, REPO_ROOT / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ValueError(f"缺少 {name}，无法创建公开发布包")


def included_files() -> list[Path]:
    missing = [name for name in REQUIRED if not (SKILL_ROOT / name).is_file()]
    if missing:
        raise ValueError("技能包缺少必需文件：" + ", ".join(missing))
    files = []
    for path in SKILL_ROOT.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(SKILL_ROOT)
        if any(part == "__pycache__" for part in relative.parts):
            continue
        if path.name in EXCLUDED_NAMES or path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        if relative.as_posix() in {"LICENSE", "NOTICE"}:
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(SKILL_ROOT).as_posix())


def write_bytes(archive: zipfile.ZipFile, data: bytes, member: PurePosixPath) -> None:
    info = zipfile.ZipInfo(str(member), date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def write_member(archive: zipfile.ZipFile, source: Path, member: PurePosixPath) -> None:
    write_bytes(archive, source.read_bytes(), member)


def workbuddy_skill() -> bytes:
    source = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", source, flags=re.DOTALL)
    if not match:
        raise ValueError("SKILL.md 缺少有效 YAML frontmatter")
    frontmatter, body = match.groups()

    def field(name: str) -> str:
        value_match = re.search(rf"(?m)^{re.escape(name)}:\s*(.+)$", frontmatter)
        if not value_match:
            raise ValueError(f"SKILL.md 缺少字段：{name}")
        return value_match.group(1).strip()

    name = field("name")
    description = field("description")
    version_match = re.search(r"(?m)^  version:\s*(.+)$", frontmatter)
    if not version_match:
        raise ValueError("SKILL.md metadata 缺少 version")
    version = version_match.group(1).strip().strip('"\'')
    generated = (
        "---\n"
        f"name: {name}\n"
        "display_name: 社情民意信息写作\n"
        "display_name_en: Article Writing\n"
        f"description: {description}\n"
        f"description_zh: {description}\n"
        f"description_en: {WORKBUDDY_DESCRIPTION_EN}\n"
        "category: writing\n"
        f"version: \"{version}\"\n"
        "author: Article Writing Skill contributors\n"
        "---\n"
        f"{body}"
    )
    return generated.encode("utf-8")


def package(output: Path, force: bool, target: str) -> int:
    output = output.resolve()
    if output.suffix.lower() != ".zip":
        raise ValueError("输出文件扩展名必须是 .zip")
    if output.exists() and not force:
        raise ValueError(f"输出文件已存在：{output}；如需覆盖请使用 --force")
    output.parent.mkdir(parents=True, exist_ok=True)
    files = included_files()
    license_path = license_source("LICENSE")
    notice_path = license_source("NOTICE")
    temp_output = output.with_name(output.name + ".tmp")
    if temp_output.exists():
        temp_output.unlink()
    try:
        with zipfile.ZipFile(temp_output, "w") as archive:
            written = 0
            archive_root = (
                PurePosixPath("skills") / SKILL_ROOT.name
                if target == "workbuddy"
                else PurePosixPath(SKILL_ROOT.name)
            )
            for source in files:
                relative = PurePosixPath(source.relative_to(SKILL_ROOT).as_posix())
                if target == "workbuddy" and relative.parts[0] == "agents":
                    continue
                member = archive_root / relative
                if target == "workbuddy" and relative == PurePosixPath("SKILL.md"):
                    write_bytes(archive, workbuddy_skill(), member)
                else:
                    write_member(archive, source, member)
                written += 1
            write_member(archive, license_path, archive_root / "LICENSE")
            write_member(archive, notice_path, archive_root / "NOTICE")
        temp_output.replace(output)
    except Exception:
        if temp_output.exists():
            temp_output.unlink()
        raise
    return written + 2


def main() -> int:
    parser = argparse.ArgumentParser(description="创建可供 Agent Skills 客户端导入的标准 ZIP。")
    parser.add_argument("output", type=Path, help="输出 ZIP 路径。")
    parser.add_argument(
        "--target",
        choices=("standard", "workbuddy"),
        default="standard",
        help="standard 用于开放规范客户端；workbuddy 生成其上传格式。",
    )
    parser.add_argument("--force", action="store_true", help="覆盖已有 ZIP。")
    args = parser.parse_args()
    try:
        count = package(args.output, args.force, args.target)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"打包失败：{exc}", file=sys.stderr)
        return 1
    output = args.output.resolve()
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(f"打包通过（{args.target}）：{count} 个文件 → {output}")
    print(f"SHA256：{digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
