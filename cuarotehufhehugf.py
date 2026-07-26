"""
Two-bot Telegram support system, using ONLY Python's standard library.
No 'pip install' needed at all — just plain Python 3.

- USER BOT: bot your customers/users talk to.
  On /start -> sends the greeting, then notifies you (curator) via
  the curator bot. Every message (text or photo) a user sends after
  that gets forwarded to you.

- CURATOR BOT: separate bot, just for you. You reply with:

      /reply <user_id> <your message>

  or, to send a photo back:

      send a photo in the curator bot chat with caption:
      /replyphoto <user_id> <optional text>

Setup:
1. Fill in USER_BOT_TOKEN, CURATOR_BOT_TOKEN, CURATOR_ID below.
2. Run: python curator_bot_v3.py
"""

import json
import threading
import time
import urllib.request
import urllib.parse
import urllib.error
from html import escape as html_escape

# ----- CONFIG -----
USER_BOT_TOKEN = "8988795725:AAFDUjopxD_fU79hFg0TWfKxksmaUvbtVcU"
CURATOR_BOT_TOKEN = "8864839221:AAGehZ438nM06hYnb2KykFxA2mpiL-dniQo"
CURATOR_ID = 6131736420
GREETING_TEXT = "привет жди куратора"
# -------------------


def api_call(token: str, method: str, params: dict, timeout: int = 35):
    """Call a Telegram Bot API method with JSON params, using only urllib."""
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(params).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        print(f"[{method}] HTTP error {e.code}: {body}")
        return None
    except Exception as e:
        print(f"[{method}] error: {e}")
        return None


def send_message(token: str, chat_id: int, text: str, parse_mode: str = None):
    params = {"chat_id": chat_id, "text": text}
    if parse_mode:
        params["parse_mode"] = parse_mode
    return api_call(token, "sendMessage", params)


def send_photo(token: str, chat_id: int, file_id: str, caption: str = "", parse_mode: str = None):
    params = {"chat_id": chat_id, "photo": file_id, "caption": caption}
    if parse_mode:
        params["parse_mode"] = parse_mode
    return api_call(token, "sendPhoto", params)


def get_updates(token: str, offset: int):
    result = api_call(
        token,
        "getUpdates",
        {"offset": offset, "timeout": 30},
        timeout=35,
    )
    if result and result.get("ok"):
        return result["result"]
    return []


# ---------- USER BOT LOOP ----------

def run_user_bot():
    print("User bot: starting polling...")
    offset = 0
    while True:
        updates = get_updates(USER_BOT_TOKEN, offset)
        for update in updates:
            offset = update["update_id"] + 1
            try:
                handle_user_update(update)
            except Exception as e:
                print(f"User bot: error handling update: {e}")


def handle_user_update(update: dict):
    message = update.get("message")
    if not message:
        return

    chat_id = message["chat"]["id"]
    from_user = message.get("from", {})
    full_name = " ".join(
        filter(None, [from_user.get("first_name"), from_user.get("last_name")])
    ) or "Unknown"
    username = f"@{from_user['username']}" if from_user.get("username") else "(no username)"
    user_id = from_user.get("id", chat_id)

    text = message.get("text")

    if text == "/start":
        send_message(USER_BOT_TOKEN, chat_id, GREETING_TEXT)
        safe_name = html_escape(full_name)
        safe_username = html_escape(username)
        info_text = (
            "🔔 Новый пользователь нажал /start\n"
            f"Имя: {safe_name}\n"
            f"Username: {safe_username}\n"
            f"ID: {user_id}\n\n"
            f"Ответить: <code>/reply {user_id} </code>"
        )
        send_message(CURATOR_BOT_TOKEN, CURATOR_ID, info_text, parse_mode="HTML")
        return

    if "photo" in message:
        photo_file_id = message["photo"][-1]["file_id"]
        caption = html_escape(message.get("caption", ""))
        safe_name = html_escape(full_name)
        info = (
            f"📷 Фото от {safe_name} (ID: {user_id}):\n"
            f"{caption}\n\n"
            f"Ответить текстом: <code>/reply {user_id} </code>\n"
            f"Ответить фото: пришлите фото с подписью <code>/replyphoto {user_id} </code>"
        )
        send_photo(CURATOR_BOT_TOKEN, CURATOR_ID, photo_file_id, info, parse_mode="HTML")
        return

    if text:
        safe_name = html_escape(full_name)
        safe_text = html_escape(text)
        msg = (
            f"✉️ От {safe_name} (ID: {user_id}):\n"
            f"{safe_text}\n\n"
            f"Ответить: <code>/reply {user_id} </code>"
        )
        send_message(CURATOR_BOT_TOKEN, CURATOR_ID, msg, parse_mode="HTML")


# ---------- CURATOR BOT LOOP ----------

def run_curator_bot():
    print("Curator bot: starting polling...")
    offset = 0
    while True:
        updates = get_updates(CURATOR_BOT_TOKEN, offset)
        for update in updates:
            offset = update["update_id"] + 1
            try:
                handle_curator_update(update)
            except Exception as e:
                print(f"Curator bot: error handling update: {e}")


def handle_curator_update(update: dict):
    message = update.get("message")
    if not message:
        return

    chat_id = message["chat"]["id"]
    if chat_id != CURATOR_ID:
        return

    text = message.get("text", "")

    if text.startswith("/reply"):
        parts = text.split(maxsplit=2)
        if len(parts) < 3 or not parts[1].isdigit():
            send_message(
                CURATOR_BOT_TOKEN, CURATOR_ID,
                "Использование: /reply <user_id> <текст>"
            )
            return
        target_id = int(parts[1])
        reply_text = parts[2]
        result = send_message(USER_BOT_TOKEN, target_id, reply_text)
        if result and result.get("ok"):
            send_message(CURATOR_BOT_TOKEN, CURATOR_ID, "Отправлено ✅")
        else:
            send_message(CURATOR_BOT_TOKEN, CURATOR_ID, "Ошибка отправки ❌")
        return

    if "photo" in message:
        caption = message.get("caption", "")
        parts = caption.split(maxsplit=2)
        if len(parts) < 2 or parts[0] != "/replyphoto" or not parts[1].isdigit():
            send_message(
                CURATOR_BOT_TOKEN, CURATOR_ID,
                "Использование: пришлите фото с подписью "
                "'/replyphoto <user_id> <текст>'"
            )
            return
        target_id = int(parts[1])
        caption_text = parts[2] if len(parts) > 2 else ""
        photo_file_id = message["photo"][-1]["file_id"]
        result = send_photo(USER_BOT_TOKEN, target_id, photo_file_id, caption_text)
        if result and result.get("ok"):
            send_message(CURATOR_BOT_TOKEN, CURATOR_ID, "Фото отправлено ✅")
        else:
            send_message(CURATOR_BOT_TOKEN, CURATOR_ID, "Ошибка отправки ❌")


# ---------- MAIN ----------

def main():
    t1 = threading.Thread(target=run_user_bot, daemon=True)
    t2 = threading.Thread(target=run_curator_bot, daemon=True)
    t1.start()
    t2.start()

    print("Both bots running. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopping.")


if __name__ == "__main__":
    main()
