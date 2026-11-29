import Constants from "expo-constants";
import { PlanRequest } from "./plan";

function resolveApiBase(): string {
  const envUrl = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/$/, "");
  if (envUrl && /^https?:\/\/[^/:]+/.test(envUrl)) {
    return envUrl;
  }

  const hostUri =
    Constants.expoConfig?.hostUri ??
    (
      Constants as {
        manifest2?: { extra?: { expoClient?: { hostUri?: string } } };
      }
    ).manifest2?.extra?.expoClient?.hostUri;

  const host = hostUri?.split(":")[0];
  if (host) {
    return `http://${host}:8000`;
  }

  return "http://localhost:8000";
}

const API_BASE = resolveApiBase();

export interface ChatRequest extends PlanRequest {
  question: string;
}

export interface ChatResponse {
  answer: string;
  citations: string[];
  emergency_triggered: boolean;
  used_gemini: boolean;
  anonymized_context?: string;
  ungrounded_numbers_flagged?: boolean | string[];
  remaining_daily_quota: number;
  disclaimer: string;
}

export async function sendChatQuestion(
  payload: ChatRequest
): Promise<ChatResponse> {
  const url = `${API_BASE}/v1/chat`;
  let res: Response;
  try {
    res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch (err) {
    throw new Error(`Request to ${url} failed: ${String(err)}`);
  }

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status} from ${url}: ${text.slice(0, 180)}`);
  }

  return (await res.json()) as ChatResponse;
}