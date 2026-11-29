import Constants from "expo-constants";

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

export type CommuteMode =
  | "car_petrol"
  | "car_diesel"
  | "two_wheeler"
  | "auto_cng"
  | "metro"
  | "bus_cng"
  | "walk_cycle";

export interface HouseholdPayload {
  region_code: string;
  lat: number;
  lng: number;
  home_type: string;
  has_children: boolean;
  parental_consent_granted: boolean;
  has_elderly: boolean;
  opt_in_health_flags: Record<string, boolean>;
  has_purifier: boolean;
  cooking_fuel: string;
  commute_mode: CommuteMode;
  commute_km_roundtrip: number;
  alert_aqi_threshold: number;
  quiet_hours_start: number;
  quiet_hours_end: number;
  consent_accepted: boolean;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (err) {
    throw new Error(`Request to ${url} failed: ${String(err)}`);
  }

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status} from ${url}: ${text.slice(0, 180)}`);
  }

  return (await res.json()) as T;
}

export async function updateHousehold(
  payload: HouseholdPayload
): Promise<Record<string, unknown>> {
  return requestJson(`${API_BASE}/v1/household`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function exportHouseholdData(): Promise<Record<string, unknown>> {
  return requestJson(`${API_BASE}/v1/household/export`, {
    method: "GET",
  });
}

export async function deleteHouseholdData(): Promise<Record<string, unknown>> {
  return requestJson(`${API_BASE}/v1/household`, {
    method: "DELETE",
  });
}
export async function savePushToken(
  expoPushToken: string
): Promise<{ status: string; household_id: string }> {
  return requestJson(`${API_BASE}/v1/household/push-token`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expo_push_token: expoPushToken }),
  });
}