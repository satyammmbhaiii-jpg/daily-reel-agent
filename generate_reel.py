import os
import json
import asyncio
import textwrap
import subprocess
import requests
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import edge_tts
from google import genai

# --- CONFIG ---
WIDTH, HEIGHT = 1080, 1920
FPS = 24
VOICE = "hi-IN-MadhurNeural"  # Young male Hindi/Hinglish voice
OUT_DIR = Path("out")
OUT_DIR.mkdir(exist_ok=True)

# Colors (Exact dark + yellow reference style)
BG_NAVY = (11, 16, 30)
CARD_BG = (20, 28, 48)
CARD_BORDER = (45, 60, 95)
YELLOW = (255, 214, 10)
WHITE = (245, 247, 250)
MUTED = (160, 174, 192)
DARK_TEXT = (15, 20, 35)

# Optional Avatar PNGs in assets/ folder (transparent background)
AVATAR_CLOSED = Path("assets/avatar_closed.png")
AVATAR_OPEN = Path("assets/avatar_open.png")


def get_font(size, bold=True):
  candidates = (
      [
          "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
      ]
      if bold
      else [
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
          "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
      ]
  )
  for p in candidates:
    if os.path.exists(p):
      return ImageFont.truetype(p, size)
  return ImageFont.load_default()


def generate_script():
  client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
  prompt = """
You create short, punchy 35-45 second Instagram Reels in Hinglish (Roman Hindi + English) for @appwala.kabir (a 17-year-old building apps from his phone).
Return ONLY valid JSON with this exact structure (no markdown, no backticks):
{
  "day_badge": "DAY - 14",
  "hook_title": "APP SE KAMAI?",
  "series_name": "KABIR APP SERIES",
  "part_label": "PART 1 / 5",
  "total_steps": 5,
  "caption": "Short Hinglish Instagram caption with 5 hashtags",
  "scenes": [
    {
      "step": 1,
      "type": "intro",
      "card_title": "01 APP PLAN",
      "card_body": "Short 1-line UI text",
      "pill": "App se kamai kaise hoti hai?",
      "voice": "Natural Hinglish voiceover line for this scene."
    }
  ]
}
Make 6 scenes total: 1 intro, 4 explainer steps (step 1 to 4 or 5), and 1 outro with pill "Follow karo next part ke liye".
Keep pill text under 6 words. Keep voiceover energetic, direct, and conversational.
"""
  resp = client.models.generate_content(
          model="gemini-2.5-flash-lite",
      contents=prompt,
  )
  raw = resp.text.strip()
  if raw.startswith("```"):
    raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
  return json.loads(raw)


async def tts_to_file(text, out_path):
  comm = edge_tts.Communicate(text, VOICE, rate="+6%")
  await comm.save(str(out_path))


def get_audio_duration(path):
  res = subprocess.run(
      [
          "ffprobe",
          "-v",
          "error",
          "-show_entries",
          "format=duration",
          "-of",
          "default=noprint_wrappers=1:nokey=1",
          str(path),
      ],
      capture_output=True,
      text=True,
      check=True,
  )
  return float(res.stdout.strip())


