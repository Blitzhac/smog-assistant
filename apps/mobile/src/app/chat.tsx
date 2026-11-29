import React, { useRef, useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { sendChatQuestion } from "../../src/api/chat";
import { useHousehold } from "../../src/context/HouseholdContext";

interface MessageItem {
  id: string;
  role: "user" | "assistant";
  text: string;
  citations?: string[];
  emergency?: boolean;
  usedGemini?: boolean;
  disclaimer?: string;
}

const STARTER_PROMPTS = [
  "Is it safe to jog outside today?",
  "What mask should my family wear?",
  "How can I lower indoor PM2.5 without a purifier?",
];

export default function ChatScreen() {
  const { household, toPlanRequest } = useHousehold();
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [remainingQuota, setRemainingQuota] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);

  async function submitQuestion(rawText: string) {
    const question = rawText.trim();
    if (question.length < 2 || sending) return;

    const userMsg: MessageItem = {
      id: `u-${Date.now()}`,
      role: "user",
      text: question,
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setError(null);
    setSending(true);

    try {
      const reply = await sendChatQuestion({
        ...toPlanRequest(),
        question,
      });

      setRemainingQuota(reply.remaining_daily_quota);
      const botMsg: MessageItem = {
        id: `a-${Date.now()}`,
        role: "assistant",
        text: reply.answer,
        citations: reply.citations,
        emergency: reply.emergency_triggered,
        usedGemini: reply.used_gemini,
        disclaimer: reply.disclaimer,
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch (err) {
      setError(String(err));
    } finally {
      setSending(false);
      setTimeout(() => {
        scrollRef.current?.scrollToEnd({ animated: true });
      }, 100);
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
      keyboardVerticalOffset={90}
    >
      <View style={styles.topBar}>
        <Text style={styles.contextPill}>
          Context: {household.city.label}
          {household.has_purifier ? " • HEPA" : ""}
          {household.has_children ? " • Children" : ""}
        </Text>
        {remainingQuota !== null && (
          <Text style={styles.quotaText}>{remainingQuota} left today</Text>
        )}
      </View>

      <ScrollView
        ref={scrollRef}
        style={styles.feed}
        contentContainerStyle={styles.feedContent}
        onContentSizeChange={() =>
          scrollRef.current?.scrollToEnd({ animated: true })
        }
      >
        {messages.length === 0 && (
          <View style={styles.emptyBox}>
            <Text style={styles.emptyTitle}>Ask Vayu Air Assistant</Text>
            <Text style={styles.emptySub}>
              Answers are grounded in your local AQI reading and saved household
              profile.
            </Text>
            <View style={styles.starterWrap}>
              {STARTER_PROMPTS.map((prompt) => (
                <Pressable
                  key={prompt}
                  style={styles.starterChip}
                  onPress={() => submitQuestion(prompt)}
                >
                  <Text style={styles.starterText}>{prompt}</Text>
                </Pressable>
              ))}
            </View>
          </View>
        )}

        {messages.map((msg) => (
          <View
            key={msg.id}
            style={[
              styles.bubble,
              msg.role === "user" ? styles.userBubble : styles.botBubble,
              msg.emergency && styles.emergencyBubble,
            ]}
          >
            {msg.emergency && (
              <Text style={styles.emergencyBanner}>
                URGENT HEALTH NOTICE — SEEK MEDICAL CARE
              </Text>
            )}
            <Text
              style={[
                styles.bubbleText,
                msg.role === "user" && styles.userBubbleText,
              ]}
            >
              {msg.text}
            </Text>

            {msg.citations && msg.citations.length > 0 && (
              <View style={styles.citationRow}>
                {msg.citations.map((c, idx) => (
                  <View key={idx} style={styles.citationPill}>
                    <Text style={styles.citationText}>{c}</Text>
                  </View>
                ))}
              </View>
            )}

            {msg.role === "assistant" && (
              <Text style={styles.metaFooter}>
                {msg.usedGemini ? "Grounded AI" : "Rule-based fallback"}
                {msg.disclaimer ? ` • ${msg.disclaimer}` : ""}
              </Text>
            )}
          </View>
        ))}

        {sending && (
          <View style={styles.loadingRow}>
            <ActivityIndicator size="small" color="#0f766e" />
            <Text style={styles.loadingText}>Checking local AQI & sources…</Text>
          </View>
        )}

        {error && (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{error}</Text>
          </View>
        )}
      </ScrollView>

      <View style={styles.inputBar}>
        <TextInput
          style={styles.input}
          placeholder="Ask about masks, windows, outdoor exercise..."
          placeholderTextColor="#94a3b8"
          value={input}
          onChangeText={setInput}
          maxLength={600}
          multiline
        />
        <Pressable
          style={[
            styles.sendBtn,
            (sending || input.trim().length < 2) && styles.sendBtnDisabled,
          ]}
          onPress={() => submitQuestion(input)}
          disabled={sending || input.trim().length < 2}
        >
          <Text style={styles.sendBtnText}>Send</Text>
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#f8fafc" },
  topBar: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: "#ffffff",
    borderBottomWidth: 1,
    borderBottomColor: "#e2e8f0",
  },
  contextPill: { fontSize: 12, fontWeight: "600", color: "#0f766e" },
  quotaText: { fontSize: 12, color: "#64748b", fontWeight: "500" },
  feed: { flex: 1 },
  feedContent: { padding: 16, paddingBottom: 24, gap: 12 },
  emptyBox: { paddingTop: 24 },
  emptyTitle: {
    fontSize: 20,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 6,
  },
  emptySub: { fontSize: 13, color: "#475569", marginBottom: 16, lineHeight: 19 },
  starterWrap: { gap: 8 },
  starterChip: {
    backgroundColor: "#ffffff",
    borderWidth: 1,
    borderColor: "#cbd5e1",
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 11,
  },
  starterText: { fontSize: 13, color: "#0f172a", fontWeight: "500" },
  bubble: {
    maxWidth: "88%",
    borderRadius: 14,
    padding: 13,
  },
  userBubble: {
    alignSelf: "flex-end",
    backgroundColor: "#0f766e",
  },
  botBubble: {
    alignSelf: "flex-start",
    backgroundColor: "#ffffff",
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  emergencyBubble: {
    borderColor: "#dc2626",
    backgroundColor: "#fef2f2",
  },
  emergencyBanner: {
    fontSize: 11,
    fontWeight: "800",
    color: "#b91c1c",
    marginBottom: 6,
  },
  bubbleText: { fontSize: 14, color: "#0f172a", lineHeight: 20 },
  userBubbleText: { color: "#ffffff" },
  citationRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
    marginTop: 8,
  },
  citationPill: {
    backgroundColor: "#f1f5f9",
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },
  citationText: { fontSize: 11, color: "#334155", fontWeight: "600" },
  metaFooter: {
    fontSize: 10,
    color: "#64748b",
    marginTop: 8,
  },
  loadingRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  loadingText: { fontSize: 13, color: "#475569" },
  errorBox: {
    backgroundColor: "#fef2f2",
    borderWidth: 1,
    borderColor: "#fecaca",
    borderRadius: 10,
    padding: 10,
  },
  errorText: { fontSize: 12, color: "#991b1b" },
  inputBar: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 8,
    padding: 12,
    backgroundColor: "#ffffff",
    borderTopWidth: 1,
    borderTopColor: "#e2e8f0",
  },
  input: {
    flex: 1,
    maxHeight: 100,
    backgroundColor: "#f8fafc",
    borderWidth: 1,
    borderColor: "#cbd5e1",
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: "#0f172a",
  },
  sendBtn: {
    backgroundColor: "#0f766e",
    paddingHorizontal: 16,
    paddingVertical: 11,
    borderRadius: 12,
  },
  sendBtnDisabled: { backgroundColor: "#94a3b8" },
  sendBtnText: { color: "#ffffff", fontSize: 14, fontWeight: "700" },
});