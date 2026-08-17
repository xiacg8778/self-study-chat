# 自学伴学助手 Web

## 定位

这是 Project012「自学系统 v2.1 / 契约 C2.1」的**独立 Web 服务**：不依赖 WorkBuddy 桌面端、CodeBuddy CLI 登录态或本机 Skill 目录。服务端通过自有的 OpenAI Chat Completions 兼容 API 推理，并将协议资源与学习数据纳入应用自身。

## v2.0 独立化改造

1. **自有 LLM API**：服务端只读取 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`；密钥不发往浏览器、不写入 SQLite、不进入 Git。
2. **内置协议资源**：`app/resources/self-study-system/` 打包了 Project012 的 generic 协议包（总纲、运行契约、内核、组件、适配包、Schema 与校验脚本），不再读取 `~/.workbuddy/skills/`。
3. **自建学习记录库**：默认落在 `app/data/learning/`，可通过 `LEARNING_DATA_DIR` 改到 Docker 持久卷；包含 `profile.json`、`plans/`、`records/`、`reports/`。
4. **独立服务端**：Express 提供 SSE 流式对话、会话 SQLite、学习画像与计划/记录/报告保存 API；移除了 `@tencent-ai/agent-sdk` 和工具权限链。

## 技术栈

- 前端：React 18、Vite 5、TDesign React
- 后端：Express 4、SSE、SQLite（better-sqlite3）
- 推理接口：OpenAI `POST /chat/completions` 兼容 API

## 本地运行

```bash
cd app
npm ci
cp .env.example .env
# 编辑 .env：至少设置 LLM_API_KEY；按供应商调整 BASE_URL 与 MODEL
npm run dev
```

前端开发地址为 `http://localhost:5173`，独立后端为 `http://localhost:3000`。生产模式先执行 `npm run build`，再运行 `npm start`；后端会自动托管 `app/dist/`。

## Docker 部署

```bash
cp app/.env.example app/.env
# 编辑 app/.env，设置 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
docker compose up -d --build
```

Compose 会将学习记录挂载到具名卷 `self-study-data`。这只解决运行与持久化，**不等于公网安全**；在腾讯云开放端口或绑定域名之前，必须在 Nginx/Caddy 等反向代理层配置访问鉴权与 HTTPS。

### 环境变量

| 变量 | 必填 | 说明 |
|---|---:|---|
| `LLM_API_KEY` | 是 | 自有模型服务 API Key，仅服务端读取 |
| `LLM_BASE_URL` | 否 | OpenAI 兼容 API 根路径；默认 `https://api.openai.com/v1` |
| `LLM_MODEL` | 否 | 默认模型；默认 `gpt-4o-mini` |
| `LEARNING_DATA_DIR` | 否 | 学习记录目录；生产环境建议映射到持久卷 |
| `PORT` | 否 | 服务端端口；默认 `3000` |

## 数据与安全边界

- `.env`、`app/data/`、构建产物和依赖均由 `.gitignore` 排除。
- 每个学习部署实例有自己的记录库；若从旧版迁移真实学习数据，应人工审核后一次性复制，不进行双写。
- 应用目前未包含用户登录/访问控制。公网部署前必须在反向代理或应用层增加访问鉴权，避免 API Key 被未授权访问者消耗。

## API 摘要

- `GET /api/health`：服务状态与模型供应商配置状态
- `GET /api/models`：上游可用模型；失败时回退至 `LLM_MODEL`
- `POST /api/chat`：SSE 流式对话
- `GET /api/learning-store`：独立学习记录库摘要
- `PUT /api/learning-store/profile`：保存/更新画像
- `POST /api/learning-store/artifacts`：保存 `plan`、`record` 或 `report`

## 验证

```bash
cd app
npm run build
```

构建应无 TypeScript 错误。启动后 `/api/health` 必须返回 `status: "ok"`；未配置 `LLM_API_KEY` 时健康检查仍可用，但 `/api/chat` 会返回明确的配置错误。