def draw_avatar(img, draw, is_open=False, full_screen=False):
  av_path = AVATAR_OPEN if (is_open and AVATAR_OPEN.exists()) else AVATAR_CLOSED
  if av_path.exists():
    av = Image.open(av_path).convert("RGBA")
    target_h = 720 if full_screen else 460
    ratio = target_h / av.height
    av = av.resize((int(av.width * ratio), target_h), Image.Resampling.LANCZOS)
    x = (WIDTH - av.width) // 2
    y = 760 if full_screen else HEIGHT - target_h - 40
    img.paste(av, (x, y), av)
    return

  # Fallback clean 2D vector-style avatar (blue hoodie) if PNG not uploaded yet
  cx = WIDTH // 2
  cy = 1040 if full_screen else 1570
  scale = 1.25 if full_screen else 0.9
  draw.rounded_rectangle(
      [
          cx - 190 * scale,
          cy + 70 * scale,
          cx + 190 * scale,
          cy + 340 * scale,
      ],
      radius=int(80 * scale),
      fill=(37, 99, 235),
      outline=(29, 78, 216),
      width=6,
  )
  draw.ellipse(
      [
          cx - 110 * scale,
          cy - 150 * scale,
          cx + 110 * scale,
          cy + 85 * scale,
      ],
      fill=(241, 194, 155),
      outline=(30, 41, 59),
      width=6,
  )
  draw.pieslice(
      [
          cx - 115 * scale,
          cy - 170 * scale,
          cx + 115 * scale,
          cy - 10 * scale,
      ],
      180,
      360,
      fill=(20, 24, 35),
  )
  for ex in (-40, 40):
    draw.ellipse(
        [
            cx + (ex - 12) * scale,
            cy - 45 * scale,
            cx + (ex + 12) * scale,
            cy - 18 * scale,
        ],
        fill=(15, 23, 42),
    )
  if is_open:
    draw.rounded_rectangle(
        [cx - 28 * scale, cy + 18 * scale, cx + 28 * scale, cy + 50 * scale],
        radius=int(14 * scale),
        fill=(180, 50, 60),
    )
  else:
    draw.line(
        [cx - 25 * scale, cy + 32 * scale, cx + 25 * scale, cy + 32 * scale],
        fill=(30, 41, 59),
        width=int(7 * scale),
    )


