#!/usr/bin/env python3
# Auto-split from aicmd.py (Website Downloader Bot v17.0)
#!/usr/bin/env python3
# ╔══════════════════════════════════════════════════════════════╗
# ║       Website Downloader Bot  v17.0  (Secure+Full Edition)  ║
# ║  ✅ SSRF Protection       ✅ Path Traversal Fix             ║
# ║  ✅ DB Race Condition Fix  ✅ Rate Limiting                  ║
# ║  ✅ Subprocess Injection   ✅ Log Sanitization              ║
# ║  ✅ Admin Auth Hardened    ✅ File Size Limit               ║
# ║  ✅ Resume Download        ✅ 50MB Split                    ║
# ║  ✅ JS/React/Vue Support   ✅ /vuln CF-aware Scanner        ║
# ║  ✅ Proxy Rotation         ✅ Health Check + Auto-Failover  ║
# ║  ✅ Timeout/Retry Fix      ✅ Termux Network Stable         ║
# ║  ✅ /tech Fingerprint       ✅ /extract Secret Scanner      ║
# ║  ✅ /monitor Alerts         ✅ /bypass403 Bypass Tester     ║
# ║  ✅ /subdomains Enum        ✅ /fuzz Path+Param Fuzzer      ║
# ╚══════════════════════════════════════════════════════════════╝
#
# Termux Setup:
#   pkg update && pkg upgrade -y
#   pkg install python nodejs -y
#   pip install python-telegram-bot requests beautifulsoup4 python-dotenv
#   npm install puppeteer
#   cp .env.example .env   # ပြီးရင် .env ထဲ token ထည့်ပါ
#   python web_downloader_bot.py
# ══════════════════════════════════════════════════════════════

import os, re, json, time, shutil, zipfile, hashlib, hmac, string, struct, tempfile
import logging, asyncio, subprocess, socket, random, difflib, functools
from collections import defaultdict
from typing import Dict, List, Set, Tuple, Callable, Optional
import concurrent.futures
from datetime import datetime, date
from ipaddress import ip_address, ip_network, AddressValueError
from urllib.parse import urljoin, urlparse
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── Gemini AI — pure HTTP (no google-generativeai package needed) ──
GEMINI_AVAILABLE = True   # requests ရှိရင် အမြဲသုံးလို့ရ
from bs4 import BeautifulSoup
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)
from telegram.error import BadRequest, RetryAfter, TimedOut, NetworkError
from telegram.request import HTTPXRequest

# ── dotenv (optional but recommended) ────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # pip install python-dotenv မလုပ်ရသေးရင် skip

# ══════════════════════════════════════════════════
# ⚙️  CONFIG  —  .env မှ ယူသည် (fallback: hardcode)
# ══════════════════════════════════════════════════
BOT_TOKEN = os.getenv("BOT_TOKEN", "8627568943:AAEgDUxj_SlGtFlo8Etg0pmNz6N1Jpa-qys")
ADMIN_IDS = list(map(int, os.getenv("ADMIN_IDS", "1964475260").split(",")))
SECRET_KEY = os.getenv("SECRET_KEY", hashlib.sha256(os.urandom(32)).hexdigest())

DOWNLOAD_DIR    = os.path.expanduser("~/downloads/web_sources")
DB_FILE         = os.path.expanduser("~/downloads/bot_db.json")
RESUME_DIR      = os.path.expanduser("~/downloads/resume_states")
APP_ANALYZE_DIR = os.path.expanduser("~/downloads/app_analysis")
APP_MAX_MB      = int(os.getenv("APP_MAX_MB", "150"))   # max upload size
JS_RENDER       = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js_render.js")

DAILY_LIMIT      = int(os.getenv("DAILY_LIMIT", "5"))
MAX_WORKERS      = 5
MAX_PAGES        = 50
MAX_ASSETS       = 500
TIMEOUT          = 20
SPLIT_MB         = 45
MAX_ASSET_MB     = 100          # single asset max size
RATE_LIMIT_SEC   = 15           # per-user cooldown between requests
# ══════════════════════════════════════════════════

logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ── File log (session ပိတ်ရင်လည်း error မပျောက်ဖို့) ───
_file_handler = logging.FileHandler(
    os.path.expanduser("~/downloads/bot.log"), encoding="utf-8"
)
_file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logger.addHandler(_file_handler)

for d in [DOWNLOAD_DIR, RESUME_DIR, APP_ANALYZE_DIR]:
    os.makedirs(d, exist_ok=True)

download_semaphore: asyncio.Semaphore  # initialized in main()

# ── Queue system ──────────────────────────────────
QUEUE_MAX     = 20                    # max queue depth
_dl_queue: asyncio.Queue | None = None  # initialized in main()
_queue_pos: dict = {}                 # {uid: position}

# ── Auto-delete config ────────────────────────────
FILE_EXPIRY_HOURS = int(os.getenv("FILE_EXPIRY_HOURS", "24"))   # 24h ကြာရင် auto-delete

# ── Global locks / state ──────────────────────────
db_lock: asyncio.Lock                      # initialized in main()
user_last_req    = {}                      # rate limit tracker {uid: timestamp}
_cancel_flags: dict = {}                   # {uid: asyncio.Event} — /cancel signal
_ai_extra_scan_paths: list = []            # Gemini-generated vuln paths (per scan)

HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/120.0.0.0 Safari/537.36'
    )
