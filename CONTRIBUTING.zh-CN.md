# 贡献指南

[English (default)](CONTRIBUTING.md) | 简体中文

感谢参与 DualShare XN。本项目是安全敏感的离线存储参考实现，优先小而可审计的改动，而非大范围重写。

## 1. 开发环境

要求 Python 3.8+（已在 3.8.8 实测；CI 同时跑 3.12）。核心与测试不需要第三方包。

```sh
python -m unittest discover -s tests -v
python -m pip install -e .          # 可选：可编辑安装
python -m dualshare.demo            # 或：PYTHONPATH=src python -m dualshare.demo
python scripts/check_docs_links.py
```

可选的本地检查：

```sh
python -m compileall -q src tests scripts
bash -n scripts/check_controller.sh scripts/install_controller.sh
```

## 2. 项目红线（不可破坏的不变量）

1. **数据路径不联网**：核心模块不得导入 `socket`、`http` 或遥测库。
2. **单所有者卷**：主机永远拿不到原始块设备；挂载点归控制器独占。
3. **DSXN/1 兼容**：未经协议版本升级、迁移说明与双向兼容测试，不得改线格式或 MAC 输入。
4. **失败即拒绝（fail closed）**：路径沙箱、卷 UUID 校验、HMAC、严格 `seq`、跨平台文件名校验在不确定时必须拒绝。
   不得通过放宽断言、白名单或重置基线来让测试变绿。
5. **每个行为修复必须配回归测试**（适用时含正反用例）。新的协议/安全行为必须配失败用例。
6. **诚实边界**：不得把软件 L0 测试说成硬件/量产认证，不得宣称专利已授权或 FTO 通过；发现或证据变化时同步更新
   `docs/en/analysis.md` 与 `docs/zh-CN/analysis.md`。
7. **核心保持仅标准库**；`pyserial==3.5` 仅作为真实串口的可选运行时依赖（已在 `pyproject.toml` 声明）。

## 3. 文档规范

- **默认语言为英文**：先改 `README.md` 与 `docs/en/*.md`。
- 同一变更内同步更新中文翻译（`README.zh-CN.md`、`docs/zh-CN/*.md`、`CHANGELOG.zh-CN.md`），保持文件名与章节结构一致。
- 使用相对 Markdown 链接；CI 运行 `scripts/check_docs_links.py`。
- 不得包含真实硬件序列号、私钥、令牌、客户数据或厂商二进制文件。

## 4. 提交与 PR 约定

- 使用 Conventional Commits，带 scope 与简洁中文说明，例如
  `fix(store): 修复上传失败后占位残留`、`docs(readme): 补充英文默认说明`。
- 一次提交一个逻辑变更；按路径显式暂存（避免盲用 `git add -A`）。
- 按 PR 模板填写：变更摘要、实际执行的测试与输出、未验证边界、安全影响。
- 不得提交真实密钥（`*.key`）、凭据、磁盘镜像、日志或构建产物；`.gitignore` 已覆盖常见项。

## 5. 安全漏洞报告

不要为漏洞开公开 Issue。请遵循 [`SECURITY.md`](SECURITY.md)，使用本仓库 GitHub 私有漏洞报告渠道。
