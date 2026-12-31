import os
import time
import json
from pathlib import Path
import requests

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
IG_USER_ID = os.getenv("IG_USER_ID", "").strip()
IG_ACCESS_TOKEN = os.getenv("IG_ACCESS_TOKEN", "").strip()
DAY_FILE = Path("day_count.txt")
OUT_DIR = Path("output")

def tg_url(method):
    return f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"

def upload_tmpfile(file_path):
    with open(file_path, "rb") as f:
        r = requests.post("https://tmpfiles.org/api/v1/upload", files={"file": f}, timeout=60)
    r.raise_for_status()
    raw_url = r.json()["data"]["url"]
    return raw_url.replace("tmpfiles.org/", "tmpfiles.org/dl/")

def post_to_instagram(video_url, caption):
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        raise RuntimeError("Instagram credentials missing in GitHub Secrets.")
    # Step 1: Create container
    c_resp = requests.post(
        f"https://graph.facebook.com/v20.0/{IG_USER_ID}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "access_token": IG_ACCESS_TOKEN,
        },
        timeout=60,
    )
    c_resp.raise_for_status()
    creation_id = c_resp.json()["id"]

    # Step 2: Poll processing status
    for _ in range(18):
        time.sleep(10)
        s = requests.get(
            f"https://graph.facebook.com/v20.0/{creation_id}",
            params={"fields": "status_code", "access_token": IG_ACCESS_TOKEN},
            timeout=30,
        ).json()
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            raise RuntimeError(f"IG processing error: {s}")

    # Step 3: Publish
    p_resp = requests.post(
        f"https://graph.facebook.com/v20.0/{IG_USER_ID}/media_publish",
        data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN},
        timeout=60,
    )
    p_resp.raise_for_status()
    return p_resp.json()

def send_for_approval():
    if not BOT_TOKEN or not CHAT_ID:
        print("Telegram secrets missing; skipping approval step.")
        return

    day = int(DAY_FILE.read_text().strip())
    caption = (OUT_DIR / "caption.txt").read_text(encoding="utf-8")
    reel_path = OUT_DIR / "reel.mp4"

    keyboard = {
        "inline_keyboard": [[
            {"text": "✅ Approve & Post", "callback_data": f"approve_{day}"},
            {"text": "❌ Reject", "callback_data": f"reject_{day}"},
        ]]
    }

    with open(reel_path, "rb") as vf:
        requests.post(
            tg_url("sendVideo"),
            data={
                "chat_id": CHAT_ID,
                "caption": f"Day {day}/90 Ready!\n\n{caption[:900]}",
                "reply_markup": json.dumps(keyboard),
            },
            files={"video": vf},
            timeout=120,
        ).raise_for_status()

    print("Waiting up to 40 minutes for Telegram approval...")
    deadline = time.time() + 40 * 60
    offset = 0
    while time.time() < deadline:
        r = requests.get(tg_url("getUpdates"), params={"offset": offset, "timeout": 30}, timeout=45).json()
        for upd in r.get("result", []):
            offset = upd["update_id"] + 1
            cb = upd.get("callback_query")
            if not cb:
                continue
            data = cb.get("data", "")
            cb_id = cb["id"]
            if data == f"approve_{day}":
                requests.post(tg_url("answerCallbackQuery"), data={"callback_query_id": cb_id, "text": "Posting to Instagram..."})
                try:
                    tmp_url = upload_tmpfile(reel_path)
                    post_to_instagram(tmp_url, caption)
                    DAY_FILE.write_text(f"{day + 1}\n", encoding="utf-8")
                    requests.post(tg_url("sendMessage"), data={"chat_id": CHAT_ID, "text": f"Posted! Day {day} live. Next run: Day {day + 1}."})
                except Exception as e:
                    requests.post(tg_url("sendMessage"), data={"chat_id": CHAT_ID, "text": f"Post failed: {e}"})
                return
            if data == f"reject_{day}":
                requests.post(tg_url("answerCallbackQuery"), data={"callback_query_id": cb_id, "text": "Rejected."})
                requests.post(tg_url("sendMessage"), data={"chat_id": CHAT_ID, "text": f"Day {day} rejected. Kal phir se Day {day} banega."})
                return
        time.sleep(5)
    print("Approval timed out.")

if __name__ == "__main__":
    send_for_approval()
