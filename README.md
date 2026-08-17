# Project013_自学伴学助手Web

## 目标

基于 CodeBuddy Agent SDK（TypeScript）搭建「自学伴学助手」Web 应用：把 Project012 自学体系（v2.1 / 契约 C2.1）的两种形态——**Skill 版**（指针式加载协议文档体系）与**专家版**（开箱即用的人格化陪学师）——封装为内置 Agent，通过浏览器对话使用，替代在 WorkBuddy 主对话中手动触发。

## 范围

- 技术栈：React 18 + Vite 5 + TDesign React + Tailwind（前端）；Express 4 + SSE + CodeBuddy Agent SDK + SQLite（后端）。
- 内置三个 Agent：`self-study-tutor`（专家版，默认）、`self-study-skill`（Skill 版，依赖 `~/.workbuddy/skills/self-study-system/`）、`default`（通用助手，模板保留）。
- 内置 Agent 不可删除；用户仍可在设置页自建 Agent。
- 两种学习 Agent 均带 `defaultCwd`：新建会话自动填充工作目录（专家版→记录库 `~/.workbuddy/self-study`；Skill 版→skill 目录）。
- 认证支持 API Key / Auth Token（`.env` 或设置页），内置零依赖 `.env` 加载器。
- 不在本项目存放真实学生数据、密钥；学习记录仍以 `~/.workbuddy/self-study`（records_dir）为权威。

## 关键文件

- `app/`：应用根（模板自 codebuddy-chat-web 1.0.0 scaffold，已定制）。
- `app/src/config.ts`：应用名与 PATHS（skillDir / recordsDir / configFile）。
- `app/src/hooks/useAgents.ts`：内置 Agent 定义（专家版人格 + Skill 版指针式加载协议）。
- `app/src/pages/ChatPage.tsx`：Agent 选择联动 defaultCwd / 权限模式。
- `app/server/index.ts`：Express + SSE + SDK query；`.env` 加载器。
- `app/.env.example`：认证变量样例。

## 当前状态

v1.0.0 已完成并通过真实运行验证（2026-08-14）：

- 构建：`npm run build`（tsc -b + vite build）零错误。
- 真实对话闭环：glm-5.2 简单对话（SSE 流式 + done）；Skill 版 Agent 以 `cwd=skill 目录 + acceptEdits` 真实调用 Read 工具读取 `00_体系全景` 并准确概括体系理念后正常收尾。
- 权限机制：default 模式下 Read/Bash 工具正确触发权限请求并挂起等待批准。
- 关键修复：`query()` 显式传 `env: { CODEBUDDY_HOST: 'cli' }`，规避独立进程中敏感防护 SandboxCenterPort 缺失导致的 fail-close 拒绝（详见踩坑记录）；默认模型改为 glm-5.2（本账号无 claude 系权限）。

## 运行或使用方式

```bash
cd app
npm install
cp .env.example .env   # 填入 CODEBUDDY_API_KEY 或 AUTH_TOKEN（也可启动后在设置页配置）
npm run dev            # 前端 :5173 / 后端 :3000
```

打开 http://localhost:5173，新建对话时选择「自学陪学师（专家版）」或「自学系统（Skill 版）」。

## 验证方式

- `npm run build`（tsc -b + vite build）零错误。
- dev server 启动后 `/api/health` 返回 ok；`/api/check-login` 反映认证状态。
- 前端新建对话页出现三个内置 Agent，选择学习 Agent 后工作目录自动填充。
- 真实对话冒烟：专家版回答陪学问题；Skill 版能读取 skill 目录协议文档（工具调用可见 Read 动作）。

## 下次动作

1. 浏览器实际使用两个学习 Agent 完成一次完整陪学（画像采集 → 拆解 → 执行 → 收尾），观察记录写入 `~/.workbuddy/self-study`。
2. 视使用体验决定是否加"学习看板入口"（读取记录库 dashboard.html）。
3. Project012 体系升级时同步修订 `app/src/hooks/useAgents.ts` 中的两份内置 Agent 提示词。

## 与 Project012 的关系

内容源：`Project012_自学系统/release/dist/self-study-system.zip`（Skill 版）与 `self-study-tutor.zip`（专家版）。本项目只引用安装产物，不修改 012 体系文件；两形态的规则权威源仍在 012 契约（runtime-contract.json + 总纲）。
