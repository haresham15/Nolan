"""
Pluggable Outbound & Interactive Two-Way Notification Channels
Each channel auto-activates when its encrypted DPAPI credentials are configured:
- WindowsToastChannel: Native Windows 11 Toast notifications via PowerShell WinRT
- MobilePushChannel: iOS / Cross-platform rich push via ntfy.sh or Pushcut
- TelegramBotChannel: Async httpx long-polling bot with inline Approve/Deny/Call/Snooze buttons
- TwilioSmsChannel: Outbound SMS alerts & inbound SMS reply parser
"""
import asyncio
import platform
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx

from security.keyring_bridge import keyring_bridge


class WindowsToastChannel:
    """Dispatches native Windows 11 toast notifications without external Python packages."""

    async def send(self, title: str, body: str) -> Dict[str, Any]:
        if platform.system() != "Windows":
            return {"sent": False, "channel": "WINDOWS_TOAST", "reason": "non-windows"}
        safe_title = title.replace("'", "''").replace("<", "").replace(">", "")[:120]
        safe_body = body.replace("'", "''").replace("<", "").replace(">", "")[:240]
        ps = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
            "$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            f"$xml.GetElementsByTagName('text')[0].AppendChild($xml.CreateTextNode('{safe_title}')) > $null; "
            f"$xml.GetElementsByTagName('text')[1].AppendChild($xml.CreateTextNode('{safe_body}')) > $null; "
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml); "
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Project J.A.R.V.I.S.').Show($toast)"
        )
        try:
            proc = await asyncio.create_subprocess_exec(
                "powershell", "-NoProfile", "-NonInteractive", "-Command", ps,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(proc.communicate(), timeout=5.0)
            return {"sent": proc.returncode == 0, "channel": "WINDOWS_TOAST"}
        except Exception as exc:
            return {"sent": False, "channel": "WINDOWS_TOAST", "error": str(exc)}


class MobilePushChannel:
    """Dispatches rich mobile push alerts via ntfy.sh and/or Pushcut (iOS)."""

    async def send(self, title: str, body: str, priority: str = "default", click_url: Optional[str] = None) -> Dict[str, Any]:
        ntfy_topic = keyring_bridge.get_secret("NTFY_TOPIC")
        pushcut_key = keyring_bridge.get_secret("PUSHCUT_API_KEY")
        results: List[Dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=8.0) as client:
            if ntfy_topic:
                url = ntfy_topic if ntfy_topic.startswith("http") else f"https://ntfy.sh/{ntfy_topic}"
                headers = {"Title": title[:120], "Priority": priority, "Tags": "robot,jarvis"}
                if click_url:
                    headers["Click"] = click_url
                try:
                    resp = await client.post(url, content=body.encode("utf-8"), headers=headers)
                    results.append({"provider": "ntfy", "sent": resp.status_code < 300, "status_code": resp.status_code})
                except Exception as exc:
                    results.append({"provider": "ntfy", "sent": False, "error": str(exc)})

            if pushcut_key:
                try:
                    resp = await client.post(
                        "https://api.pushcut.io/v1/notifications/JarvisAlert",
                        headers={"API-Key": pushcut_key},
                        json={"title": title, "text": body, "defaultAction": {"url": click_url} if click_url else None},
                    )
                    results.append({"provider": "pushcut", "sent": resp.status_code < 300, "status_code": resp.status_code})
                except Exception as exc:
                    results.append({"provider": "pushcut", "sent": False, "error": str(exc)})

        if not results:
            return {"sent": False, "channel": "IOS_PUSH", "reason": "NTFY_TOPIC and PUSHCUT_API_KEY not configured"}
        return {"sent": any(r.get("sent") for r in results), "channel": "IOS_PUSH", "providers": results}


class TwilioSmsChannel:
    """Sends outbound SMS notifications via Twilio REST API without requiring heavy SDK dependencies."""

    async def send(self, body: str, to_number: Optional[str] = None) -> Dict[str, Any]:
        sid = keyring_bridge.get_secret("TWILIO_ACCOUNT_SID")
        token = keyring_bridge.get_secret("TWILIO_AUTH_TOKEN")
        from_num = keyring_bridge.get_secret("TWILIO_FROM_NUMBER")
        dest = to_number or keyring_bridge.get_secret("USER_PHONE_NUMBER")
        if not all([sid, token, from_num, dest]):
            return {"sent": False, "channel": "SMS", "reason": "Twilio SMS credentials not configured"}

        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    url,
                    auth=(sid, token),
                    data={"From": from_num, "To": dest, "Body": body[:1500]},
                )
                return {"sent": resp.status_code < 300, "channel": "SMS", "status_code": resp.status_code}
        except Exception as exc:
            return {"sent": False, "channel": "SMS", "error": str(exc)}


