"""
LINE push notification integration.

This calls the REAL LINE Messaging API (https://developers.line.biz/en/reference/messaging-api/#send-push-message)
-- not a mock. It sends an actual push message to a real LINE user/Official
Account follower, the same way the proposal doc describes ("push the
decision to the farmer's phone via LINE, since that's what Thai farmers
already use day to day").

It needs two real credentials from a LINE Official Account (free to create
at https://developers.line.biz/console/):
  - LINE_CHANNEL_ACCESS_TOKEN  (Messaging API channel access token)
  - LINE_USER_ID               (the recipient's LINE userId -- you get this
                                 from a webhook event, or your own userId in
                                 the LINE Developers console for testing)

Set them as environment variables before running app.py:

    Windows (PowerShell):
        $env:LINE_CHANNEL_ACCESS_TOKEN="xxxx"
        $env:LINE_USER_ID="Uxxxxxxxx"
        python app.py

    Mac/Linux:
        export LINE_CHANNEL_ACCESS_TOKEN=xxxx
        export LINE_USER_ID=Uxxxxxxxx
        python3 app.py

Without those set, this module does NOT silently pretend to send anything --
it returns status="not_configured" and shows you exactly the message text
that *would* have been pushed, so the dashboard stays honest about what's
real vs. not, same as the weather data.
"""
import os
import requests

LINE_PUSH_URL = "https://api.line.me/v2/bot/message/push"


def build_message(crop, action, reason_lines):
    emoji = {"apply": "✅", "wait": "⏳", "hold": "⏸️"}.get(action, "🌾")
    title = {
        "apply": "Apply fertilizer now",
        "wait": "Wait — rain incoming, hold off",
        "hold": "Hold — soil is sufficient",
    }.get(action, "Update")
    body = "\n".join(f"• {line}" for line in reason_lines[:3])
    return f"{emoji} Smart Farm — {crop.capitalize()}\n{title}\n\n{body}"


def send_line_notification(crop, action, reason_lines):
    """
    Sends (or, if not configured, drafts) a LINE push message for the
    current fertilizer recommendation. Always returns a dict describing
    exactly what happened -- never claims "sent" unless the LINE API
    actually returned 200.
    """
    message = build_message(crop, action, reason_lines)
    token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
    user_id = os.environ.get("LINE_USER_ID")

    if not token or not user_id:
        return dict(
            status="not_configured",
            source="LINE Messaging API (real, but no channel token / user id set on this machine)",
            message=message,
            detail="Set LINE_CHANNEL_ACCESS_TOKEN and LINE_USER_ID env vars to actually push this to a phone. "
                   "See line_notify.py header for setup steps.",
        )

    try:
        r = requests.post(
            LINE_PUSH_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={"to": user_id, "messages": [{"type": "text", "text": message}]},
            timeout=10,
        )
        if r.status_code == 200:
            return dict(status="sent", source="LINE Messaging API (live push)", message=message, detail=None)
        return dict(
            status="failed",
            source="LINE Messaging API (live call, non-200 response)",
            message=message,
            detail=f"{r.status_code}: {r.text[:300]}",
        )
    except Exception as e:
        return dict(
            status="failed",
            source="LINE Messaging API (request error)",
            message=message,
            detail=str(e),
        )


if __name__ == "__main__":
    result = send_line_notification("rice", "apply", ["Soil is short on N by 12kg/ha.", "No heavy rain in the next 3 days — safe window to apply now."])
    print(result["status"], "-", result["source"])
    print(result["message"])
    if result["detail"]:
        print("detail:", result["detail"])
