export interface LlmModel {
  modelId: string;
  name: string;
  description?: string;
}

interface ChatMessage {
  role: "system" | "user" | "assistant";
  content: string;
}

interface StreamCallbacks {
  onText: (content: string) => void;
}

function apiBaseUrl() {
  return (process.env.LLM_BASE_URL || "https://api.openai.com/v1").replace(/\/$/, "");
}

function requireApiKey() {
  const apiKey = process.env.LLM_API_KEY;
  if (!apiKey) {
    throw new Error("未配置 LLM_API_KEY。请在服务器 .env 中配置自有 OpenAI 兼容 API Key。");
  }
  return apiKey;
}

export function getDefaultModel() {
  return process.env.LLM_MODEL || "gpt-4o-mini";
}

export function getLlmStatus() {
  const key = process.env.LLM_API_KEY;
  return {
    configured: Boolean(key),
    baseUrl: apiBaseUrl(),
    defaultModel: getDefaultModel(),
    apiKey: key ? `${key.slice(0, 6)}****${key.slice(-4)}` : undefined,
  };
}

export async function listModels(): Promise<LlmModel[]> {
  const response = await fetch(`${apiBaseUrl()}/models`, {
    headers: { Authorization: `Bearer ${requireApiKey()}` },
  });

  if (!response.ok) {
    throw new Error(`获取模型列表失败：${response.status} ${await response.text()}`);
  }

  const payload = await response.json() as { data?: Array<{ id: string }> };
  return (payload.data || []).map((model) => ({ modelId: model.id, name: model.id }));
}

export async function streamChat(messages: ChatMessage[], model: string, callbacks: StreamCallbacks) {
  const response = await fetch(`${apiBaseUrl()}/chat/completions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${requireApiKey()}`,
    },
    body: JSON.stringify({
      model,
      messages,
      stream: true,
      temperature: 0.4,
    }),
  });

  if (!response.ok || !response.body) {
    throw new Error(`模型请求失败：${response.status} ${await response.text()}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let fullResponse = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line.startsWith("data:")) continue;
      const data = line.slice(5).trim();
      if (data === "[DONE]") continue;

      try {
        const chunk = JSON.parse(data) as { choices?: Array<{ delta?: { content?: string } }> };
        const content = chunk.choices?.[0]?.delta?.content;
        if (content) {
          fullResponse += content;
          callbacks.onText(content);
        }
      } catch {
        // 忽略上游非 JSON 心跳行，保证流式输出不中断。
      }
    }
  }

  return fullResponse;
}
