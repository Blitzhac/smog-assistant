// ONLY public backend URL lives in the mobile bundle.
// ZERO third-party API keys (Gemini, CPCB, NASA, Google AQ) are ever shipped in the APK.
export const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_URL ?? "http://10.0.2.2:8000";
