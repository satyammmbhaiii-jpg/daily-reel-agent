import os
import json
import asyncio
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import edge_tts
from google import genai

DAY_FILE = Path("day_count.txt")
OUT_DIR = Path("output")
OUT_DIR.mkdir(exist_ok=True)

def get_day():
    if DAY_FILE.exists():
        return int(DAY_FILE.read_text().strip() or "12")
    return 12

def generate_script(day):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    fallback = {
        "hook": f"Day {day}/90: Laptop ke bina app banana!",
        "lines": [
            f"Aaj hai Day {day} mere 90 din ke mission ka.",
            "Laptop nahi hai, sirf phone se code likh raha hoon.",
            "Roz ek step aage, apna setup khud banaunga.",
            "Follow karo @appwala.kabir is safar ke liye!"
        ],
        "code": f"// Day {day}/90\nconst mission = 'Own Laptop';\nbuildApp();",
        "caption": f"Day {day}/90 | Mission: 90 din mein apna laptop!\n\nPhone se hi apps bana raha hoon. Roz ki progress dekhne ke liye follow karo @appwala.kabir\n\n#appwalakabir #90daychallenge #coding #indiancoder #hinglish #appdevelopment #buildinpublic",
    }
    if not api_key:
        return fallback

    try:
        client = genai.Client(api_key=api_key)
        prompt = f"""Tum Instagram page @appwala.kabir ("Apps banata hoon | Mission: 90 din mein apna laptop") ke liye ek 25-second Hinglish coding hustle reel script banao.
Aaj Day {day}/90 hai.
Sirf valid JSON return karo bina markdown backticks ke, exact keys:
{{
  "hook": "short catchy 5-7 word Hinglish hook",
  "lines": ["line 1", "line 2", "line 3", "line 4"],
  "code": "3 short lines of realistic JS/Python code separated by \\n",
  "caption": "engaging Hinglish Instagram caption with hashtags"
}}"""
        resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        text = resp.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(text)
        if all(k in data for k in ("hook", "lines", "code", "caption")):
            return data
    except Exception as e:
        print("Gemini fallback triggered:", e)
    return fallback

def load_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def draw_gradient(w, h):
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        r = int(20 + (y / h) * 18)
        g = int(12 + (y / h) * 10)
        b = int(48 + (y / h) * 65)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img

def wrap_text(text, font, max_width, draw):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def create_frame(day, hook, subtitle, code_text, filename):
    w, h = 720, 1280
    img = draw_gradient(w, h)
    draw = ImageDraw.Draw(img)

    f_badge = load_font(34)
    f_hook = load_font(42)
    f_code = load_font(26)
    f_sub = load_font(36)
    f_small = load_font(24)

    # Header badge
    draw.rounded_rectangle([40, 70, 320, 130], radius=16, fill=(250, 204, 21))
    draw.text((62, 82), f"DAY {day} / 90", font=f_badge, fill=(20, 12, 48))

    # Progress bar
    draw.rounded_rectangle([40, 155, 680, 175], radius=10, fill=(60, 45, 95))
    prog_w = int(40 + (640 * min(day, 90) / 90))
    draw.rounded_rectangle([40, 155, prog_w, 175], radius=10, fill=(56, 189, 248))

    # Hook banner
    y = 225
    for line in wrap_text(hook, f_hook, 620, draw)[:3]:
        draw.text((50, y), line, font=f_hook, fill=(255, 255, 255))
        y += 56

    # Code card
    draw.rounded_rectangle([45, 440, 675, 720], radius=20, fill=(15, 10, 35), outline=(99, 102, 241), width=3)
    draw.ellipse([70, 462, 86, 478], fill=(239, 68, 68))
    draw.ellipse([98, 462, 114, 478], fill=(250, 204, 21))
    draw.ellipse([126, 462, 142, 478], fill=(34, 197, 94))

    cy = 510
    for cline in code_text.splitlines()[:6]:
        draw.text((70, cy), cline, font=f_code, fill=(125, 211, 252))
        cy += 38

    # Subtitle box
    draw.rounded_rectangle([45, 810, 675, 1070], radius=20, fill=(30, 20, 65), outline=(250, 204, 21), width=2)
    sy = 845
    for sline in wrap_text(subtitle, f_sub, 580, draw)[:4]:
        draw.text((70, sy), sline, font=f_sub, fill=(250, 204, 21))
        sy += 50

    # Footer
    draw.text((220, 1150), "@appwala.kabir", font=f_small, fill=(203, 213, 225))
    img.save(filename)

async def make_tts(text, out_audio):
    communicate = edge_tts.Communicate(text, voice="en-IN-PrabhatNeural")
    await communicate.save(str(out_audio))

def build_video(day, data):
    audio_path = OUT_DIR / "voice.mp3"
    full_text = f"{data['hook']}. " + " ".join(data["lines"])
    asyncio.run(make_tts(full_text, audio_path))

    # Cover image
    cover_path = OUT_DIR / "cover.png"
    create_frame(day, data["hook"], "Mission: 90 din mein apna laptop", data["code"], cover_path)

    # Save caption
    (OUT_DIR / "caption.txt").write_text(data["caption"], encoding="utf-8")

    # Get audio duration
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)
    ]).decode().strip()
    total_dur = max(float(probe), 10.0)

    slides = [data["hook"]] + data["lines"]
    per_slide = total_dur / len(slides)
    concat_file = OUT_DIR / "slides.txt"
    lines = []
    for i, text in enumerate(slides):
        img_p = OUT_DIR / f"frame_{i}.png"
        create_frame(day, data["hook"], text, data["code"], img_p)
        lines.append(f"file '{img_p.resolve()}'\n")
        lines.append(f"duration {per_slide:.2f}\n")
    lines.append(f"file '{(OUT_DIR / f'frame_{len(slides)-1}.png').resolve()}'\n")
    concat_file.write_text("".join(lines), encoding="utf-8")

    reel_path = OUT_DIR / "reel.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-i", str(audio_path), "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-r", "30", "-c:a", "aac", "-shortest", str(reel_path)
    ], check=True)
    print(f"Reel ready: {reel_path} (Day {day})")

if __name__ == "__main__":
    day = get_day()
    script_data = generate_script(day)
    build_video(day, script_data)