def render_frame(data, scene, is_open=False):
  img = Image.new("RGB", (WIDTH, HEIGHT), BG_NAVY)
  draw = ImageDraw.Draw(img)

  f_badge = get_font(34, bold=True)
  f_title = get_font(74, bold=True)
  f_sub = get_font(40, bold=True)
  f_card_t = get_font(54, bold=True)
  f_card_b = get_font(38, bold=False)
  f_pill = get_font(44, bold=True)
  f_step = get_font(34, bold=True)

  s_type = scene.get("type", "step")
  cur_step = int(scene.get("step", 1))
  total_steps = int(data.get("total_steps", 5))

  if s_type in ("intro", "outro"):
    badge_text = data.get("day_badge", "DAY - 14")
    draw.rounded_rectangle(
        [WIDTH // 2 - 170, 170, WIDTH // 2 + 170, 240],
        radius=35,
        fill=CARD_BG,
        outline=YELLOW,
        width=4,
    )
    draw.text(
        (WIDTH // 2, 205), badge_text, fill=YELLOW, font=f_badge, anchor="mm"
    )

    heading = (
        data.get("hook_title", "APP SE KAMAI?")
        if s_type == "intro"
        else "FOLLOW KARO!"
    )
    wrapped = textwrap.wrap(heading, width=16)
    y = 360
    for line in wrapped:
      draw.text((WIDTH // 2, y), line, fill=YELLOW, font=f_title, anchor="mm")
      y += 90

    draw_avatar(img, draw, is_open=is_open, full_screen=True)

  else:
    draw.text(
        (70, 110),
        data.get("series_name", "KABIR APP SERIES"),
        fill=WHITE,
        font=f_sub,
        anchor="lm",
    )
    draw.text(
        (WIDTH - 70, 110),
        data.get("part_label", "PART 1 / 5"),
        fill=YELLOW,
        font=f_badge,
        anchor="rm",
    )

    bar_y = 210
    start_x, end_x = 120, WIDTH - 120
    gap = (end_x - start_x) // max(total_steps - 1, 1)
    draw.line(
        [start_x, bar_y, end_x, bar_y], fill=CARD_BORDER, width=10
    )
    active_x = start_x + gap * (min(cur_step, total_steps) - 1)
    draw.line([start_x, bar_y, active_x, bar_y], fill=YELLOW, width=10)
    for i in range(1, total_steps + 1):
      x = start_x + gap * (i - 1)
      is_done = i <= cur_step
      fill = YELLOW if is_done else CARD_BG
      outline = YELLOW if is_done else CARD_BORDER
      txt_c = DARK_TEXT if is_done else MUTED
      draw.ellipse(
          [x - 36, bar_y - 36, x + 36, bar_y + 36],
          fill=fill,
          outline=outline,
          width=5,
      )
      draw.text((x, bar_y), str(i), fill=txt_c, font=f_step, anchor="mm")

    draw.rounded_rectangle(
        [70, 340, WIDTH - 70, 1060],
        radius=44,
        fill=CARD_BG,
        outline=CARD_BORDER,
        width=5,
    )
    draw.rounded_rectangle(
        [120, 400, 480, 470], radius=20, fill=YELLOW
    )
    draw.text(
        (300, 435),
        f"STEP {cur_step} OF {total_steps}",
        fill=DARK_TEXT,
        font=f_badge,
        anchor="mm",
    )
    ct = textwrap.wrap(scene.get("card_title", "NEXT STEP"), width=18)
    y = 580
    for line in ct:
      draw.text((120, y), line, fill=WHITE, font=f_card_t, anchor="lm")
      y += 72
    cb = textwrap.wrap(scene.get("card_body", ""), width=28)
    y += 30
    for line in cb:
      draw.text((120, y), line, fill=MUTED, font=f_card_b, anchor="lm")
      y += 56

    draw_avatar(img, draw, is_open=is_open, full_screen=False)

  pill_text = scene.get("pill", "").strip()
  if pill_text:
    pill_y = 1320 if s_type in ("intro", "outro") else 1170
    draw.rounded_rectangle(
        [80, pill_y - 62, WIDTH - 80, pill_y + 62],
        radius=62,
        fill=YELLOW,
    )
    draw.text(
        (WIDTH // 2, pill_y),
        pill_text[:34],
        fill=DARK_TEXT,
        font=f_pill,
        anchor="mm",
    )

  return img


def send_telegram_video(video_path, caption):
  token = os.environ["TELEGRAM_BOT_TOKEN"]
  chat_id = os.environ["TELEGRAM_CHAT_ID"]
  url = f"https://api.telegram.org/bot{token}/sendVideo"
  with open(video_path, "rb") as vf:
    requests.post(
        url,
        data={"chat_id": chat_id, "caption": caption[:1000]},
        files={"video": vf},
        timeout=120,
    ).raise_for_status()


def main():
  data = generate_script()
  scene_videos = []

  for idx, scene in enumerate(data["scenes"]):
    audio_path = OUT_DIR / f"scene_{idx}.mp3"
    asyncio.run(tts_to_file(scene["voice"], audio_path))
    dur = get_audio_duration(audio_path)

    f_closed = OUT_DIR / f"scene_{idx}_closed.png"
    f_open = OUT_DIR / f"scene_{idx}_open.png"
    render_frame(data, scene, is_open=False).save(f_closed)
    render_frame(data, scene, is_open=True).save(f_open)

    list_file = OUT_DIR / f"scene_{idx}.txt"
    t = 0.0
    toggle = False
    with open(list_file, "w") as lf:
      while t < dur:
        step = min(0.18, dur - t)
        img_p = f_open if toggle else f_closed
        lf.write(f"file '{img_p.resolve()}'\n")
        lf.write(f"duration {step:.3f}\n")
        t += step
        toggle = not toggle
      lf.write(f"file '{f_closed.resolve()}'\n")

    vid_out = OUT_DIR / f"scene_{idx}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-i",
            str(audio_path),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(FPS),
            "-c:a",
            "aac",
            "-shortest",
            str(vid_out),
        ],
        check=True,
    )
    scene_videos.append(vid_out)

  concat_list = OUT_DIR / "all_scenes.txt"
  with open(concat_list, "w") as f:
    for v in scene_videos:
      f.write(f"file '{v.resolve()}'\n")

  final_mp4 = OUT_DIR / "final_reel.mp4"
  subprocess.run(
      [
          "ffmpeg",
          "-y",
          "-f",
          "concat",
          "-safe",
          "0",
          "-i",
          str(concat_list),
          "-c",
          "copy",
          str(final_mp4),
      ],
      check=True,
  )

  send_telegram_video(final_mp4, data.get("caption", "Daily Reel Ready!"))
  print("Done! Sent to Telegram.")


if __name__ == "__main__":
  main()
