import Constants from "expo-constants";
import { CommuteMode } from "./household";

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

export interface RangeBand {
  low: number;
  mid: number;
  high: number;
  unit?: string;
}

export interface PlanActionItem {
  id: string;
  category: string;
  title: string;
  detail: string;
  cost_tier?: string;
  effort?: string;
  exposure_reduction_pct?: RangeBand | null;
  citation?: string;
}

export interface ExposureBlock {
  inhaled_pm25_ug: RangeBand;
  indoor_pm25_ug_m3: RangeBand;
  formula: string;
  assumptions: string[];
}

export interface CommuteEmissionsBlock {
  weekly_co2e_saved_kg: RangeBand;
  weekly_pm25_avoided_g: RangeBand;
  from_mode: string;
  to_mode: string;
  formula: string;
  assumptions: string[];
  framing_note?: string;
}

export interface DailyPlanPayload {
  aqi: number;
  category: string;
  dominant_pollutant: string;
  who_pm25_ratio: number;
  source: string;
  age_minutes: number;
  is_stale: boolean;
  grap_stage?: string;
  grap_notes?: string[];
  best_outdoor_window?: string;
  mask_advice?: string;
  school_and_outdoor_guidance?: string;
  indoor_actions?: PlanActionItem[];
  commute_options?: PlanActionItem[];
  baseline_exposure: ExposureBlock;
  improved_exposure: ExposureBlock;
  exposure_reduction_pct: RangeBand;
  commute_emissions?: CommuteEmissionsBlock | null;
  disclaimers?: string[];
}

export interface PlanEnvelope {
  h3_cell: string;
  cached: boolean;
  plan: DailyPlanPayload;
}

export interface PlanRequest {
  lat?: number;
  lng?: number;
  profile?: {
    region_code?: string;
    has_children?: boolean;
    has_elderly?: boolean;
    has_respiratory_condition?: boolean;
    has_purifier?: boolean;
    commute_mode?: CommuteMode;
    commute_km_roundtrip?: number;
    hours_outdoors?: number;
  };
}

export async function fetchImpactPlan(
  payload: PlanRequest = {}
): Promise<PlanEnvelope> {
  const url = `${API_BASE}/v1/plan`;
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

  return (await res.json()) as PlanEnvelope;
}