
import os
import json
import base64
import time
import urllib.request
import urllib.parse
import urllib.error

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = str(os.environ["TELEGRAM_CHAT_ID"])
GITHUB_TOKEN = os.environ["PANEL_TOKEN"]

REPO = "mmors35/sol-gram-calculator"
BRANCH = "main"

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
GH_BASE = f"https://api.github.com/repos/{REPO}/contents"

SETTINGS_FILE = "settings.json"
STATE_FILE = "bot_state.json"

RUN_SECONDS = 260
POLL_TIMEOUT = 20


def request(url, data=None, headers=None, timeout=35):
    for attempt in range(4):
        try:
            req = urllib.request.Request(
                url,
                data=data,
                headers=headers or {},
                method="POST" if data is not None else "GET"
            )

            with urllib.request.urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))

        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")
            print("HTTP error:", error.code, body)

            if error.code not in (429, 500, 502, 503, 504):
                raise

            if attempt == 3:
                raise

            time.sleep(3 * (attempt + 1))

        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            OSError
        ) as error:
            print("Connection attempt", attempt + 1, "failed:", error)

            if attempt == 3:
                raise

            time.sleep(3 * (attempt + 1))


def telegram(method, params=None):
    url = f"{TG_API}/{method}"

    if params:
        data = urllib.parse.urlencode(params).encode()
        result = request(url, data, timeout=35)
    else:
        result = request(url, timeout=35)

    if not result.get("ok"):
        raise RuntimeError(str(result))

    return result


def send_message(message):
    telegram("sendMessage", {
        "chat_id": CHAT_ID,
        "text": message
    })


def github_headers():
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }


def get_file(path):
    print("Reading GitHub file:", path)

    result = request(
        f"{GH_BASE}/{path}?ref={BRANCH}",
        headers=github_headers()
    )

    content = base64.b64decode(result["content"]).decode("utf-8")

    return json.loads(content), result["sha"]


def save_file(path, data, sha, message):
    print("Writing GitHub file:", path)

    content = json.dumps(
        data,
        ensure_ascii=False,
        indent=2
    )

    encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")

    payload = {
        "message": message,
        "content": encoded,
        "sha": sha,
        "branch": BRANCH
    }

    headers = github_headers()
    headers["Content-Type"] = "application/json"

    result = request(
        f"{GH_BASE}/{path}",
        data=json.dumps(payload).encode(),
        headers=headers
    )

    return result["content"]["sha"]


def show_status():
    settings, _ = get_file(SETTINGS_FILE)

    return (
        "مقادیر فعلی محاسبه‌گر:\n\n"
        f"SOL: {settings.get('SOLANA_NO', '---')}\n"
        f"USDT: {settings.get('USDT_VOL', '---')}\n"
        f"GRAM: {settings.get('GRAM_NO', settings.get('BASE_GRAM', '---'))}\n"
        f"THOUSAND: {settings.get('THOUSAND_AMOUNT', '---')}"
    )


def update_value(key, value):
    keys = {
        "SOL": "SOLANA_NO",
        "SOLANA": "SOLANA_NO",
        "SOLANA_NO": "SOLANA_NO",
        "USDT": "USDT_VOL",
        "USDT_VOL": "USDT_VOL",
        "GRAM": "GRAM",
        "GRAM_NO": "GRAM",
        "BASE_GRAM": "GRAM",
        "THOUSAND": "THOUSAND_AMOUNT",
        "THOUSAND_AMOUNT": "THOUSAND_AMOUNT"
    }

    key = keys.get(key.upper())

    if not key:
        return "نام متغیر نامعتبر است."

    value = value.strip()

    if value.upper() == "XX":
        value = "XX"
    else:
        try:
            number = float(value)
            if number <= 0:
                return "عدد باید بزرگ‌تر از صفر باشد."
        except ValueError:
            return "مقدار واردشده معتبر نیست."

    settings, sha = get_file(SETTINGS_FILE)

    if key == "GRAM":
        if "GRAM_NO" in settings:
            real_key = "GRAM_NO"
        elif "BASE_GRAM" in settings:
            real_key = "BASE_GRAM"
        else:
            real_key = "GRAM_NO"
    else:
        real_key = key

    settings[real_key] = value

    save_file(
        SETTINGS_FILE,
        settings,
        sha,
        "Update calculator settings from Telegram"
    )

    return (
        "تغییر ثبت شد.\n"
        f"{real_key} = {value}\n\n"
        "تنظیمات در GitHub ذخیره شد."
    )


def handle_message(message):
    chat_id = str(message.get("chat", {}).get("id", ""))

    if chat_id != CHAT_ID:
        return

    text = message.get("text", "").strip()

    if not text:
        return

    parts = text.split()
    command = parts[0].split("@")[0].lower()

    if command == "/start":
        send_message(
            "سلام! ربات مدیریت محاسبه‌گر فعال است.\n"
            "برای راهنما /help را بفرست."
        )

    elif command == "/help":
        send_message(
            "دستورهای مدیریت:\n\n"
            "/status نمایش مقادیر فعلی\n"
            "/set SOL 60 تغییر سولانا\n"
            "/set USDT 1.2 تغییر تتر\n"
            "/set GRAM 8700 تغییر گرام\n"
            "/set THOUSAND 1000 تغییر مقدار دلار\n\n"
            "برای مقدار نامعتبر می‌توانی XX وارد کنی."
        )

    elif command == "/status":
        send_message(show_status())

    elif command == "/set":
        if len(parts) != 3:
            send_message("فرمت صحیح:\n/set SOL 60")
            return

        send_message(update_value(parts[1], parts[2]))

    else:
        send_message("دستور ناشناخته است. /help را بفرست.")


def main():
    print("Telegram bot started")

    state, state_sha = get_file(STATE_FILE)
    last_id = int(state.get("last_update_id", 0))

    start_time = time.monotonic()

    while time.monotonic() - start_time < RUN_SECONDS:
        try:
            updates = telegram("getUpdates", {
                "offset": last_id + 1,
                "timeout": POLL_TIMEOUT,
                "allowed_updates": json.dumps(["message"])
            })

            items = updates.get("result", [])

            if items:
                print("New messages:", len(items))

            for item in items:
                update_id = item["update_id"]

                if "message" in item:
                    handle_message(item["message"])

                state["last_update_id"] = update_id

                state_sha = save_file(
                    STATE_FILE,
                    state,
                    state_sha,
                    "Update Telegram bot state"
                )

                last_id = update_id

                print("Processed update:", update_id)

        except Exception as error:
            print("Polling error:", str(error))
            time.sleep(5)

    print("Polling period finished")
    print("Bot finished")


if __name__ == "__main__":
    main()
