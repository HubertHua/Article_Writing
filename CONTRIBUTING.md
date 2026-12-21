# Contributing

感谢改进 Article_Writing。

## 开发流程

1. Fork 仓库并从 `main` 创建短期分支。
2. 使用 Python 3.10 或更高版本创建隔离环境，并安装 `requirements.txt`。
3. 修改技能时保持 `SKILL.md` 简洁，将条件性细节放入 `references/`。
4. 所有脚本必须从仓库外的当前工作目录运行，不得加入维护者绝对路径或读取私有客户端配置。
5. 运行测试和技能格式校验后再提交 Pull Request。

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python article-writing/scripts/check_environment.py
```

## Pull Request 要求

- 说明修改解决的问题和可观察行为。
- 新增或修改确定性脚本时补充相应测试。
- 不提交生成的 DOCX、PDF、PNG、ZIP、缓存或本机配置。
- 不提交密钥、Token、个人数据或未经授权的第三方资产。
- 涉及字体、模板或其他第三方资产时，在 `NOTICE` 中保留准确的权利边界。

除非提交者另有明确书面声明，向本项目有意提交的贡献依照 Apache 2.0-NC（LicenseRef-Apache-2.0-NC）授权。
