import AsyncStorage from "@react-native-async-storage/async-storage";
import { API_BASE_URL } from "../config/env";
import { getAuthToken } from "./auth";

const LAST_PLAN_CACHE_KEY = "vayuplan_last_plan_v1";

async function authHeaders(): Promise<Record<string, string>> {
  const token = await getAuthToken();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

export async function checkApiHealth(): Promise<{ status: string; timestamp?: string }> {
  const res = await fetch(`${API_BASE_URL}/healthz`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function fetchDailyPlan(lat = 28.6315, lng = 77.2167) {
  try {
    const res = await fetch(`${API_BASE_URL}/v1/plan`, {
      method: "POST",
      headers: await authHeaders(),
      body: JSON.stringify({ lat, lng }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    await AsyncStorage.setItem(LAST_PLAN_CACHE_KEY, JSON.stringify(data));
    return { ...data, offline: false };
  } catch (err) {
    const cached = await AsyncStorage.getItem(LAST_PLAN_CACHE_KEY);
    if (cached) {
      return { ...JSON.parse(cached), offline: true };
    }
    throw err;
  }
}

export async function askAssistant(question: string, lat = 28.6315, lng = 77.2167) {
  const res = await fetch(`${API_BASE_URL}/v1/chat`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify({ question, lat, lng }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}
