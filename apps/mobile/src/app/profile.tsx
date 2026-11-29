import React, { useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Pressable,
  ScrollView,
  Share,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from "react-native";
import {
  CommuteMode,
  deleteHouseholdData,
  exportHouseholdData,
  updateHousehold,
} from "../../src/api/household";
import {
  CITIES,
  CityOption,
  DEFAULT_HOUSEHOLD,
  useHousehold,
} from "../../src/context/HouseholdContext";

import { CitySearchPicker } from "../../src/components/CitySearchPicker";

const COMMUTE_MODES: { value: CommuteMode; label: string }[] = [
  { value: "car_petrol", label: "Petrol Car" },
  { value: "car_diesel", label: "Diesel Car" },
  { value: "two_wheeler", label: "2-Wheeler" },
  { value: "auto_cng", label: "Auto (CNG)" },
  { value: "metro", label: "Metro" },
  { value: "bus_cng", label: "Bus (CNG)" },
  { value: "walk_cycle", label: "Walk / Cycle" },
];

export default function ProfileScreen() {
  const { household, setHousehold, resetHousehold } = useHousehold();

  const [selectedCity, setSelectedCity] = useState<CityOption>(household.city);
  const [commuteMode, setCommuteMode] = useState<CommuteMode>(
    household.commute_mode
  );
  const [commuteKm, setCommuteKm] = useState(
    String(household.commute_km_roundtrip)
  );
  const [alertAqi, setAlertAqi] = useState(
    String(household.alert_aqi_threshold)
  );
  const [hasPurifier, setHasPurifier] = useState(household.has_purifier);
  const [hasChildren, setHasChildren] = useState(household.has_children);
  const [parentalConsentGranted, setParentalConsentGranted] = useState(
    household.parental_consent_granted
  );
  const [hasElderly, setHasElderly] = useState(household.has_elderly);
  const [hasRespiratory, setHasRespiratory] = useState(
    household.has_respiratory_condition
  );
  const [busy, setBusy] = useState<"save" | "export" | "delete" | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  function handleChildrenToggle(value: boolean) {
    setHasChildren(value);
    if (!value) {
      setParentalConsentGranted(false);
    }
  }

  async function onSave() {
    if (hasChildren && !parentalConsentGranted) {
      Alert.alert(
        "Parental Consent Required",
        "Please enable the DPDP Act 2023 parental consent switch before saving a household with children."
      );
      return;
    }

    setBusy("save");
    setStatusMessage(null);
    try {
      const clampedKm = Math.min(200, Math.max(0, Number(commuteKm) || 0));
      const clampedAqi = Math.min(
        500,
        Math.max(50, Math.round(Number(alertAqi) || 250))
      );
      const consentFlag = hasChildren ? parentalConsentGranted : false;

      await updateHousehold({
        region_code: selectedCity.region_code,
        lat: selectedCity.lat,
        lng: selectedCity.lng,
        home_type: "apartment",
        has_children: hasChildren,
        parental_consent_granted: consentFlag,
        has_elderly: hasElderly,
        opt_in_health_flags: {
          respiratory_sensitivity: hasRespiratory,
        },
        has_purifier: hasPurifier,
        cooking_fuel: "lpg",
        commute_mode: commuteMode,
        commute_km_roundtrip: clampedKm,
        alert_aqi_threshold: clampedAqi,
        quiet_hours_start: 22,
        quiet_hours_end: 7,
        consent_accepted: true,
      });

      setHousehold({
        city: selectedCity,
        commute_mode: commuteMode,
        commute_km_roundtrip: clampedKm,
        alert_aqi_threshold: clampedAqi,
        has_purifier: hasPurifier,
        has_children: hasChildren,
        parental_consent_granted: consentFlag,
        has_elderly: hasElderly,
        has_respiratory_condition: hasRespiratory,
      });

      setStatusMessage("Household profile saved and synced.");
    } catch (err) {
      Alert.alert("Save Failed", String(err));
    } finally {
      setBusy(null);
    }
  }

  async function onExport() {
    setBusy("export");
    setStatusMessage(null);
    try {
      const data = await exportHouseholdData();
      const formatted = JSON.stringify(data, null, 2);
      await Share.share({
        title: "Vayu DPDP Data Export",
        message: formatted,
      });
      setStatusMessage("DPDP data export ready.");
    } catch (err) {
      Alert.alert("Export Failed", String(err));
    } finally {
      setBusy(null);
    }
  }

  function onDeletePress() {
    Alert.alert(
      "Delete All Personal Data?",
      "This permanently erases your household profile and chat history under DPDP Act 2023 rights.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Delete Permanently",
          style: "destructive",
          onPress: async () => {
            setBusy("delete");
            setStatusMessage(null);
            try {
              await deleteHouseholdData();
              resetHousehold();
              setSelectedCity(DEFAULT_HOUSEHOLD.city);
              setCommuteMode(DEFAULT_HOUSEHOLD.commute_mode);
              setCommuteKm(String(DEFAULT_HOUSEHOLD.commute_km_roundtrip));
              setAlertAqi(String(DEFAULT_HOUSEHOLD.alert_aqi_threshold));
              setHasPurifier(DEFAULT_HOUSEHOLD.has_purifier);
              setHasChildren(DEFAULT_HOUSEHOLD.has_children);
              setParentalConsentGranted(
                DEFAULT_HOUSEHOLD.parental_consent_granted
              );
              setHasElderly(DEFAULT_HOUSEHOLD.has_elderly);
              setHasRespiratory(DEFAULT_HOUSEHOLD.has_respiratory_condition);
              setStatusMessage("All household data deleted.");
            } catch (err) {
              Alert.alert("Delete Failed", String(err));
            } finally {
              setBusy(null);
            }
          },
        },
      ]
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      <Text style={styles.heading}>Household Profile</Text>
      <Text style={styles.subtext}>
        Snapped to an approximate H3 grid cell only—never exact GPS or PII.
      </Text>

      <Text style={styles.label}>City</Text>
      <Text style={styles.label}>City</Text>
      <CitySearchPicker
        selectedCity={selectedCity}
        onSelectCity={setSelectedCity}
      />

      <Text style={styles.label}>Primary Commute Mode</Text>
      <View style={styles.chipRow}>
        {COMMUTE_MODES.map((m) => (
          <Pressable
            key={m.value}
            onPress={() => setCommuteMode(m.value)}
            style={[styles.chip, commuteMode === m.value && styles.chipActive]}
          >
            <Text
              style={[
                styles.chipText,
                commuteMode === m.value && styles.chipTextActive,
              ]}
            >
              {m.label}
            </Text>
          </Pressable>
        ))}
      </View>

      <View style={styles.inputRow}>
        <View style={styles.inputGroup}>
          <Text style={styles.label}>Round-trip Commute (km)</Text>
          <TextInput
            style={styles.input}
            keyboardType="numeric"
            value={commuteKm}
            onChangeText={setCommuteKm}
          />
        </View>
        <View style={styles.inputGroup}>
          <Text style={styles.label}>Alert AQI Threshold</Text>
          <TextInput
            style={styles.input}
            keyboardType="numeric"
            value={alertAqi}
            onChangeText={setAlertAqi}
          />
        </View>
      </View>

      <Text style={styles.label}>Home & Sensitive Groups</Text>
      <View style={styles.switchRow}>
        <Text style={styles.switchLabel}>HEPA Air Purifier at Home</Text>
        <Switch value={hasPurifier} onValueChange={setHasPurifier} />
      </View>

      <View style={styles.switchRow}>
        <Text style={styles.switchLabel}>Children (under 14)</Text>
        <Switch value={hasChildren} onValueChange={handleChildrenToggle} />
      </View>

      {hasChildren && (
        <View style={styles.consentBox}>
          <View style={styles.switchRow}>
            <Text style={styles.consentLabel}>
              I confirm verifiable parental consent to store a child household
              band (DPDP Act 2023).
            </Text>
            <Switch
              value={parentalConsentGranted}
              onValueChange={setParentalConsentGranted}
            />
          </View>
        </View>
      )}

      <View style={styles.switchRow}>
        <Text style={styles.switchLabel}>Older Adults (60+)</Text>
        <Switch value={hasElderly} onValueChange={setHasElderly} />
      </View>

      <View style={styles.switchRow}>
        <Text style={styles.switchLabel}>Asthma / Respiratory Sensitivity</Text>
        <Switch value={hasRespiratory} onValueChange={setHasRespiratory} />
      </View>

      <Pressable
        style={styles.primaryBtn}
        onPress={onSave}
        disabled={busy !== null}
      >
        {busy === "save" ? (
          <ActivityIndicator color="#fff" />
        ) : (
          <Text style={styles.primaryBtnText}>Save Household Profile</Text>
        )}
      </Pressable>

      {statusMessage && <Text style={styles.status}>{statusMessage}</Text>}

      <View style={styles.divider} />

      <Text style={styles.heading}>Privacy & DPDP Rights</Text>
      <Text style={styles.subtext}>
        Download a copy of your stored records or permanently delete them from
        the server in one tap.
      </Text>

      <Pressable
        style={styles.secondaryBtn}
        onPress={onExport}
        disabled={busy !== null}
      >
        {busy === "export" ? (
          <ActivityIndicator color="#1e293b" />
        ) : (
          <Text style={styles.secondaryBtnText}>Export My Data (JSON)</Text>
        )}
      </Pressable>

      <Pressable
        style={styles.dangerBtn}
        onPress={onDeletePress}
        disabled={busy !== null}
      >
        {busy === "delete" ? (
          <ActivityIndicator color="#fff" />
        ) : (
          <Text style={styles.dangerBtnText}>One-Tap Delete All Data</Text>
        )}
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#f8fafc" },
  content: { padding: 20, paddingBottom: 48 },
  heading: {
    fontSize: 20,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 4,
  },
  subtext: { fontSize: 13, color: "#475569", marginBottom: 16 },
  label: {
    fontSize: 13,
    fontWeight: "600",
    color: "#334155",
    marginTop: 12,
    marginBottom: 8,
  },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: {
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 18,
    backgroundColor: "#e2e8f0",
  },
  chipActive: { backgroundColor: "#0f766e" },
  chipText: { fontSize: 13, color: "#1e293b", fontWeight: "500" },
  chipTextActive: { color: "#ffffff" },
  inputRow: { flexDirection: "row", gap: 12, marginTop: 4 },
  inputGroup: { flex: 1 },
  input: {
    backgroundColor: "#ffffff",
    borderWidth: 1,
    borderColor: "#cbd5e1",
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 15,
    color: "#0f172a",
  },
  switchRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingVertical: 8,
    gap: 12,
  },
  switchLabel: { fontSize: 14, color: "#1e293b", flex: 1 },
  consentBox: {
    backgroundColor: "#f0fdfa",
    borderWidth: 1,
    borderColor: "#99f6e4",
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 4,
    marginBottom: 8,
  },
  consentLabel: { fontSize: 13, color: "#115e59", flex: 1 },
  primaryBtn: {
    marginTop: 20,
    backgroundColor: "#0f766e",
    paddingVertical: 14,
    borderRadius: 12,
    alignItems: "center",
  },
  primaryBtnText: { color: "#ffffff", fontSize: 15, fontWeight: "700" },
  status: {
    marginTop: 10,
    fontSize: 13,
    color: "#0f766e",
    fontWeight: "600",
    textAlign: "center",
  },
  divider: { height: 1, backgroundColor: "#cbd5e1", marginVertical: 24 },
  secondaryBtn: {
    backgroundColor: "#e2e8f0",
    paddingVertical: 13,
    borderRadius: 12,
    alignItems: "center",
    marginBottom: 12,
  },
  secondaryBtnText: { color: "#0f172a", fontSize: 15, fontWeight: "600" },
  dangerBtn: {
    backgroundColor: "#dc2626",
    paddingVertical: 13,
    borderRadius: 12,
    alignItems: "center",
  },
  dangerBtnText: { color: "#ffffff", fontSize: 15, fontWeight: "700" },
});