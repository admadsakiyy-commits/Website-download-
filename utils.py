#!/usr/bin/env python3
# Auto-split from aicmd.py (Website Downloader Bot v17.0)


# ══════════════════════════════════════════════════
# 🗑️  AUTO-DELETE — Expired download files cleaner
# ══════════════════════════════════════════════════

async def auto_delete_loop():
    """Background task — ၂၄ နာရီ (FILE_EXPIRY_HOURS) ကြာတဲ့ ZIP files auto-delete"""
    while True:
        try:
            now     = time.time()
            deleted = 0
            freed   = 0.0
            for folder in [DOWNLOAD_DIR, RESUME_DIR, APP_ANALYZE_DIR]:
                for root, dirs, files in os.walk(folder):
                    for fname in files:
                        fpath = os.path.join(root, fname)
                        try:
                            age_hours = (now - os.path.getmtime(fpath)) / 3600
                            if age_hours >= FILE_EXPIRY_HOURS:
                                size = os.path.getsize(fpath) / 1024 / 1024
                                os.remove(fpath)
                                deleted += 1
                                freed   += size
                        except Exception:
                            pass
            if deleted:
                logger.info(
                    "Auto-delete: %d files | %.1f MB freed (>%dh old)",
                    deleted, freed, FILE_EXPIRY_HOURS
                )
        except Exception as e:
            logger.warning("Auto-delete loop error: %s", e)
        # ၁ နာရီတစ်ကြိမ် check
        await asyncio.sleep(3600)


# ══════════════════════════════════════════════════
# 📋  QUEUE SYSTEM — Download request queue
# ══════════════════════════════════════════════════

async def queue_worker():
    """Background worker — queue ထဲက download request တွေ တစ်ခုစီ run"""
    global _dl_queue
    while True:
        try:
            task = await _dl_queue.get()
            update, context, url, full_site, use_js, resume_mode, uid = task
            # Remove from position tracker
            _queue_pos.pop(uid, None)
            try:
                await _run_download(update, context, url, full_site, use_js, resume_mode)
            except Exception as e:
                logger.error("Queue worker download error: %s", e)
            finally:
                _dl_queue.task_done()
        except Exception as e:
            logger.error("Queue worker error: %s", e)
            await asyncio.sleep(1)


async def enqueue_download(
    update: Update, context: ContextTypes.DEFAULT_TYPE,
    url: str, full_site: bool, use_js: bool, resume_mode: bool = False
):
    """Download request ကို queue ထဲ ထည့်သည်"""
    global _dl_queue
    uid = update.effective_user.id

    if _dl_queue.qsize() >= QUEUE_MAX:
        await update.effective_message.reply_text(
            f"⚠️ Queue ပြည့်နေပါတယ် (`{QUEUE_MAX}` max)\n"
            "ခဏနေပြီးမှ ထပ်ကြိုးစားပါ",
            parse_mode='Markdown'
        )
        return

    await _dl_queue.put((update, context, url, full_site, use_js, resume_mode, uid))
    pos = _dl_queue.qsize()
    _queue_pos[uid] = pos

    if pos > 1:
        await update.effective_message.reply_text(
            f"📋 *Queue ထဲ ထည့်ပြီးပါပြီ*\n"
            f"📍 Position: `{pos}`\n"
            f"⏳ Download ရောက်လာသည့်အခါ အလိုအလျောက် စမည်",
            parse_mode='Markdown'
        )


# ══════════════════════════════════════════════════
# 📦  DATABASE  (with async lock for race condition)
# ══════════════════════════════════════════════════

def _load_db_sync() -> dict:
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "users": {},
        "settings": {
            "global_daily_limit": DAILY_LIMIT,
            "max_pages": MAX_PAGES,
            "max_assets": MAX_ASSETS,
            "bot_enabled": True
        }
    }

def _save_db_sync(db: dict):
    # Atomic write — temp file → rename
    tmp = DB_FILE + ".tmp"
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DB_FILE)  # atomic on most OS

async def db_read() -> dict:
    """Thread-safe DB read (non-blocking)"""
    loop = asyncio.get_event_loop()
    async with db_lock:
        return await loop.run_in_executor(None, _load_db_sync)

async def db_write(db: dict):
    """Thread-safe DB write (non-blocking)"""
    loop = asyncio.get_event_loop()
    async with db_lock:
        await loop.run_in_executor(None, _save_db_sync, db)

async def db_update(func):
    """
    Thread-safe atomic DB update (non-blocking)
    Usage: await db_update(lambda db: db["users"][uid].update(...))
    """
    loop = asyncio.get_event_loop()
    async with db_lock:
        db = await loop.run_in_executor(None, _load_db_sync)
        func(db)
        await loop.run_in_executor(None, _save_db_sync, db)
        return db

def get_user(db: dict, user_id: int, name: str = "") -> dict:
    uid = str(user_id)
    if uid not in db["users"]:
        db["users"][uid] = {
            "name": name, "banned": False,
            "daily_limit": None, "count_today": 0,
            "last_date": "", "total_downloads": 0,
            "downloads": []
        }
    if name:
        db["users"][uid]["name"] = name
    return db["users"][uid]

