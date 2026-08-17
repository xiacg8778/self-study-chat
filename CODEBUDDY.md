# 项目上下文入口

本项目继承 `../工作区总则.md` 和工作区 `.codebuddy/rules/`。

## 恢复顺序

1. 读取 `../CODEBUDDY.md` 和 `../工作区总则.md`。
2. 读取本项目 `README.md`。
3. 按需读取 `progress.md`、`notes.md`、`todo.md` 和关键设计文档。
4. 修改前检查现有文件、已有改动、运行方式和验证命令。

## 项目专属约束

- 项目代码、资料、输出、测试和临时文件保留在本目录内。
- 技术栈锁定：React 18 + Vite 5 + TDesign React（前端）；Express 4 + CodeBuddy Agent SDK `@tencent-ai/agent-sdk`（后端）。升级依赖须重新构建验证。
- 内置 Agent（`self-study-tutor` / `self-study-skill` / `default`）不可被用户删除；其人格与加载顺序必须与 Project012 产物（`release/self-study-tutor/agents/self-study-tutor.md`、`release/self-study-system/SKILL.md`）保持一致，012 更新时须同步修订 `app/src/hooks/useAgents.ts`。
- 路径硬编码统一放 `app/src/config.ts` 的 `PATHS`；换机器时只改这一处。
- 不写入密钥、token、cookie、`.env`；只保留 `.env.example`。学习记录不落本项目目录，权威源为 `~/.workbuddy/self-study`（config.json 的 records_dir）。
- 验收标准：`npm run build` 零错误；dev 起后 `/api/health` ok；新建对话可见两个学习 Agent 且 defaultCwd 自动填充。

