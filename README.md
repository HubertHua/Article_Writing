# Article_Writing

面向政协、民主党派和行业一线视角的社情民意信息研究与写作技能。它能够完成选题、事实核验、问题—建议论证、来源整理，并生成符合指定方正字体和版式合同的 DOCX。

本项目遵循 [Agent Skills](https://agentskills.io/) 开放格式，并由同一份核心源码分别生成 Codex、Claude Code 和百度 DuMate 安装包。

## 功能

- 根据行业视角、报送层级和时效要求筛选选题。
- 联网核验会变化的政策、数据、机构和案例。
- 建立“问题—形成机制—建议工具—实施主体—验收方式”映射。
- 生成带真实超链接和核验来源清单的 DOCX。
- 校验字体、字号、固定行距、页面尺寸、超链接和个人元数据。
- 将 DOCX 渲染为逐页 PNG，供最终视觉验收。

## 环境要求

- Python 3.10 或更高版本
- `python-docx`（DOCX 生成）
- LibreOffice 和 Poppler（可选但推荐，用于 DOCX → PDF → PNG 视觉验收）
- 网络访问（核验当前政策、数据和案例时需要）

安装 Python 依赖：

```bash
python -m venv .venv
```

macOS/Linux：

```bash
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell：

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

如果使用的是已解压的发布 ZIP，可直接安装技能目录内的依赖文件：

```bash
python -m pip install -r /path/to/article-writing/requirements.txt
```

检查环境（命令可以从任意工作目录执行）：

```bash
python /path/to/article-writing/scripts/check_environment.py
```

该命令只检查环境，不会安装软件、修改系统字体或读取客户端私有配置。

## 安装到客户端

### Codex

解压 `Article_Writing-Codex.zip`，将其中的 `article-writing/` 放入 Codex 支持的个人或项目技能目录。显式调用 `$article-writing`，也可以根据描述自动触发。

### Claude Code

在项目根目录解压 `Article_Writing-ClaudeCode.zip`，得到 `.claude/skills/article-writing/`。个人安装时可将其中的 `article-writing/` 放入 `~/.claude/skills/`。显式调用 `/article-writing`，也可以根据描述自动触发。

### DuMate

打开“技能”，选择“安装技能”，通过 URL 或上传 `Article_Writing-DuMate.zip` 导入。包内包含 DuMate 展示与安全元数据以及 `tests/cases.json`，安装后在技能管理中启用。

不同客户端只负责发现和加载技能；研究、写作、DOCX 构建和验收流程均来自同一份技能包。完整兼容说明见 [compatibility.md](article-writing/references/compatibility.md)。

## 本地使用脚本

以下命令中的 `/path/to/article-writing` 是包含 `SKILL.md` 的技能目录，不要求当前工作目录位于仓库内。

```bash
# 环境与字体检查
python /path/to/article-writing/scripts/check_environment.py
python /path/to/article-writing/scripts/font_preflight.py

# 从 JSON 或 Markdown 生成 DOCX
python /path/to/article-writing/scripts/build_article_docx.py input.json output.docx

# OOXML 结构校验
python /path/to/article-writing/scripts/validate_article_docx.py output.docx

# 渲染为逐页 PNG；添加 --emit-pdf 可保留 PDF
python /path/to/article-writing/scripts/render_article_docx.py output.docx rendered-pages
```

各脚本的完整参数使用 `--help` 查看。已有输出默认不会被覆盖；需要覆盖时显式传入 `--force`。

## 创建发布包

```bash
python article-writing/scripts/package_skill.py dist/Article_Writing-Codex.zip --target codex
python article-writing/scripts/package_skill.py dist/Article_Writing-ClaudeCode.zip --target claude-code
python article-writing/scripts/package_skill.py dist/Article_Writing-DuMate.zip --target dumate
```

Codex 与 DuMate 归档根目录为 `article-writing/`；Claude Code 归档保留 `.claude/skills/article-writing/` 安装外层。Codex 包包含 `agents/openai.yaml`，Claude Code 和 DuMate 包排除该专属目录。三个归档均包含同一份核心技能、`LICENSE` 和 `NOTICE`，不存在需要分别维护的技能源码。该脚本不会安装技能或修改用户目录。

## 测试

```bash
python -m unittest discover -s tests -v
```

GitHub Actions 在 Ubuntu、macOS 和 Windows 上运行核心测试并构建三个客户端安装包，在 Ubuntu 上执行 LibreOffice/Poppler 渲染冒烟测试。

## 项目结构

```text
article-writing/
├── SKILL.md
├── requirements.txt
├── agents/openai.yaml
├── assets/fonts/
├── references/
├── tests/cases.json
└── scripts/
```

`agents/openai.yaml` 仅提供 Codex 可选界面元数据，不属于核心运行依赖；其他客户端可以安全忽略。

## 许可证

项目源代码、技能说明和项目文档采用 [Apache License 2.0](LICENSE)。方正字体是经授权分发的第三方资产，不因包含在本仓库中而自动适用 Apache-2.0；详见 [NOTICE](NOTICE)。

## 贡献与安全

提交问题或改进前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。安全问题请按 [SECURITY.md](SECURITY.md) 中的方式报告，不要在公开 Issue 中披露未修复漏洞。
