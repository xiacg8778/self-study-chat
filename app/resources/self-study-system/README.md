# 自学系统 · 通用版分发包

儿童长期自学陪学体系（提示词体系 v2.1 / 契约 C2.1）的**通用可分发版本**：协议文档 + 机器契约 + 校验脚本 + 看板生成器 + 空画像模板 + config 初始化引导，**不含任何真实学生数据**。

## 适用对象

- 想给孩子建立"可追溯自学闭环"的其他家庭
- 研究该体系的研究者/开发者
- 需要在多个客户端间接续使用的场景

## 包内结构

```
self-study-system-generic/
├── SKILL.md                  # 技能入口（触发词/加载顺序/工作流/持久化约定）
├── 00~41 协议文档（20 份）    # 体系全景/总纲/内核/组件/适配包/每日协议/自检
├── contracts/                # 机器运行契约 runtime-contract.json
├── schemas/                  # 3 份 Draft 2020-12 JSON Schema
├── examples/                 # 6 份契约示例（脱敏）
├── scripts/                  # 校验脚本 ×3 + 看板生成器 + 目录初始化 + OpenMAIC 转换
├── tests/                    # 回归测试（37 项）
├── templates/                # 空画像模板 profile.template.json
└── 初始化引导.md              # 安装 / config 初始化 / 同步配置 / 日常使用
```

## 快速开始

```bash
# 1. 安装：解压后放入技能目录（WorkBuddy: ~/.workbuddy/skills/）
# 2. 校验（四条须全过）：
python3 scripts/validate_system_contracts.py --root .
python3 scripts/validate_document_contracts.py --root .
python3 -m unittest discover -s tests -v
python3 scripts/validate_json_schemas.py --root .
# 3. 初始化记录库目录：
python3 scripts/init_records_dir.py --detect   # 探测候选
python3 scripts/init_records_dir.py --set <path>  # 固定
# 4. 新会话 → 说"帮孩子制定自学计划" → 分轮画像采集（昵称首轮必采）
```

完整步骤见 `初始化引导.md`。

## 配置化设计（v2 起）

| 配置项 | 方式 | 位置 |
|---|---|---|
| 记录库目录 | 初始化 `--detect` 推荐 → `--set` 固定 | `~/.workbuddy/self-study/config.json` |
| 资料库同步目标 | 画像采集后询问 → 创建「{昵称}-学习」空间 → `--set-sync` | 同 config.json `sync` 字段 |
| 孩子画像 | 分轮采集 或 填 `templates/profile.template.json` | 记录库 `profile.json` |
| 看板输出 | 自动取记录库同级目录（可用 `--output` 覆盖） | — |

## 更新方式

- 体系文件更新时：同步协议文档与契约 → 重跑四条校验 → 替换技能目录对应文件。
- 本通用版不含家庭私有数据；真实记录请保持在个人记录库（默认 `~/.workbuddy/self-study/records/`），不要放入公共仓库。

## 隐私边界

- 包内无任何真实学生数据（已扫描确认）。
- 记录库含真实数据，属家庭私有，请勿提交公共仓库；建议纳入个人私有备份。

---

*通用版分发包，2026-08-14 生成。*
