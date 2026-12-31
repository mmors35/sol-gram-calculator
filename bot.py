
import os
import json
import base64
import urllib.request
import urllib.parse
import urllib.error

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = str(os.environ["TELEGRAM_CHAT_ID"])
GITHUB_TOKEN = os.environ["PANEL_TOKEN"]

REPO = "mmors35/sol-gram-calculator"
BRANCH = "main"
FILE_PATH = "settings.json"

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
GH_API = f"https://api.github.com/repos/{REPO}/contents/{FILE_PATH}"


def request(url, data=None, headers=None):
    req = urllib.request.Request(
        url,
        data=data,
        headers=headers or {},
        method="POST" if data is not None else "GET"
    )

    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def telegram(method, params=None):
    url = f"{TG_API}/{method}"

    if params:
        data = urllib.parse.urlencode(params).encode()
        result = request(url, data)
    else:
        result = request(url)

    if not result.get("ok"):
        raise RuntimeError(str(result))

    return result


def send_message(text):
    telegram("sendMessage", {
        "chat_id": CHAT_ID,
        "text": text
    })


def github_headers():
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }


def get_settings():
    result = request(
        GH_API + "?ref=" + BRANCH,
        headers=github_headers()
    )

    content = base64.b64decode(
        result["content"]
    ).decode("utf-8")

    return json.loads(content), result["sha"]


def save_settings(settings, sha):
    content = json.dumps(
        settings,
        ensure_ascii=False,
        indent=2
    )

    encoded = base64.b64encode(
        content.encode("utf-8")
    ).decode("ascii")

    payload = {
        "message": "Update calculator settings from Telegram",
        "content": encoded,
        "sha": sha,
        "branch": BRANCH
    }

    headers = github_headers()
    headers["Content-Type"] = "application/json"

    request(
        GH_API,
        data=json.dumps(payload).encode(),
        headers=headers
    )


def show_status():
    settings, _ = get_settings()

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
        "GRAM": "GRAM_NO",
        "GRAM_NO": "GRAM_NO",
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

    settings, sha = get_settings()
    settings[key] = value

    save_settings(settings, sha)

    return (
        f"تغییر ثبت شد.\n"
        f"{key} = {value}\n\n"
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

    try:
        if command == "/start":
            send_message(
                "سلام! ربات مدیریت محاسبه‌گر فعال است.\n\n"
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

            result = update_value(parts[1], parts[2])
            send_message(result)

        else:
            send_message("دستور ناشناخته است. /help را بفرست.")

    except Exception as error:
        print("Error:", str(error))
        send_message(
            "خطا در اجرای دستور. لطفاً لاگ GitHub را بررسی کن."
        )


def main():
    print("Telegram bot started")

    # دریافت آخرین پیام‌های موجود
    updates = telegram("getUpdates", {
        "offset": 0,
        "timeout": 0,
        "allowed_updates": json.dumps(["message"])
    })

    items = updates.get("result", [])

    if not items:
        print("No new messages")
        return

    last_update_id = None

    for item in items:
        last_update_id = item["update_id"]

        if "message" in item:
            handle_message(item["message"])

    if last_update_id is not None:
        telegram("getUpdates", {
            "offset": last_update_id + 1,
            "timeout": 0,
            "allowed_updates": json.dumps(["message"])
        })

    print("Bot finished")


if __name__ == "__main__":
    main()