def reset_daily(user: dict):
    today = str(date.today())
    if user["last_date"] != today:
        user["count_today"] = 0
        user["last_date"] = today

def get_limit(db: dict, user: dict) -> int:
    return user["daily_limit"] if user["daily_limit"] is not None \
           else db["settings"]["global_daily_limit"]

def can_download(db: dict, user: dict) -> bool:
    reset_daily(user)
    lim = get_limit(db, user)
    return lim == 0 or user["count_today"] < lim

def log_download(user: dict, url: str, size_mb: float, status: str):
    user["downloads"].append({
        "url": sanitize_log_url(url),       # ← sanitized before storing
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "size_mb": round(size_mb, 2),
        "status": status
    })
    if len(user["downloads"]) > 100:
        user["downloads"] = user["downloads"][-100:]
    user["count_today"] += 1
    user["total_downloads"] += 1


# ══════════════════════════════════════════════════
# 💾  RESUME STATE  (with HMAC integrity)
# ══════════════════════════════════════════════════

def _state_sig(state: dict) -> str:
    data = json.dumps({k: v for k, v in state.items() if k != "_sig"}, sort_keys=True)
    return hmac.HMAC(SECRET_KEY.encode(), data.encode(), hashlib.sha256).hexdigest()

def _resume_path(url: str) -> str:
    return os.path.join(RESUME_DIR, hashlib.md5(url.encode()).hexdigest()[:12] + ".json")

def load_resume(url: str) -> dict:
    path = _resume_path(url)
    empty = {"visited": [], "downloaded": [], "assets": [], "stats": {}}
    if not os.path.exists(path):
        return empty
    try:
        with open(path) as f:
            state = json.load(f)
        sig = state.pop("_sig", "")
        if not hmac.compare_digest(_state_sig(state), sig):
            logger.warning("Resume state integrity check FAILED — ignoring")
            os.remove(path)
            return empty
        return state
    except Exception:
        return empty

def save_resume(url: str, state: dict):
    to_save = dict(state)
    to_save["_sig"] = _state_sig(state)
    tmp = _resume_path(url) + ".tmp"
    with open(tmp, 'w') as f:
        json.dump(to_save, f)
    os.replace(tmp, _resume_path(url))

def clear_resume(url: str):
    p = _resume_path(url)
    if os.path.exists(p):
        os.remove(p)


# ══════════════════════════════════════════════════
# 📊  PROGRESS BAR (Upgraded for Telegram)
# ══════════════════════════════════════════════════

def pbar(done: int, total: int, width: int = 18) -> str:
    """Telegram တွင် ပိုမိုသပ်ရပ်ချောမွေ့စွာ ပြသပေးမည့် Progress Bar"""
    if total <= 0:
        return "│" + " " * width + "│   0%"
    
    pct = min(max(done / total, 0.0), 1.0)
    fill_exact = pct * width
    full_blocks = int(fill_exact)
    remainder = fill_exact - full_blocks

    partials = [" ", "▏", "▎", "▍", "▌", "▋", "▊", "▉"]
    
    bar = "█" * full_blocks
    if full_blocks < width:
        bar += partials[int(remainder * len(partials))]
        bar += " " * (width - full_blocks - 1)

    pct_str = f"{int(pct * 100):>3}%"
    return f"│{bar}│ {pct_str}"

# ══════════════════════════════════════════════════
# 🌐  JS RENDERER  (Puppeteer via subprocess)
# ══════════════════════════════════════════════════

def fetch_with_puppeteer(url: str) -> str | None:
    """
    SECURITY: URL ကို sanitize + validate ပြီးမှသာ subprocess pass
    shell=False (default) ဖြစ်တဲ့အတွက် shell injection မဖြစ်နိုင်
    """
    if not PUPPETEER_OK:
        return None

    # ── Subprocess injection fix ──────────────────
    safe, reason = is_safe_url(url)
    if not safe:
        logger.warning(f"Puppeteer blocked unsafe URL: {reason}")
        return None

    # Strict URL chars whitelist (extra layer)
    if not re.match(r'^https?://[a-zA-Z0-9\-._~:/?#\[\]@!$&\'()*+,;=%]+$', url):
        logger.warning("Puppeteer blocked URL with invalid characters")
        return None

    try:
        result = subprocess.run(
            ["node", JS_RENDER, url],  # list → no shell injection possible
            capture_output=True,
            timeout=45,
            text=True,
            shell=False                # explicit: False
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
        logger.warning(f"Puppeteer stderr: {result.stderr[:100]}")
        return None
    except subprocess.TimeoutExpired:
        log_warn(url, "puppeteer timeout")
        return None
    except Exception as e:
        logger.warning(f"Puppeteer exception: {type(e).__name__}")
        return None

def fetch_page(url: str, use_js: bool = False) -> tuple:
    """Returns: (html | None, js_used: bool)"""
    if use_js:
        html = fetch_with_puppeteer(url)
        if html:
            return html, True
        log_info(f"JS fallback to requests: {sanitize_log_url(url)}")

    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        ct = resp.headers.get('Content-Type', '')
        if 'text/html' not in ct:
            return None, False
        return resp.text, False
    except Exception as e:
        log_warn(url, f"fetch error: {type(e).__name__}")
        return None, False

