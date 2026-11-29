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
import {
  DailyPlanPayload,
  fetchImpactPlan,
  PlanActionItem,
} from "../api/plan";
import { CitySearchPicker } from "../components/CitySearchPicker";
import { useHousehold } from "../context/HouseholdContext";

function aqiBadgeColor(aqi: number): string {
  if (aqi <= 50) return "#15803d";
  if (aqi <= 100) return "#65a30d";
  if (aqi <= 200) return "#ca8a04";
  if (aqi <= 300) return "#ea580c";
  if (aqi <= 400) return "#dc2626";
  return "#7f1d1d";
}

function ActionCard({ item }: { item: PlanActionItem }) {
  const band = item.exposure_reduction_pct;
  return (
    <View style={styles.actionCard}>
      <View style={styles.actionHeader}>
        <Text style={styles.actionTitle}>{item.title}</Text>
        {band && (
          <View style={styles.reductionPill}>
            <Text style={styles.reductionText}>
              -{band.low.toFixed(0)}–{band.high.toFixed(0)}%
            </Text>
          </View>
        )}
      </View>
      <Text style={styles.actionDetail}>{item.detail}</Text>
      {item.citation && (
        <Text style={styles.actionCitation}>Source: {item.citation}</Text>
      )}
    </View>
  );
}

