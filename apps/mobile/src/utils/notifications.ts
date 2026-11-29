import * as Notifications from "expo-notifications";
import { Platform } from "react-native";
import Constants from "expo-constants";

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  }),
});

let customChannelReady = false;

export function isWithinQuietHours(
  quietStart: number,
  quietEnd: number,
  now = new Date()
): boolean {
  const hour = now.getHours();
  if (quietStart === quietEnd) return false;
  if (quietStart < quietEnd) {
    return hour >= quietStart && hour < quietEnd;
  }
  return hour >= quietStart || hour < quietEnd;
}

export async function ensureNotificationPermissions(): Promise<boolean> {
  const existing = await Notifications.getPermissionsAsync();
  let granted = existing.status === "granted";

  if (!granted) {
    const requested = await Notifications.requestPermissionsAsync();
    granted = requested.status === "granted";
  }

  if (Platform.OS === "android" && granted && !customChannelReady) {
    try {
      await Notifications.setNotificationChannelAsync("smog-alerts", {
        name: "Smog & AQI Alerts",
        importance: Notifications.AndroidImportance.HIGH,
        vibrationPattern: [0, 250, 250, 250],
        lightColor: "#dc2626",
      });
      customChannelReady = true;
    } catch {
      // Expo Go SDK 58 Android bug: fall back to Expo's default channel
      customChannelReady = false;
    }
  }

  return granted;
}

export interface SmogAlertPayload {
  city: string;
  aqi: number;
  threshold: number;
  maskAdvice?: string;
}

export async function sendLocalSmogAlert(
  payload: SmogAlertPayload
): Promise<boolean> {
  const granted = await ensureNotificationPermissions();
  if (!granted) return false;

  const crossed = payload.aqi >= payload.threshold;
  const title = crossed
    ? `Smog Alert: ${payload.city} AQI ${payload.aqi}`
    : `Air Quality Update: ${payload.city} AQI ${payload.aqi}`;

  const body = crossed
    ? `AQI crossed your ${payload.threshold} limit. ${payload.maskAdvice ?? "Wear an N95 mask outdoors and keep windows sealed."}`
    : `Currently below your ${payload.threshold} alert threshold.`;

  await Notifications.scheduleNotificationAsync({
    content: {
      title,
      body,
      sound: "default",
      ...(Platform.OS === "android" && customChannelReady
        ? { channelId: "smog-alerts" }
        : {}),
    },
    trigger: null,
  });

  return true;
}

export async function registerForPushNotificationsAsync(): Promise<string | null> {
  const granted = await ensureNotificationPermissions();
  if (!granted) return null;

  const projectId =
    Constants.expoConfig?.extra?.eas?.projectId ??
    Constants.easConfig?.projectId;

  if (!projectId) {
    console.warn("Missing EAS projectId in app config.");
    return null;
  }

  const tokenResponse = await Notifications.getExpoPushTokenAsync({
    projectId,
  });
  return tokenResponse.data; // e.g., "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]"
}