import { useRef } from "react";
import {
  isWithinQuietHours,
  sendLocalSmogAlert,
} from "../../src/utils/notifications";

import React, { useCallback, useEffect, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { updateHousehold } from "../../src/api/household";
import { DailyPlanPayload, fetchImpactPlan } from "../../src/api/plan";
import { useHousehold } from "../../src/context/HouseholdContext";

const THRESHOLD_PRESETS = [150, 200, 250, 300, 400];

function formatHour(hour: number): string {
  const h = ((hour % 24) + 24) % 24;
  const suffix = h >= 12 ? "PM" : "AM";
  const twelve = h % 12 === 0 ? 12 : h % 12;
  return `${twelve}:00 ${suffix}`;
}

export default function AlertsScreen() {
  const { household, setHousehold, toPlanRequest } = useHousehold();

  const [plan, setPlan] = useState<DailyPlanPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [thresholdInput, setThresholdInput] = useState(
    String(household.alert_aqi_threshold)
  );
  const [quietStart, setQuietStart] = useState("22");
  const [quietEnd, setQuietEnd] = useState("7");

  const lastNotifiedAqiRef = useRef<number | null>(null);

useEffect(() => {
  if (!plan) return;
  const crossed = plan.aqi >= household.alert_aqi_threshold;
  const qStart = Number(quietStart) || 22;
  const qEnd = Number(quietEnd) || 7;

  if (
    crossed &&
    !isWithinQuietHours(qStart, qEnd) &&
    lastNotifiedAqiRef.current !== plan.aqi
  ) {
    lastNotifiedAqiRef.current = plan.aqi;
    void sendLocalSmogAlert({
      city: household.city.label,
      aqi: plan.aqi,
      threshold: household.alert_aqi_threshold,
      maskAdvice: plan.mask_advice,
    });
  }
}, [plan, household.alert_aqi_threshold, household.city.label, quietStart, quietEnd]);


  useEffect(() => {
    setThresholdInput(String(household.alert_aqi_threshold));
  }, [household.alert_aqi_threshold]);

  const loadAlertStatus = useCallback(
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
    loadAlertStatus();
  }, [loadAlertStatus]);

  async function onSaveAlertPrefs() {
    setSaving(true);
    setStatusMessage(null);
    try {
      const clampedThreshold = Math.min(
        500,
        Math.max(50, Math.round(Number(thresholdInput) || 250))
      );
      const clampedStart = Math.min(
        23,
        Math.max(0, Math.round(Number(quietStart) || 22))
      );
      const clampedEnd = Math.min(
        23,
        Math.max(0, Math.round(Number(quietEnd) || 7))
      );

      await updateHousehold({
        region_code: household.city.region_code,
        lat: household.city.lat,
        lng: household.city.lng,
        home_type: "apartment",
        has_children: household.has_children,
        parental_consent_granted: household.has_children
          ? household.parental_consent_granted
          : false,
        has_elderly: household.has_elderly,
        opt_in_health_flags: {
          respiratory_sensitivity: household.has_respiratory_condition,
        },
        has_purifier: household.has_purifier,
        cooking_fuel: "lpg",
        commute_mode: household.commute_mode,
        commute_km_roundtrip: household.commute_km_roundtrip,
        alert_aqi_threshold: clampedThreshold,
        quiet_hours_start: clampedStart,
        quiet_hours_end: clampedEnd,
        consent_accepted: true,
      });

      setHousehold({
        ...household,
        alert_aqi_threshold: clampedThreshold,
      });
      setThresholdInput(String(clampedThreshold));
      setQuietStart(String(clampedStart));
      setQuietEnd(String(clampedEnd));
      setStatusMessage("Alert preferences saved and synced.");
    } catch (err) {
      Alert.alert("Save Failed", String(err));
    } finally {
      setSaving(false);
    }
  }

  async function onTestAlert() {
  const sent = await sendLocalSmogAlert({
    city: household.city.label,
    aqi: plan?.aqi ?? 0,
    threshold: household.alert_aqi_threshold,
    maskAdvice: plan?.mask_advice,
  });

  if (!sent) {
    Alert.alert(
      "Notifications Disabled",
      "Please allow notifications for Expo Go in your phone settings to receive smog alerts."
    );
  }
}

  const isTriggered =
    plan !== null && plan.aqi >= household.alert_aqi_threshold;

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={() => loadAlertStatus(true)}
        />
      }
    >
      <Text style={styles.heading}>Smog Alerts • {household.city.label}</Text>
      <Text style={styles.subtext}>
        Threshold monitoring and regional GRAP advisories for your saved
        household.
      </Text>

      {loading && !plan && (
        <View style={styles.centerBox}>
          <ActivityIndicator size="large" color="#0f766e" />
          <Text style={styles.mutedText}>Checking live AQI status...</Text>
        </View>
      )}

      {error && (
        <View style={styles.errorCard}>
          <Text style={styles.errorTitle}>Could not check alert status</Text>
          <Text style={styles.errorBody}>{error}</Text>
          <Pressable
            style={styles.retryBtn}
            onPress={() => loadAlertStatus()}
          >
            <Text style={styles.retryBtnText}>Retry</Text>
          </Pressable>
        </View>
      )}

      {/* LIVE THRESHOLD STATUS CARD */}
      {plan && (
        <View
          style={[
            styles.statusCard,
            isTriggered ? styles.statusCardDanger : styles.statusCardOk,
          ]}
        >
          <View style={styles.statusHeader}>
            <Text
              style={[
                styles.statusBadge,
                isTriggered ? styles.statusBadgeDanger : styles.statusBadgeOk,
              ]}
            >
              {isTriggered ? "THRESHOLD EXCEEDED" : "BELOW THRESHOLD"}
            </Text>
            <Text style={styles.statusMeta}>
              Updated {plan.age_minutes}m ago
            </Text>
          </View>

          <Text style={styles.statusTitle}>
            Current AQI: {plan.aqi} ({plan.category})
          </Text>
          <Text style={styles.statusBody}>
            {isTriggered
              ? `Above your alert limit of ${household.alert_aqi_threshold}. ${plan.mask_advice ?? "Limit outdoor exposure and keep windows sealed."}`
              : `Below your alert limit of ${household.alert_aqi_threshold}. Best outdoor window: ${plan.best_outdoor_window ?? "Check Today's Plan"}.`}
          </Text>
        </View>
      )}

      {/* REGIONAL & GRAP ADVISORIES */}
      {plan && (plan.grap_stage || (plan.grap_notes && plan.grap_notes.length > 0)) && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>
            Active Advisories{plan.grap_stage ? ` • ${plan.grap_stage}` : ""}
          </Text>
          {plan.grap_notes?.map((note, idx) => (
            <Text key={idx} style={styles.advisoryLine}>
              • {note}
            </Text>
          ))}
        </View>
      )}

      {/* ALERT SETTINGS */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Alert Rules & Quiet Hours</Text>
        <Text style={styles.cardDesc}>
          Choose the AQI level that triggers an alert and set overnight quiet
          hours (24-hour clock).
        </Text>

        <Text style={styles.label}>Quick AQI Threshold Presets</Text>
        <View style={styles.chipRow}>
          {THRESHOLD_PRESETS.map((val) => {
            const active = Number(thresholdInput) === val;
            return (
              <Pressable
                key={val}
                onPress={() => setThresholdInput(String(val))}
                style={[styles.chip, active && styles.chipActive]}
              >
                <Text
                  style={[styles.chipText, active && styles.chipTextActive]}
                >
                  AQI {val}
                </Text>
              </Pressable>
            );
          })}
        </View>

        <Text style={styles.label}>Custom Alert Threshold (50–500)</Text>
        <TextInput
          style={styles.input}
          keyboardType="numeric"
          value={thresholdInput}
          onChangeText={setThresholdInput}
        />

        <View style={styles.inputRow}>
          <View style={styles.inputGroup}>
            <Text style={styles.label}>Quiet Start (0–23)</Text>
            <TextInput
              style={styles.input}
              keyboardType="numeric"
              value={quietStart}
              onChangeText={setQuietStart}
            />
            <Text style={styles.helperText}>
              {formatHour(Number(quietStart) || 22)}
            </Text>
          </View>

          <View style={styles.inputGroup}>
            <Text style={styles.label}>Quiet End (0–23)</Text>
            <TextInput
              style={styles.input}
              keyboardType="numeric"
              value={quietEnd}
              onChangeText={setQuietEnd}
            />
            <Text style={styles.helperText}>
              {formatHour(Number(quietEnd) || 7)}
            </Text>
          </View>
        </View>

        <Pressable
          style={styles.primaryBtn}
          onPress={onSaveAlertPrefs}
          disabled={saving}
        >
          {saving ? (
            <ActivityIndicator color="#ffffff" />
          ) : (
            <Text style={styles.primaryBtnText}>Save Alert Preferences</Text>
          )}
        </Pressable>

        {statusMessage && <Text style={styles.savedText}>{statusMessage}</Text>}

        <Pressable style={styles.secondaryBtn} onPress={onTestAlert}>
          <Text style={styles.secondaryBtnText}>Preview Alert Banner</Text>
        </Pressable>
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
  subtext: { fontSize: 13, color: "#475569", marginBottom: 16 },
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
  statusCard: {
    borderRadius: 14,
    padding: 16,
    marginBottom: 16,
    borderWidth: 1,
  },
  statusCardDanger: {
    backgroundColor: "#fef2f2",
    borderColor: "#fca5a5",
  },
  statusCardOk: {
    backgroundColor: "#f0fdfa",
    borderColor: "#99f6e4",
  },
  statusHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 8,
  },
  statusBadge: {
    fontSize: 11,
    fontWeight: "800",
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
    overflow: "hidden",
  },
  statusBadgeDanger: { backgroundColor: "#dc2626", color: "#ffffff" },
  statusBadgeOk: { backgroundColor: "#0f766e", color: "#ffffff" },
  statusMeta: { fontSize: 11, color: "#64748b", fontWeight: "500" },
  statusTitle: {
    fontSize: 18,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 4,
  },
  statusBody: { fontSize: 13, color: "#334155", lineHeight: 19 },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: 14,
    padding: 16,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  cardTitle: {
    fontSize: 16,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 6,
  },
  cardDesc: { fontSize: 13, color: "#475569", marginBottom: 12, lineHeight: 18 },
  advisoryLine: {
    fontSize: 13,
    color: "#334155",
    lineHeight: 19,
    marginBottom: 6,
  },
  label: {
    fontSize: 12,
    fontWeight: "600",
    color: "#334155",
    marginTop: 10,
    marginBottom: 6,
  },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 6 },
  chip: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 18,
    backgroundColor: "#e2e8f0",
  },
  chipActive: { backgroundColor: "#0f766e" },
  chipText: { fontSize: 13, color: "#1e293b", fontWeight: "500" },
  chipTextActive: { color: "#ffffff" },
  inputRow: { flexDirection: "row", gap: 12, marginTop: 4 },
  inputGroup: { flex: 1 },
  input: {
    backgroundColor: "#f8fafc",
    borderWidth: 1,
    borderColor: "#cbd5e1",
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 15,
    color: "#0f172a",
  },
  helperText: { fontSize: 11, color: "#64748b", marginTop: 4 },
  primaryBtn: {
    marginTop: 18,
    backgroundColor: "#0f766e",
    paddingVertical: 13,
    borderRadius: 12,
    alignItems: "center",
  },
  primaryBtnText: { color: "#ffffff", fontSize: 15, fontWeight: "700" },
  savedText: {
    marginTop: 10,
    fontSize: 13,
    color: "#0f766e",
    fontWeight: "600",
    textAlign: "center",
  },
  secondaryBtn: {
    marginTop: 10,
    backgroundColor: "#e2e8f0",
    paddingVertical: 12,
    borderRadius: 12,
    alignItems: "center",
  },
  secondaryBtnText: { color: "#0f172a", fontSize: 14, fontWeight: "600" },
});