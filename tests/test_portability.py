from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "article-writing"
SCRIPTS = SKILL_ROOT / "scripts"


PAYLOAD = {
    "title": "关于完善具身智能公共场景测试机制的建议",
    "abstract": "针对具身智能进入公共场景时测试口径不统一的问题，建议建立分级测试和责任追溯机制。",
    "sections": [
        {
            "heading": "一、主要问题",
            "paragraphs": ["现有测试条件、风险等级和记录要求尚缺少统一衔接。"],
        },
        {
            "heading": "二、有关建议",
            "paragraphs": ["建议明确牵头部门、分级指标、记录格式和阶段性验收要求。"],
        },
    ],
    "sources": [
        {
            "institution": "示例机构",
            "title": "公开材料",
            "date": "2026-01-01",
            "claim": "用于测试生成器的来源字段与超链接",
            "accessed": "2026-09-03",
            "url": "https://example.com/source",
        }
    ],
}


def run_script(
    name: str, *args: object, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *(str(arg) for arg in args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


class PortabilityTests(unittest.TestCase):
    def test_skill_frontmatter_and_references(self) -> None:
        content = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"\A---\n(.*?)\n---\n", content, flags=re.DOTALL)
        self.assertIsNotNone(match)
        frontmatter = match.group(1)
        self.assertRegex(frontmatter, r"(?m)^name: article-writing$")
        self.assertRegex(frontmatter, r"(?m)^description: .+$")
        self.assertRegex(frontmatter, r"(?m)^metadata:$")
        self.assertRegex(frontmatter, r"(?m)^  runtime: .+$")
        self.assertRegex(frontmatter, r"(?m)^  dumate:$")
        self.assertRegex(frontmatter, r"(?m)^    displayName: .+$")
        self.assertRegex(frontmatter, r"(?m)^    sensitive: false$")
        self.assertEqual(SKILL_ROOT.name, "article-writing")
        for relative in re.findall(r"\]\((references/[^)]+)\)", content):
            self.assertTrue((SKILL_ROOT / relative).is_file(), relative)

    def test_runtime_files_contain_no_maintainer_path(self) -> None:
        home_patterns = (
            re.compile(r"/Users/[^/\s]+/"),
            re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+\\"),
            re.compile(r"/home/[^/\s]+/"),
        )
        for path in SKILL_ROOT.rglob("*"):
            if path.suffix.lower() not in {".py", ".md", ".yaml", ".yml"}:
                continue
            text = path.read_text(encoding="utf-8")
            for pattern in home_patterns:
                self.assertIsNone(pattern.search(text), f"{path} contains an absolute home path")

    def test_environment_and_font_checks_from_external_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            cwd = Path(temp_value)
            environment = run_script("check_environment.py", "--json", cwd=cwd)
            self.assertEqual(environment.returncode, 0, environment.stderr)
            report = json.loads(environment.stdout)
            self.assertTrue(report["core_ok"])
            self.assertTrue(all(item["available"] for item in report["fonts"]))
            fonts = run_script("font_preflight.py", "--json", cwd=cwd)
            self.assertEqual(fonts.returncode, 0, fonts.stderr)
            self.assertTrue(json.loads(fonts.stdout)["ok"])

    def test_build_validate_and_no_implicit_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            cwd = Path(temp_value)
            source = cwd / "article.json"
            output = cwd / "article.docx"
            source.write_text(json.dumps(PAYLOAD, ensure_ascii=False), encoding="utf-8")
            built = run_script("build_article_docx.py", source, output, cwd=cwd)
            self.assertEqual(built.returncode, 0, built.stderr)
            self.assertTrue(output.is_file())
            validated = run_script("validate_article_docx.py", output, cwd=cwd)
            self.assertEqual(validated.returncode, 0, validated.stderr)
            repeated = run_script("build_article_docx.py", source, output, cwd=cwd)
            self.assertNotEqual(repeated.returncode, 0)
            self.assertIn("--force", repeated.stderr)
            forced = run_script("build_article_docx.py", source, output, "--force", cwd=cwd)
            self.assertEqual(forced.returncode, 0, forced.stderr)

    def test_markdown_input(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            cwd = Path(temp_value)
            source = cwd / "article.md"
            output = cwd / "article.docx"
            source.write_text(
                "# 测试标题\n\n"
                "> 摘要：测试摘要。\n\n"
                "## 一、主要问题\n\n测试问题。\n\n"
                "## 二、有关建议\n\n测试建议。\n\n"
                "## 数据及案例来源（供核验）\n\n"
                "- 示例机构 | 公开材料 | 2026-01-01 | 测试论据 | 2026-09-03 | https://example.com/source\n",
                encoding="utf-8",
            )
            built = run_script("build_article_docx.py", source, output, cwd=cwd)
            self.assertEqual(built.returncode, 0, built.stderr)
            validated = run_script("validate_article_docx.py", output, cwd=cwd)
            self.assertEqual(validated.returncode, 0, validated.stderr)

    def test_cp1252_console_does_not_crash(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            cwd = Path(temp_value)
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "cp1252"

            environment = run_script("check_environment.py", "--json", cwd=cwd, env=env)
            self.assertEqual(environment.returncode, 0, environment.stderr)
            self.assertTrue(json.loads(environment.stdout)["core_ok"])

            archive = cwd / "Article_Writing-Codex.zip"
            packaged = run_script(
                "package_skill.py", archive, "--target", "codex", cwd=cwd, env=env
            )
            self.assertEqual(packaged.returncode, 0, packaged.stderr)
            self.assertTrue(archive.is_file())

            source = cwd / "article.json"
            output = cwd / "article.docx"
            source.write_text(json.dumps(PAYLOAD, ensure_ascii=False), encoding="utf-8")
            built = run_script("build_article_docx.py", source, output, cwd=cwd, env=env)
            self.assertEqual(built.returncode, 0, built.stderr)
            validated = run_script("validate_article_docx.py", output, cwd=cwd, env=env)
            self.assertEqual(validated.returncode, 0, validated.stderr)

    def test_missing_dependency_and_tool_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            cwd = Path(temp_value)
            source = cwd / "article.json"
            output = cwd / "article.docx"
            source.write_text(json.dumps(PAYLOAD, ensure_ascii=False), encoding="utf-8")
            missing_docx = subprocess.run(
                [sys.executable, "-S", str(SCRIPTS / "build_article_docx.py"), str(source), str(output)],
                cwd=cwd,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(missing_docx.returncode, 0)
            self.assertIn("requirements.txt", missing_docx.stderr)
            self.assertNotIn("Traceback", missing_docx.stderr)

            empty_fonts = cwd / "empty-fonts"
            empty_fonts.mkdir()
            missing_fonts = run_script(
                "check_environment.py", "--fonts-dir", empty_fonts, "--json", cwd=cwd
            )
            self.assertNotEqual(missing_fonts.returncode, 0)
            self.assertFalse(json.loads(missing_fonts.stdout)["core_ok"])

            missing_office = run_script(
                "render_article_docx.py",
                output,
                cwd / "pages",
                "--libreoffice",
                cwd / "does-not-exist",
                cwd=cwd,
            )
            self.assertNotEqual(missing_office.returncode, 0)
            self.assertIn("LibreOffice", missing_office.stderr)
            self.assertNotIn("Traceback", missing_office.stderr)

    def test_three_client_archives_are_deterministic_and_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            cwd = Path(temp_value)
            expected = {
                "codex": "article-writing/SKILL.md",
                "claude-code": ".claude/skills/article-writing/SKILL.md",
                "dumate": "article-writing/SKILL.md",
            }
            core_hashes = {}
            archive_hashes = {}
            for target, skill_member in expected.items():
                output = cwd / f"Article_Writing-{target}.zip"
                result = run_script(
                    "package_skill.py", output, "--target", target, cwd=cwd
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                archive_hashes[target] = hashlib.sha256(output.read_bytes()).hexdigest()
                with zipfile.ZipFile(output) as archive:
                    names = set(archive.namelist())
                    root = skill_member.rsplit("/", 1)[0]
                    self.assertIn(f"{root}/LICENSE", names)
                    self.assertIn(f"{root}/NOTICE", names)
                    self.assertIn(f"{root}/tests/cases.json", names)
                    self.assertIn(f"{root}/scripts/console_io.py", names)
                    self.assertFalse(
                        any("__pycache__" in name or name.endswith(".DS_Store") for name in names)
                    )
                    core_hashes[target] = hashlib.sha256(archive.read(skill_member)).hexdigest()
                    if target == "codex":
                        self.assertIn("article-writing/agents/openai.yaml", names)
                    else:
                        self.assertFalse(any("/agents/" in name for name in names))

            self.assertEqual(len(set(core_hashes.values())), 1)

            repeated = cwd / "Article_Writing-codex-repeated.zip"
            result = run_script(
                "package_skill.py", repeated, "--target", "codex", cwd=cwd
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                archive_hashes["codex"], hashlib.sha256(repeated.read_bytes()).hexdigest()
            )

    def test_render_when_tools_are_available(self) -> None:
        if not ((shutil.which("soffice") or shutil.which("libreoffice")) and shutil.which("pdftoppm")):
            self.skipTest("LibreOffice and pdftoppm are not both available")
        with tempfile.TemporaryDirectory() as temp_value:
            cwd = Path(temp_value)
            source = cwd / "article.json"
            docx = cwd / "article.docx"
            pages = cwd / "pages"
            source.write_text(json.dumps(PAYLOAD, ensure_ascii=False), encoding="utf-8")
            built = run_script("build_article_docx.py", source, docx, cwd=cwd)
            self.assertEqual(built.returncode, 0, built.stderr)
            rendered = run_script("render_article_docx.py", docx, pages, cwd=cwd)
            self.assertEqual(rendered.returncode, 0, rendered.stderr)
            self.assertTrue(list(pages.glob("page-*.png")))


if __name__ == "__main__":
    unittest.main()
