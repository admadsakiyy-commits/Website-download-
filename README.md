# Website Downloader Bot v17.0

Telegram bot for website downloading + security scanning.
Built for Termux (Android) with Puppeteer JS rendering support.

## 📁 Module Structure

| File | Description |
|---|---|
| `config.py` | All constants & configuration |
| `ai.py` | Gemini AI integration (pure HTTP) |
| `security.py` | SSRF, path traversal, rate limiting, admin auth |
| `utils.py` | Queue, auto-delete, DB, resume state, progress bar |
| `downloader.py` | Web fetching, asset extraction, sitemap, download engine |
| `scanner.py` | Vuln scan, API discovery, tech fingerprint, fuzz, bypass403, subdomains |
| `features.py` | Force join, app assets, antibot, smart fuzz, JWT attack, mystats |
| `handlers.py` | All Telegram command handlers & callbacks |
| `main.py` | Entry point — bot setup & run |

## ⚙️ Termux Setup

```bash
pkg update && pkg upgrade -y
pkg install python nodejs -y
pip install -r requirements.txt
npm install puppeteer
cp .env.example .env
# .env ထဲ BOT_TOKEN ထည့်ပါ
python main.py
```

## ⚠️ Security Warning

- `.env` file ကို **절대** git commit မလုပ်ပါနဲ့
- `BOT_TOKEN` နဲ့ `GEMINI_API_KEY` ကို hardcode မလုပ်ပါနဲ့
- Vulnerability scanning tools ကို **ကိုယ်ပိုင် target** မှာသာ သုံးပါ