export default function TodayPlanScreen() {
  const { household, setHousehold, toPlanRequest } = useHousehold();
  const [plan, setPlan] = useState<DailyPlanPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPlan = useCallback(
    async (isRefresh = false) => {
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      try {
        const envelope = await fetchImpactPlan(toPlanRequest());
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
    loadPlan();
  }, [loadPlan]);

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={() => loadPlan(true)}
        />
      }
    >
      <Text style={styles.heading}>Today's Plan • {household.city.label}</Text>

      <View style={styles.searchSection}>
        <CitySearchPicker
          selectedCity={household.city}
          onSelectCity={(city) => setHousehold({ ...household, city })}
          placeholder="Switch city (e.g. Kochi, Mumbai, Chennai)..."
        />
      </View>

      {loading && !plan && (
        <View style={styles.centerBox}>
          <ActivityIndicator size="large" color="#0f766e" />
          <Text style={styles.mutedText}>Loading local AQI & guidance...</Text>
        </View>
      )}

      {error && (
        <View style={styles.errorCard}>
          <Text style={styles.errorTitle}>Could not load Today's Plan</Text>
          <Text style={styles.errorBody}>{error}</Text>
          <Pressable style={styles.retryBtn} onPress={() => loadPlan()}>
            <Text style={styles.retryBtnText}>Retry</Text>
          </Pressable>
        </View>
      )}

      {plan && (
        <>
          {/* HERO AQI CARD */}
          <View style={styles.heroCard}>
            <View style={styles.heroTop}>
              <View>
                <Text style={styles.heroLabel}>INDIAN AQI</Text>
                <Text style={styles.heroAqi}>{plan.aqi}</Text>
              </View>
              <View
                style={[
                  styles.categoryBadge,
                  { backgroundColor: aqiBadgeColor(plan.aqi) },
                ]}
              >
                <Text style={styles.categoryText}>{plan.category}</Text>
              </View>
            </View>

            <Text style={styles.heroMeta}>
              Dominant: {plan.dominant_pollutant} • {plan.who_pm25_ratio}× WHO
              PM2.5 limit
            </Text>
            <Text style={styles.heroSource}>
              Source: {plan.source} • Updated {plan.age_minutes}m ago
              {plan.is_stale ? " (stale)" : ""}
            </Text>

            {plan.grap_stage && (
              <View style={styles.grapPill}>
                <Text style={styles.grapText}>{plan.grap_stage}</Text>
              </View>
            )}
          </View>

          {/* KEY GUIDANCE */}
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Key Guidance</Text>

            {plan.best_outdoor_window && (
              <View style={styles.infoRow}>
                <Text style={styles.infoLabel}>Best Outdoor Window</Text>
                <Text style={styles.infoValue}>{plan.best_outdoor_window}</Text>
              </View>
            )}

            {plan.mask_advice && (
              <View style={styles.infoRow}>
                <Text style={styles.infoLabel}>Mask Advice</Text>
                <Text style={styles.infoValue}>{plan.mask_advice}</Text>
              </View>
            )}

            {plan.school_and_outdoor_guidance && (
              <View style={styles.infoRow}>
                <Text style={styles.infoLabel}>Outdoor & School Activity</Text>
                <Text style={styles.infoValue}>
                  {plan.school_and_outdoor_guidance}
                </Text>
              </View>
            )}
          </View>

          {/* GRAP NOTES */}
          {plan.grap_notes && plan.grap_notes.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.sectionTitle}>Regional & GRAP Notes</Text>
              {plan.grap_notes.map((note, idx) => (
                <Text key={idx} style={styles.bulletLine}>
                  • {note}
                </Text>
              ))}
            </View>
          )}

          {/* INDOOR ACTIONS */}
          {plan.indoor_actions && plan.indoor_actions.length > 0 && (
            <View style={styles.sectionBlock}>
              <Text style={styles.sectionHeading}>Indoor Actions</Text>
              {plan.indoor_actions.map((item) => (
                <ActionCard key={item.id} item={item} />
              ))}
            </View>
          )}

          {/* COMMUTE OPTIONS */}
          {plan.commute_options && plan.commute_options.length > 0 && (
            <View style={styles.sectionBlock}>
              <Text style={styles.sectionHeading}>Commute Options</Text>
              {plan.commute_options.map((item) => (
                <ActionCard key={item.id} item={item} />
              ))}
            </View>
          )}

          {/* DISCLAIMERS */}
          {plan.disclaimers && plan.disclaimers.length > 0 && (
            <View style={styles.disclaimerBox}>
              {plan.disclaimers.map((d, idx) => (
                <Text key={idx} style={styles.disclaimerText}>
                  {d}
                </Text>
              ))}
            </View>
          )}
        </>
      )}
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
    marginBottom: 10,
  },
  searchSection: {
    marginBottom: 12,
  },
  centerBox: { alignItems: "center", paddingVertical: 28, gap: 8 },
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
  heroCard: {
    backgroundColor: "#0f172a",
    borderRadius: 16,
    padding: 18,
    marginBottom: 16,
  },
  heroTop: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  heroLabel: {
    fontSize: 11,
    fontWeight: "700",
    color: "#94a3b8",
    letterSpacing: 0.8,
  },
  heroAqi: { fontSize: 42, fontWeight: "800", color: "#ffffff", marginTop: 2 },
  categoryBadge: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 999,
  },
  categoryText: { color: "#ffffff", fontSize: 13, fontWeight: "700" },
  heroMeta: { color: "#e2e8f0", fontSize: 13, marginTop: 8, fontWeight: "500" },
  heroSource: { color: "#94a3b8", fontSize: 12, marginTop: 4 },
  grapPill: {
    alignSelf: "flex-start",
    marginTop: 10,
    backgroundColor: "#1e293b",
    borderWidth: 1,
    borderColor: "#334155",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
  },
  grapText: { color: "#fcd34d", fontSize: 12, fontWeight: "700" },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: 14,
    padding: 16,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 10,
  },
  infoRow: { marginBottom: 10 },
  infoLabel: {
    fontSize: 12,
    fontWeight: "700",
    color: "#0f766e",
    marginBottom: 2,
  },
  infoValue: { fontSize: 14, color: "#1e293b", lineHeight: 20 },
  bulletLine: {
    fontSize: 13,
    color: "#334155",
    lineHeight: 19,
    marginBottom: 6,
  },
  sectionBlock: { marginBottom: 16 },
  sectionHeading: {
    fontSize: 17,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 10,
  },
  actionCard: {
    backgroundColor: "#ffffff",
    borderRadius: 12,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  actionHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 8,
    marginBottom: 6,
  },
  actionTitle: {
    flex: 1,
    fontSize: 14,
    fontWeight: "700",
    color: "#0f172a",
    lineHeight: 20,
  },
  reductionPill: {
    backgroundColor: "#ccfbf1",
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
  },
  reductionText: { fontSize: 11, fontWeight: "700", color: "#115e59" },
  actionDetail: { fontSize: 13, color: "#475569", lineHeight: 18 },
  actionCitation: {
    fontSize: 11,
    color: "#64748b",
    marginTop: 6,
    fontStyle: "italic",
  },
  disclaimerBox: {
    padding: 12,
    borderRadius: 10,
    backgroundColor: "#f1f5f9",
    gap: 4,
  },
  disclaimerText: { fontSize: 11, color: "#64748b", lineHeight: 16 },
});