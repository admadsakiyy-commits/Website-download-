#!/usr/bin/env python3
# Auto-split from aicmd.py (Website Downloader Bot v17.0)

import asyncio
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)
from telegram.error import TimedOut, NetworkError
from telegram.request import HTTPXRequest

# ── Config imports ─────────────────────────────────
from config import (
    BOT_TOKEN, MAX_WORKERS, RATE_LIMIT_SEC,
    QUEUE_MAX, FILE_EXPIRY_HOURS, PUPPETEER_OK
)

# ── Utils imports ──────────────────────────────────
from utils import queue_worker, auto_delete_loop, logger

# ── Handler imports ────────────────────────────────
from handlers import (
    cmd_start, cmd_help, cmd_download, cmd_fullsite,
    cmd_jsdownload, cmd_jsfullsite, cmd_resume, cmd_cancel,
    cmd_status, cmd_history,
    cmd_vuln, cmd_api, cmd_tech, cmd_extract,
    cmd_monitor, cmd_bypass403, cmd_subdomains, cmd_fuzz,
    cmd_ai,
    cmd_setforcejoin, cmd_appassets, cmd_antibot,
    cmd_smartfuzz, cmd_jwtattack,
    cmd_mystats,
    cmd_admin, cmd_ban, cmd_unban, cmd_setlimit,
    cmd_userinfo, cmd_broadcast, cmd_allusers,
    cmd_setpages, cmd_setassets,
    force_join_callback, cancel_dl_callback,
    appassets_cat_callback, admin_callback,
    handle_app_upload, error_handler, monitor_loop
)


def main():
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("═"*55)
        print("❌  .env file ထဲ TOKEN ထည့်ဖို့ မမေ့ပါနဲ့")
        print("   BOT_TOKEN=your_token_here")
        print("═"*55)
        return

    # ── Build app with extended timeouts for Termux ───
    request = HTTPXRequest(
        connection_pool_size = 8,
        connect_timeout      = 30.0,
        read_timeout         = 30.0,
        write_timeout        = 30.0,
        pool_timeout         = 30.0,
    )
    app = Application.builder().token(BOT_TOKEN).request(request).build()

    # ── Init asyncio primitives ───────────────────────
    import utils
    utils.download_semaphore = asyncio.Semaphore(MAX_WORKERS)
    utils.db_lock            = asyncio.Lock()
    utils._dl_queue          = asyncio.Queue(maxsize=QUEUE_MAX)

    # ── Command handlers ──────────────────────────────
    app.add_handler(CommandHandler("start",       cmd_start))
    app.add_handler(CommandHandler("help",        cmd_help))
    app.add_handler(CommandHandler("download",    cmd_download))
    app.add_handler(CommandHandler("fullsite",    cmd_fullsite))
    app.add_handler(CommandHandler("jsdownload",  cmd_jsdownload))
    app.add_handler(CommandHandler("jsfullsite",  cmd_jsfullsite))
    app.add_handler(CommandHandler("resume",      cmd_resume))
    app.add_handler(CommandHandler("cancel",      cmd_cancel))
    app.add_handler(CommandHandler("status",      cmd_status))
    app.add_handler(CommandHandler("history",     cmd_history))
    app.add_handler(CommandHandler("vuln",        cmd_vuln))
    app.add_handler(CommandHandler("api",         cmd_api))
    app.add_handler(CommandHandler("tech",        cmd_tech))
    app.add_handler(CommandHandler("extract",     cmd_extract))
    app.add_handler(CommandHandler("monitor",     cmd_monitor))
    app.add_handler(CommandHandler("bypass403",   cmd_bypass403))
    app.add_handler(CommandHandler("subdomains",  cmd_subdomains))
    app.add_handler(CommandHandler("fuzz",        cmd_fuzz))
    app.add_handler(CommandHandler("ai",          cmd_ai))
    app.add_handler(CommandHandler("setforcejoin",cmd_setforcejoin))
    app.add_handler(CommandHandler("appassets",   cmd_appassets))
    app.add_handler(CommandHandler("antibot",     cmd_antibot))
    app.add_handler(CommandHandler("smartfuzz",   cmd_smartfuzz))
    app.add_handler(CommandHandler("jwtattack",   cmd_jwtattack))
    app.add_handler(CommandHandler("mystats",     cmd_mystats))
    app.add_handler(CommandHandler("admin",       cmd_admin))
    app.add_handler(CommandHandler("ban",         cmd_ban))
    app.add_handler(CommandHandler("unban",       cmd_unban))
    app.add_handler(CommandHandler("setlimit",    cmd_setlimit))
    app.add_handler(CommandHandler("userinfo",    cmd_userinfo))
    app.add_handler(CommandHandler("broadcast",   cmd_broadcast))
    app.add_handler(CommandHandler("allusers",    cmd_allusers))
    app.add_handler(CommandHandler("setpages",    cmd_setpages))
    app.add_handler(CommandHandler("setassets",   cmd_setassets))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_app_upload))
    app.add_handler(CallbackQueryHandler(force_join_callback,    pattern="^fj_check$"))
    app.add_handler(CallbackQueryHandler(cancel_dl_callback,     pattern="^cancel_dl_"))
    app.add_handler(CallbackQueryHandler(appassets_cat_callback, pattern="^apa_"))
    app.add_handler(CallbackQueryHandler(admin_callback,         pattern="^adm_"))
    app.add_error_handler(error_handler)

    print("╔══════════════════════════════════════╗")
    print("║  Website Downloader Bot v17.0  ✅    ║")
    print(f"║  Rate Limiting: ✅ ({RATE_LIMIT_SEC}s cooldown)    ║")
    print(f"║  Queue: ✅ (max {QUEUE_MAX})                ║")
    print(f"║  Auto-Delete: ✅ ({FILE_EXPIRY_HOURS}h expiry)        ║")
    print(f"║  JS Puppeteer: {'✅' if PUPPETEER_OK else '❌ (npm install puppeteer)'}         ║")
    print("╚══════════════════════════════════════╝")

    MAX_RETRIES = 10
    RETRY_DELAY = 10

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info("Bot starting... (attempt %d/%d)", attempt, MAX_RETRIES)

            async def _start_background(application):
                import handlers
                handlers._monitor_app_ref = application
                asyncio.create_task(queue_worker())
                asyncio.create_task(auto_delete_loop())
                asyncio.create_task(monitor_loop())
                logger.info("Background tasks started")

            app.post_init = _start_background
            app.run_polling(
                allowed_updates      = Update.ALL_TYPES,
                drop_pending_updates = True,
                timeout              = 20,
                poll_interval        = 0.5,
            )
            break
        except TimedOut as e:
            logger.warning("TimedOut (attempt %d): %s", attempt, e)
            if attempt < MAX_RETRIES:
                print(f"⚠️  Timeout — {RETRY_DELAY}s နောက်မှ retry ({attempt}/{MAX_RETRIES})...")
                import time as _t; _t.sleep(RETRY_DELAY)
            else:
                print("❌ Max retries ပြည့်ပါပြီ — Network စစ်ပါ")
        except NetworkError as e:
            logger.warning("NetworkError (attempt %d): %s", attempt, e)
            if attempt < MAX_RETRIES:
                print(f"⚠️  Network error — {RETRY_DELAY}s နောက်မှ retry ({attempt}/{MAX_RETRIES})...")
                import time as _t; _t.sleep(RETRY_DELAY)
            else:
                print("❌ Max retries ပြည့်ပါပြီ — Network စစ်ပါ")
        except KeyboardInterrupt:
            print("\n👋 Bot stopped.")
            break

if __name__ == '__main__':
    main()
