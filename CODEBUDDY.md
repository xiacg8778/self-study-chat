# 项目上下文入口

本项目继承 `../工作区总则.md` 和工作区 `.codebuddy/rules/`。

## 恢复顺序

1. 读取 `../CODEBUDDY.md`、`../工作区总则.md` 与本项目 `README.md`。
2. 检查当前 Git 分支、`.env.example`、`app/resources/self-study-system/` 与 `app/data/` 的忽略规则。
3. 修改前确认运行方式与验证命令。

## 项目专属约束

- 技术栈：React 18 + Vite 5 + TDesign React（前端）；Express 4 + SSE + SQLite（后端）；推理使用自有 OpenAI 兼容 LLM API。
- 禁止恢复 WorkBuddy、CodeBuddy CLI、Agent SDK 或本机绝对路径依赖；服务必须能在无 WorkBuddy 的 Linux 容器上运行。
- 协议资源权威副本为 `app/resources/self-study-system/`。更新该目录时须使用 Project012 的 `release/self-study-system-generic/` 产物，并运行相应契约校验。
- 服务端密钥只读取环境变量；不得新增浏览器端密钥配置或将密钥写入 SQLite、日志、文档、`.env.example`、Git。
- 学习记录只写 `LEARNING_DATA_DIR`（默认 `app/data/learning/`）；该目录必须被 Git 忽略，生产部署必须使用持久卷。
- 公网发布前必须增加访问鉴权；当前未配置用户认证。
- 验收标准：`npm run build` 零错误；`/api/health` 返回 ok；未配置 key 时 `/api/chat` 返回清晰错误；配置兼容 API 后 SSE 对话可正常完成。