class TelegramBotChannel:
    """
    Two-way interactive Telegram Bot using async httpx long-polling (zero inbound port needed).
    Supports inline Approve/Deny/Call/Snooze callback buttons and direct text commands to J.A.R.V.I.S.
    """

    def __init__(self):
        self._running = False
        self._poll_task: Optional[asyncio.Task] = None
        self._offset = 0
        self._on_command: Optional[Callable[[str], Awaitable[str]]] = None
        self._on_gate_action: Optional[Callable[[str, str], Awaitable[str]]] = None
        self._on_call_request: Optional[Callable[[str], Awaitable[str]]] = None
        self._on_ack: Optional[Callable[[str, str], Awaitable[None]]] = None

    def bind_handlers(
        self,
        on_command: Optional[Callable[[str], Awaitable[str]]] = None,
        on_gate_action: Optional[Callable[[str, str], Awaitable[str]]] = None,
        on_call_request: Optional[Callable[[str], Awaitable[str]]] = None,
        on_ack: Optional[Callable[[str, str], Awaitable[None]]] = None,
    ):
        self._on_command = on_command
        self._on_gate_action = on_gate_action
        self._on_call_request = on_call_request
        self._on_ack = on_ack

    def is_configured(self) -> bool:
        return bool(keyring_bridge.get_secret("TELEGRAM_BOT_TOKEN") and keyring_bridge.get_secret("TELEGRAM_CHAT_ID"))

    async def send(
        self,
        title: str,
        body: str,
        notification_id: Optional[str] = None,
        gate_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        token = keyring_bridge.get_secret("TELEGRAM_BOT_TOKEN")
        chat_id = keyring_bridge.get_secret("TELEGRAM_CHAT_ID")
        if not token or not chat_id:
            return {"sent": False, "channel": "TELEGRAM", "reason": "Telegram credentials not configured"}

        buttons: List[List[Dict[str, str]]] = []
        if gate_id:
            buttons.append([
                {"text": "Approve", "callback_data": f"gate:APPROVED:{gate_id}"},
                {"text": "Deny", "callback_data": f"gate:DENIED:{gate_id}"},
            ])
        action_row = []
        if notification_id:
            action_row.append({"text": "Acknowledge", "callback_data": f"ack:{notification_id}"})
        action_row.append({"text": "Call Me", "callback_data": f"call:{title[:40]}"})
        buttons.append(action_row)

        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": f"*{title}*\n{body}",
            "parse_mode": "Markdown",
            "reply_markup": {"inline_keyboard": buttons},
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload)
                return {"sent": resp.status_code < 300, "channel": "TELEGRAM", "status_code": resp.status_code}
        except Exception as exc:
            return {"sent": False, "channel": "TELEGRAM", "error": str(exc)}

    async def start_polling(self):
        if self._running or not self.is_configured():
            return
        self._running = True
        self._poll_task = asyncio.create_task(self._poll_loop())

    async def stop_polling(self):
        self._running = False
        if self._poll_task and not self._poll_task.done():
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass

    async def _poll_loop(self):
        token = keyring_bridge.get_secret("TELEGRAM_BOT_TOKEN")
        allowed_chat = str(keyring_bridge.get_secret("TELEGRAM_CHAT_ID") or "")
        if not token:
            return
        while self._running:
            try:
                async with httpx.AsyncClient(timeout=35.0) as client:
                    resp = await client.get(
                        f"https://api.telegram.org/bot{token}/getUpdates",
                        params={"offset": self._offset, "timeout": 25},
                    )
                    if resp.status_code != 200:
                        await asyncio.sleep(5.0)
                        continue
                    updates = resp.json().get("result", [])
                    for upd in updates:
                        self._offset = max(self._offset, int(upd["update_id"]) + 1)
                        await self._handle_update(client, token, allowed_chat, upd)
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(5.0)

    async def _handle_update(self, client: httpx.AsyncClient, token: str, allowed_chat: str, upd: Dict[str, Any]):
        cb = upd.get("callback_query")
        if cb:
            chat_id = str(cb.get("message", {}).get("chat", {}).get("id", ""))
            if allowed_chat and chat_id != allowed_chat:
                return
            data = str(cb.get("data", ""))
            reply_text = "Acknowledged, sir."
            if data.startswith("gate:") and self._on_gate_action:
                _, decision, gate_id = data.split(":", 2)
                reply_text = await self._on_gate_action(gate_id, decision)
            elif data.startswith("ack:") and self._on_ack:
                nid = data.split(":", 1)[1]
                await self._on_ack(nid, "TELEGRAM")
                reply_text = "Notification acknowledged."
            elif data.startswith("call:") and self._on_call_request:
                reason = data.split(":", 1)[1]
                reply_text = await self._on_call_request(reason)

            await client.post(
                f"https://api.telegram.org/bot{token}/answerCallbackQuery",
                json={"callback_query_id": cb["id"], "text": reply_text[:180]},
            )
            return

        msg = upd.get("message")
        if msg and msg.get("text"):
            chat_id = str(msg.get("chat", {}).get("id", ""))
            if allowed_chat and chat_id != allowed_chat:
                return
            text = msg["text"].strip()
            if self._on_command:
                answer = await self._on_command(text)
                await client.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": answer[:3800]},
                )
