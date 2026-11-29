from __future__ import annotations

import httpx

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"


def is_in_quiet_hours(current_hour: int, start_hour: int, end_hour: int) -> bool:
    """Return True if current_hour (0-23) falls inside [start_hour, end_hour)."""
    if start_hour == end_hour:
        return False
    if start_hour < end_hour:
        return start_hour <= current_hour < end_hour
    # Wraps past midnight (e.g., 22 -> 7)
    return current_hour >= start_hour or current_hour < end_hour


async def send_aqi_push_alert(
    token: str,
    city: str,
    current_aqi: int,
    threshold: int,
) -> dict:
    payload = {
        "to": token,
        "title": f"Smog Alert: {city} AQI {current_aqi}",
        "body": f"Air quality crossed your {threshold} alert threshold.",
        "channelId": "smog-alerts",
        "priority": "high",
        "sound": "default",
        "data": {"city": city, "aqi": current_aqi},
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            EXPO_PUSH_URL,
            json=payload,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        response.raise_for_status()
        result = response.json()

    ticket = result.get("data", {})
    if isinstance(ticket, dict) and ticket.get("status") == "error":
        error_code = ticket.get("details", {}).get("error")
        if error_code == "DeviceNotRegistered":
            return {"status": "unregistered"}

    return {"status": "ok", "ticket": ticket}