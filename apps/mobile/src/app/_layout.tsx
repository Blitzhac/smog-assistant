import { Ionicons } from "@expo/vector-icons";
import { Tabs } from "expo-router";
import React, { useEffect } from "react";
import { HouseholdProvider, useHousehold } from "../context/HouseholdContext";
import { registerForPushNotificationsAsync } from "../utils/notifications";
import { savePushToken } from "../api/household";

function RootTabs() {
  useEffect(() => {
    void registerForPushNotificationsAsync()
      .then(async (token) => {
        if (!token) return;
        await savePushToken(token);
        console.log("Saved Expo Push Token");
      })
      .catch((err) => {
        console.warn("Push token registration failed:", err);
      });
  }, []);

  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: "#0f766e",
        tabBarInactiveTintColor: "#64748b",
        headerStyle: { backgroundColor: "#ffffff" },
        headerTitleStyle: { fontWeight: "700", color: "#0f172a" },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: "Today's Plan",
          tabBarIcon: ({ color, size }) => (
            <Ionicons
              name="partly-sunny-outline"
              size={size}
              color={typeof color === "string" ? color : undefined}
            />
          ),
        }}
      />
      <Tabs.Screen
        name="impact"
        options={{
          title: "Impact",
          tabBarIcon: ({ color, size }) => (
            <Ionicons
              name="bar-chart-outline"
              size={size}
              color={typeof color === "string" ? color : undefined}
            />
          ),
        }}
      />
      <Tabs.Screen
        name="chat"
        options={{
          title: "Ask AI",
          tabBarIcon: ({ color, size }) => (
            <Ionicons
              name="chatbubble-ellipses-outline"
              size={size}
              color={typeof color === "string" ? color : undefined}
            />
          ),
        }}
      />
      <Tabs.Screen
        name="alerts"
        options={{
          title: "Alerts",
          tabBarIcon: ({ color, size }) => (
            <Ionicons
              name="notifications-outline"
              size={size}
              color={typeof color === "string" ? color : undefined}
            />
          ),
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: "Profile",
          tabBarIcon: ({ color, size }) => (
            <Ionicons
              name="person-outline"
              size={size}
              color={typeof color === "string" ? color : undefined}
            />
          ),
        }}
      />
    </Tabs>
  );
}

export default function RootLayout() {
  return (
    <HouseholdProvider>
      <RootTabs />
    </HouseholdProvider>
  );
}