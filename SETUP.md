# @appwala.kabir Daily Reel Agent Setup

1. GitHub Repo mein ye saari files upload karo (`.github/workflows/daily_reel.yml` ke saath).
2. Repo **Settings -> Secrets and variables -> Actions -> New repository secret** mein ye 5 secrets add karo:
   - `GEMINI_API_KEY` (Google AI Studio se)
   - `TELEGRAM_BOT_TOKEN` (@BotFather se)
   - `TELEGRAM_CHAT_ID` (@userinfobot se)
   - `IG_USER_ID` (Instagram Business Account ID)
   - `IG_ACCESS_TOKEN` (Long-lived Meta Graph API Token)
3. **Actions** tab -> **Daily Reel Agent** -> **Run workflow** dabao aur test karo!
