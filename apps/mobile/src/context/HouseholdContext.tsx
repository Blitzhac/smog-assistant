import AsyncStorage from "@react-native-async-storage/async-storage";
import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { CommuteMode } from "../api/household";
import { PlanRequest } from "../api/plan";

const STORAGE_KEY = "vayu:household_profile:v1";

export interface CityOption {
  label: string;
  region_code: string;
  lat: number;
  lng: number;
}

export const CITIES: CityOption[] = [
  { label: "Delhi", region_code: "delhi_ncr", lat: 28.6315, lng: 77.2167 },
  { label: "Gurugram", region_code: "delhi_ncr", lat: 28.4595, lng: 77.0266 },
  { label: "Noida", region_code: "delhi_ncr", lat: 28.5355, lng: 77.391 },
  { label: "Mumbai", region_code: "mumbai", lat: 19.076, lng: 72.8777 },
  { label: "Bengaluru", region_code: "bengaluru", lat: 12.9716, lng: 77.5946 },
  { label: "Kolkata", region_code: "kolkata", lat: 22.5726, lng: 88.3639 },
  { label: "Chennai", region_code: "chennai", lat: 13.0827, lng: 80.2707 },
  { label: "Kochi", region_code: "kochi", lat: 9.9312, lng: 76.2673 },
];

export interface SharedHouseholdState {
  city: CityOption;
  commute_mode: CommuteMode;
  commute_km_roundtrip: number;
  alert_aqi_threshold: number;
  has_purifier: boolean;
  has_children: boolean;
  parental_consent_granted: boolean;
  has_elderly: boolean;
  has_respiratory_condition: boolean;
}

export const DEFAULT_HOUSEHOLD: SharedHouseholdState = {
  city: CITIES[0],
  commute_mode: "car_petrol",
  commute_km_roundtrip: 16,
  alert_aqi_threshold: 250,
  has_purifier: false,
  has_children: false,
  parental_consent_granted: false,
  has_elderly: false,
  has_respiratory_condition: false,
};

interface HouseholdContextValue {
  household: SharedHouseholdState;
  setHousehold: (next: SharedHouseholdState) => void;
  resetHousehold: () => void;
  toPlanRequest: (overrideCommuteMode?: CommuteMode) => PlanRequest;
}

const HouseholdContext = createContext<HouseholdContextValue | null>(null);

export function HouseholdProvider({ children }: { children: React.ReactNode }) {
  const [household, setHouseholdState] =
    useState<SharedHouseholdState>(DEFAULT_HOUSEHOLD);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const raw = await AsyncStorage.getItem(STORAGE_KEY);
        if (raw && active) {
          const parsed = JSON.parse(raw) as Partial<SharedHouseholdState>;
          const matchedCity =
            CITIES.find((c) => c.label === parsed.city?.label) ??
            DEFAULT_HOUSEHOLD.city;

          setHouseholdState({
            ...DEFAULT_HOUSEHOLD,
            ...parsed,
            city: matchedCity,
          });
        }
      } catch (err) {
        console.warn("Failed to load saved household profile:", err);
      } finally {
        if (active) setHydrated(true);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const setHousehold = useCallback((next: SharedHouseholdState) => {
    setHouseholdState(next);
    void AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next)).catch((err) =>
      console.warn("Failed to persist household profile:", err)
    );
  }, []);

  const resetHousehold = useCallback(() => {
    setHouseholdState(DEFAULT_HOUSEHOLD);
    void AsyncStorage.removeItem(STORAGE_KEY).catch((err) =>
      console.warn("Failed to clear saved household profile:", err)
    );
  }, []);

  const value = useMemo<HouseholdContextValue>(
    () => ({
      household,
      setHousehold,
      resetHousehold,
      toPlanRequest: (overrideCommuteMode?: CommuteMode): PlanRequest => ({
        lat: household.city.lat,
        lng: household.city.lng,
        profile: {
          region_code: household.city.region_code,
          has_children: household.has_children,
          has_elderly: household.has_elderly,
          has_respiratory_condition: household.has_respiratory_condition,
          has_purifier: household.has_purifier,
          commute_mode: overrideCommuteMode ?? household.commute_mode,
          commute_km_roundtrip: household.commute_km_roundtrip,
        },
      }),
    }),
    [household, setHousehold, resetHousehold]
  );

  if (!hydrated) {
    return null;
  }

  return (
    <HouseholdContext.Provider value={value}>
      {children}
    </HouseholdContext.Provider>
  );
}

export function useHousehold(): HouseholdContextValue {
  const ctx = useContext(HouseholdContext);
  if (!ctx) {
    throw new Error("useHousehold must be used inside HouseholdProvider");
  }
  return ctx;
}