import React, { useCallback, useEffect, useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { CommuteMode } from "../../src/api/household";
import {
  DailyPlanPayload,
  fetchImpactPlan,
  RangeBand,
} from "../../src/api/plan";
import { useHousehold } from "../../src/context/HouseholdContext";

const CURRENT_MODES: { value: CommuteMode; label: string }[] = [
  { value: "car_petrol", label: "Petrol Car" },
  { value: "car_diesel", label: "Diesel Car" },
  { value: "two_wheeler", label: "2-Wheeler" },
  { value: "auto_cng", label: "Auto (CNG)" },
  { value: "bus_cng", label: "Bus (CNG)" },
];

const MODE_LABELS: Record<string, string> = {
  car_petrol: "Petrol Car",
  car_diesel: "Diesel Car",
  two_wheeler: "2-Wheeler",
  auto_cng: "Auto (CNG)",
  metro: "Metro",
  bus_cng: "Bus (CNG)",
  walk_cycle: "Walk / Cycle",
};

function formatRange(band?: RangeBand, unit = "", decimals = 1): string {
  if (!band) return "—";
  return `${band.low.toFixed(decimals)} – ${band.high.toFixed(decimals)} ${unit}`.trim();
}

export default function ImpactScreen() {
  const { household, toPlanRequest } = useHousehold();
  const [currentMode, setCurrentMode] = useState<CommuteMode>(
    household.commute_mode
  );
  const [plan, setPlan] = useState<DailyPlanPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showExposureFormula, setShowExposureFormula] = useState(false);
  const [showEmissionsFormula, setShowEmissionsFormula] = useState(false);

  useEffect(() => {
    setCurrentMode(household.commute_mode);
  }, [household.commute_mode]);

  const loadPlan = useCallback(
    async (mode: CommuteMode, isRefresh = false) => {
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      try {
        const envelope = await fetchImpactPlan(toPlanRequest(mode));
        setPlan(envelope.plan);
      } catch (err) {
        setError(String(err));
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [toPlanRequest]
  );

  useEffect(() => {
    loadPlan(currentMode);
  }, [loadPlan, currentMode]);

  const baselineDose = plan?.baseline_exposure?.inhaled_pm25_ug;
  const improvedDose = plan?.improved_exposure?.inhaled_pm25_ug;
  const reductionPct = plan?.exposure_reduction_pct;
  const emissions = plan?.commute_emissions;

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={() => loadPlan(currentMode, true)}
        />
      }
    >
      <Text style={styles.heading}>Your Air Impact</Text>
      <Text style={styles.subtext}>
        Personal health dose and collective emissions are tracked separately
        using low–mid–high uncertainty ranges.
      </Text>

      {plan && (
        <View style={styles.metaPill}>
          <Text style={styles.metaText}>
            {household.city.label} • AQI {plan.aqi} ({plan.category}) •{" "}
            {plan.source} • {plan.age_minutes}m ago
          </Text>
        </View>
      )}

      {loading && !plan && (
        <View style={styles.centerBox}>
          <ActivityIndicator size="large" color="#0f766e" />
          <Text style={styles.mutedText}>Calculating ranges...</Text>
        </View>
      )}

      {error && (
        <View style={styles.errorCard}>
          <Text style={styles.errorTitle}>Could not load /v1/plan</Text>
          <Text style={styles.errorBody}>{error}</Text>
          <Pressable
            style={styles.retryBtn}
            onPress={() => loadPlan(currentMode)}
          >
            <Text style={styles.retryBtnText}>Retry</Text>
          </Pressable>
        </View>
      )}

      {/* CARD 1: PERSONAL EXPOSURE REDUCTION */}
      <View style={styles.card}>
        <View style={styles.badgePersonal}>
          <Text style={styles.badgePersonalText}>
            PERSONAL HEALTH DOSE (YOU)
          </Text>
        </View>
        <Text style={styles.cardTitle}>Inhaled PM2.5 Reduction</Text>
        <Text style={styles.cardDesc}>
          Estimated daily exposure drop from sealing windows during peaks,
          {household.has_purifier ? " running your HEPA purifier," : ""} and
          wearing a snug N95 outdoors. Protects your lungs; does not alter
          outdoor AQI.
        </Text>

        <View style={styles.metricRow}>
          <View style={styles.metricBox}>
            <Text style={styles.metricLabel}>Exposure Drop</Text>
            <Text style={styles.metricValue}>
              {formatRange(reductionPct, "%", 0)}
            </Text>
            {reductionPct && (
              <Text style={styles.metricMid}>
                Mid: {reductionPct.mid.toFixed(1)}%
              </Text>
            )}
          </View>

          <View style={styles.metricBox}>
            <Text style={styles.metricLabel}>Post-Action Dose</Text>
            <Text style={styles.metricValue}>
              {formatRange(improvedDose, "µg", 0)}
            </Text>
            {baselineDose && (
              <Text style={styles.metricMid}>
                Baseline mid: {baselineDose.mid.toFixed(0)} µg/day
              </Text>
            )}
          </View>
        </View>

        <Pressable
          style={styles.accordionBtn}
          onPress={() => setShowExposureFormula((v) => !v)}
        >
          <Text style={styles.accordionText}>
            {showExposureFormula
              ? "Hide formula & assumptions ▲"
              : "How this is calculated ▼"}
          </Text>
        </Pressable>

        {showExposureFormula && plan?.improved_exposure && (
          <View style={styles.formulaBox}>
            <Text style={styles.formulaTitle}>
              {plan.improved_exposure.formula}
            </Text>
            {plan.improved_exposure.assumptions.map((note, idx) => (
              <Text key={idx} style={styles.formulaLine}>
                • {note}
              </Text>
            ))}
          </View>
        )}
      </View>

      {/* CARD 2: COLLECTIVE AVOIDED EMISSIONS */}
      <View style={styles.card}>
        <View style={styles.badgeCollective}>
          <Text style={styles.badgeCollectiveText}>
            COLLECTIVE EMISSIONS (SHARED AIR)
          </Text>
        </View>
        <Text style={styles.cardTitle}>Commute Switch Savings</Text>
        <Text style={styles.cardDesc}>
          {emissions
            ? `Switching from ${MODE_LABELS[emissions.from_mode] ?? emissions.from_mode} to ${MODE_LABELS[emissions.to_mode] ?? emissions.to_mode} (${household.commute_km_roundtrip} km/day × 5 days).`
            : "You are already on a low-emission commute mode. Select a vehicle mode below to compare switch-to-Metro savings."}
        </Text>

        <Text style={styles.chipLabel}>Compare current commute:</Text>
        <View style={styles.chipRow}>
          {CURRENT_MODES.map((m) => {
            const active = currentMode === m.value;
            return (
              <Pressable
                key={m.value}
                onPress={() => setCurrentMode(m.value)}
                style={[styles.chip, active && styles.chipActive]}
              >
                <Text
                  style={[styles.chipText, active && styles.chipTextActive]}
                >
                  {m.label}
                </Text>
              </Pressable>
            );
          })}
        </View>

        <View style={styles.metricRow}>
          <View style={styles.metricBox}>
            <Text style={styles.metricLabel}>Weekly CO₂e Avoided</Text>
            <Text style={styles.metricValue}>
              {formatRange(emissions?.weekly_co2e_saved_kg, "kg", 1)}
            </Text>
            {emissions?.weekly_co2e_saved_kg && (
              <Text style={styles.metricMid}>
                Mid: {emissions.weekly_co2e_saved_kg.mid.toFixed(1)} kg/wk
              </Text>
            )}
          </View>

          <View style={styles.metricBox}>
            <Text style={styles.metricLabel}>Weekly PM2.5 Avoided</Text>
            <Text style={styles.metricValue}>
              {formatRange(emissions?.weekly_pm25_avoided_g, "g", 2)}
            </Text>
            {emissions?.weekly_pm25_avoided_g && (
              <Text style={styles.metricMid}>
                Mid: {emissions.weekly_pm25_avoided_g.mid.toFixed(2)} g/wk
              </Text>
            )}
          </View>
        </View>

        {emissions?.framing_note && (
          <Text style={styles.framingNote}>{emissions.framing_note}</Text>
        )}

        <Pressable
          style={styles.accordionBtn}
          onPress={() => setShowEmissionsFormula((v) => !v)}
        >
          <Text style={styles.accordionText}>
            {showEmissionsFormula
              ? "Hide formula & assumptions ▲"
              : "How this is calculated ▼"}
          </Text>
        </Pressable>

        {showEmissionsFormula && emissions && (
          <View style={styles.formulaBox}>
            <Text style={styles.formulaTitle}>{emissions.formula}</Text>
            {emissions.assumptions.map((note, idx) => (
              <Text key={idx} style={styles.formulaLine}>
                • {note}
              </Text>
            ))}
          </View>
        )}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#f8fafc" },
  content: { padding: 20, paddingBottom: 48 },
  heading: {
    fontSize: 22,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 4,
  },
  subtext: { fontSize: 13, color: "#475569", marginBottom: 12 },
  metaPill: {
    alignSelf: "flex-start",
    backgroundColor: "#e2e8f0",
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 8,
    marginBottom: 14,
  },
  metaText: { fontSize: 12, color: "#334155", fontWeight: "600" },
  centerBox: { alignItems: "center", paddingVertical: 24, gap: 8 },
  mutedText: { fontSize: 13, color: "#64748b" },
  errorCard: {
    backgroundColor: "#fef2f2",
    borderWidth: 1,
    borderColor: "#fecaca",
    borderRadius: 12,
    padding: 14,
    marginBottom: 16,
  },
  errorTitle: { fontSize: 14, fontWeight: "700", color: "#991b1b" },
  errorBody: { fontSize: 12, color: "#7f1d1d", marginTop: 4 },
  retryBtn: {
    marginTop: 10,
    alignSelf: "flex-start",
    backgroundColor: "#dc2626",
    paddingHorizontal: 14,
    paddingVertical: 6,
    borderRadius: 8,
  },
  retryBtnText: { color: "#ffffff", fontSize: 13, fontWeight: "600" },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: 14,
    padding: 16,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  badgePersonal: {
    alignSelf: "flex-start",
    backgroundColor: "#ccfbf1",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
    marginBottom: 8,
  },
  badgePersonalText: { fontSize: 11, fontWeight: "700", color: "#115e59" },
  badgeCollective: {
    alignSelf: "flex-start",
    backgroundColor: "#e0e7ff",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
    marginBottom: 8,
  },
  badgeCollectiveText: { fontSize: 11, fontWeight: "700", color: "#3730a3" },
  cardTitle: { fontSize: 18, fontWeight: "700", color: "#0f172a" },
  cardDesc: { fontSize: 13, color: "#475569", marginTop: 4, marginBottom: 14 },
  chipLabel: {
    fontSize: 12,
    fontWeight: "600",
    color: "#334155",
    marginBottom: 8,
  },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 18,
    backgroundColor: "#e2e8f0",
  },
  chipActive: { backgroundColor: "#0f766e" },
  chipText: { fontSize: 13, color: "#1e293b", fontWeight: "500" },
  chipTextActive: { color: "#ffffff" },
  metricRow: { flexDirection: "row", gap: 10 },
  metricBox: {
    flex: 1,
    backgroundColor: "#f8fafc",
    borderRadius: 10,
    padding: 12,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  metricLabel: { fontSize: 12, color: "#475569", fontWeight: "600" },
  metricValue: {
    fontSize: 16,
    fontWeight: "700",
    color: "#0f172a",
    marginTop: 4,
  },
  metricMid: { fontSize: 11, color: "#0f766e", marginTop: 4, fontWeight: "500" },
  framingNote: {
    marginTop: 12,
    fontSize: 12,
    color: "#475569",
    fontStyle: "italic",
    lineHeight: 17,
  },
  accordionBtn: { marginTop: 14, paddingVertical: 6 },
  accordionText: { fontSize: 13, fontWeight: "600", color: "#0f766e" },
  formulaBox: {
    marginTop: 6,
    backgroundColor: "#f1f5f9",
    borderRadius: 10,
    padding: 12,
    gap: 6,
  },
  formulaTitle: {
    fontSize: 12,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 2,
  },
  formulaLine: { fontSize: 12, color: "#334155", lineHeight: 18 },
});