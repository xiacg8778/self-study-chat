import { useState, useEffect, useCallback } from "react";
import { Button, Input, MessagePlugin, Tag, Loading } from "tdesign-react";
import { CheckCircleFilledIcon, CloseCircleFilledIcon, RefreshIcon } from "tdesign-icons-react";
import { CustomAgent } from "../types";

interface SettingsPageProps {
  agents: CustomAgent[];
  onAdd: (agent: Omit<CustomAgent, "id" | "createdAt" | "updatedAt">) => CustomAgent;
  onUpdate: (id: string, updates: Partial<Omit<CustomAgent, "id" | "createdAt">>) => void;
  onDelete: (id: string) => void;
}

interface ProviderStatus {
  isLoggedIn: boolean;
  checking: boolean;
  apiKey?: string;
  envVars?: { baseUrl?: string };
  error?: string;
}

export function SettingsPage({ agents, onAdd, onUpdate, onDelete }: SettingsPageProps) {
  const [status, setStatus] = useState<ProviderStatus>({ isLoggedIn: false, checking: true });
  const [showCreate, setShowCreate] = useState(false);
  const [draft, setDraft] = useState({ name: "", description: "", systemPrompt: "" });

  const refreshStatus = useCallback(async () => {
    setStatus((previous) => ({ ...previous, checking: true }));
    try {
      const response = await fetch("/api/check-login");
      const data = await response.json();
      setStatus({ isLoggedIn: data.isLoggedIn, checking: false, apiKey: data.apiKey, envVars: data.envVars, error: data.error });
    } catch (error: any) {
      setStatus({ isLoggedIn: false, checking: false, error: error?.message || "无法连接服务端" });
    }
  }, []);

  useEffect(() => { refreshStatus(); }, [refreshStatus]);

  const createAgent = () => {
    if (!draft.name.trim() || !draft.systemPrompt.trim()) {
      MessagePlugin.warning("请填写名称和系统提示词");
      return;
    }
    onAdd({ ...draft, icon: "Bot", color: "#0052d9" });
    setDraft({ name: "", description: "", systemPrompt: "" });
    setShowCreate(false);
    MessagePlugin.success("自定义 Agent 已创建");
  };

  return (
    <div className="flex-1 overflow-y-auto p-6">
      <div className="max-w-3xl mx-auto space-y-8">
        <div>
          <h1 className="text-2xl font-semibold mb-2" style={{ color: "var(--td-text-color-primary)" }}>设置</h1>
          <p style={{ color: "var(--td-text-color-secondary)" }}>管理独立模型服务与自定义 Agent</p>
        </div>

        <section className="p-5 rounded-xl border" style={{ borderColor: "var(--td-component-border)", backgroundColor: "var(--td-bg-color-container)" }}>
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-medium" style={{ color: "var(--td-text-color-primary)" }}>模型服务</h2>
              <p className="text-sm mt-1" style={{ color: "var(--td-text-color-secondary)" }}>此独立服务只使用服务器环境变量中的 OpenAI 兼容 API Key，不读取 WorkBuddy 或 CodeBuddy CLI 登录态。</p>
            </div>
            <Button variant="text" icon={<RefreshIcon />} onClick={refreshStatus} loading={status.checking}>刷新</Button>
          </div>
          <div className="mt-4 flex items-center gap-3">
            {status.checking ? <Loading size="small" /> : status.isLoggedIn ? <CheckCircleFilledIcon size="20px" style={{ color: "var(--td-success-color)" }} /> : <CloseCircleFilledIcon size="20px" style={{ color: "var(--td-error-color)" }} />}
            <span style={{ color: "var(--td-text-color-primary)" }}>{status.checking ? "正在检查配置..." : status.isLoggedIn ? "已配置自有 API Key" : "未配置 API Key"}</span>
            {status.apiKey && <Tag variant="outline">{status.apiKey}</Tag>}
          </div>
          {status.envVars?.baseUrl && <p className="text-xs mt-3 font-mono" style={{ color: "var(--td-text-color-placeholder)" }}>LLM_BASE_URL={status.envVars.baseUrl}</p>}
          <div className="mt-4 p-3 rounded-lg text-sm" style={{ backgroundColor: "var(--td-bg-color-secondarycontainer)", color: "var(--td-text-color-secondary)" }}>
            在服务器的 <code>.env</code> 配置 <code>LLM_BASE_URL</code>、<code>LLM_API_KEY</code> 与 <code>LLM_MODEL</code> 后重启服务。密钥不会经过浏览器、不会写入 SQLite，也不会提交仓库。
          </div>
          {status.error && <p className="text-xs mt-3" style={{ color: "var(--td-error-color)" }}>{status.error}</p>}
        </section>

        <section>
          <div className="flex justify-between items-center mb-4">
            <div>
              <h2 className="text-lg font-medium" style={{ color: "var(--td-text-color-primary)" }}>Agent 配置</h2>
              <p className="text-sm mt-1" style={{ color: "var(--td-text-color-secondary)" }}>内置陪学 Agent 不可删除；自定义 Agent 只存储在当前浏览器。</p>
            </div>
            <Button theme="primary" onClick={() => setShowCreate((value) => !value)}>{showCreate ? "取消" : "创建 Agent"}</Button>
          </div>

          {showCreate && <div className="p-5 mb-5 rounded-xl border space-y-3" style={{ borderColor: "var(--td-component-border)" }}>
            <Input value={draft.name} onChange={(value) => setDraft((previous) => ({ ...previous, name: value as string }))} placeholder="Agent 名称" />
            <Input value={draft.description} onChange={(value) => setDraft((previous) => ({ ...previous, description: value as string }))} placeholder="简介（可选）" />
            <Input value={draft.systemPrompt} onChange={(value) => setDraft((previous) => ({ ...previous, systemPrompt: value as string }))} placeholder="系统提示词" />
            <Button theme="primary" onClick={createAgent}>保存</Button>
          </div>}

          <div className="space-y-3">
            {agents.map((agent) => {
              const builtin = ["self-study-tutor", "self-study-system", "default"].includes(agent.id);
              return <div key={agent.id} className="p-4 rounded-xl border flex items-center justify-between gap-4" style={{ borderColor: "var(--td-component-border)", backgroundColor: "var(--td-bg-color-container)" }}>
                <div><div className="font-medium" style={{ color: "var(--td-text-color-primary)" }}>{agent.name}</div><div className="text-sm mt-1" style={{ color: "var(--td-text-color-secondary)" }}>{agent.description}</div></div>
                {builtin ? <Tag theme="primary" variant="light">内置</Tag> : <Button theme="danger" variant="text" onClick={() => { onDelete(agent.id); MessagePlugin.success("Agent 已删除"); }}>删除</Button>}
              </div>;
            })}
          </div>
        </section>
      </div>
    </div>
  );
}
