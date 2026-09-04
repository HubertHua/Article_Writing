# Article Writing Skill

面向政协、民主党派和行业一线视角的社情民意信息研究与写作技能。它能够完成选题、事实核验、问题—建议论证、来源整理，并生成符合指定方正字体和版式合同的 DOCX。

本项目遵循 [Agent Skills](https://agentskills.io/) 开放格式，同一份技能包可用于 Codex、Claude Code、WorkBuddy、DuMate，以及其他兼容 Agent Skills 的客户端。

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

将完整的 `article-writing` 目录复制或解压到 Codex 的个人技能目录，或者放入项目级技能目录。保持目录名为 `article-writing`，并确保其下一级直接包含 `SKILL.md`。

### Claude Code

个人安装位置为 `~/.claude/skills/article-writing/`；项目安装位置为 `.claude/skills/article-writing/`。可通过 `/article-writing` 手动调用，也可由 Claude 根据 `description` 自动选择。

### WorkBuddy

在 WorkBuddy 的技能市场或技能管理界面选择创建/导入技能，上传 `article-writing-workbuddy.zip`。安装后可在会话中选择或调用该技能。

### DuMate

打开“技能”，选择“安装技能”，通过 URL 或上传标准版 `article-writing.zip` 导入。安装后在技能管理中启用。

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
python article-writing/scripts/package_skill.py dist/article-writing.zip
python article-writing/scripts/package_skill.py dist/article-writing-workbuddy.zip --target workbuddy
```

标准归档根目录为 `article-writing/`。WorkBuddy 归档采用其官方要求的 `skills/article-writing/` 结构，并在打包时从标准元数据生成所需的中英文说明、版本和作者字段。两种归档都包含技能运行文件以及 `LICENSE`、`NOTICE`；适配清单由脚本生成，不存在第二份需要同步维护的技能源码。该脚本不会安装技能或修改用户目录。

## 测试

```bash
python -m unittest discover -s tests -v
```

GitHub Actions 在 Ubuntu、macOS 和 Windows 上运行核心测试，并在 Ubuntu 上执行 LibreOffice/Poppler 渲染冒烟测试。

## 项目结构

```text
article-writing/
├── SKILL.md
├── requirements.txt
├── agents/openai.yaml
├── assets/fonts/
├── references/
└── scripts/
```

`agents/openai.yaml` 仅提供 Codex 可选界面元数据，不属于核心运行依赖；其他客户端可以安全忽略。

## 许可证

项目源代码、技能说明和项目文档采用 [Apache License 2.0](LICENSE)。方正字体是经授权分发的第三方资产，不因包含在本仓库中而自动适用 Apache-2.0；详见 [NOTICE](NOTICE)。

## 贡献与安全

提交问题或改进前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。安全问题请按 [SECURITY.md](SECURITY.md) 中的方式报告，不要在公开 Issue 中披露未修复漏洞。
