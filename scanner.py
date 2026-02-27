#!/usr/bin/env python3
# Auto-split from aicmd.py (Website Downloader Bot v17.0)
async def cmd_vuln(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/vuln <url> — Passive vuln scanner with CF-aware subdomain discovery."""
    if not context.args:
        await update.effective_message.reply_text(
            "🛡️ *Vulnerability Scanner v4*\n\n"
            "Usage: `/vuln <url>`\n\n"
            "Features:\n"
            "• 📡 Subdomain discovery (DNS verified)\n"
            "• ☁️ Cloudflare detection + slow-mode\n"
            "• 🔍 Catch-all false-positive filter\n"
            "• 🔑 Config / credential leaks\n"
            "• 📁 Git / backup / DB dumps\n"
            "• 🔐 Admin panel detection\n"
            "• 🔗 Full clickable URLs\n\n"
            "_Passive only — no exploitation_",
            parse_mode='Markdown'
        )
        return

    url = context.args[0]
    if not url.startswith('http'):
        url = 'https://' + url

    uid = update.effective_user.id
    allowed, wait_sec = check_rate_limit(uid)
    if not allowed:
        await update.effective_message.reply_text(
            f"⏱️ `{wait_sec}` seconds စောင့်ပါ",
            parse_mode='Markdown'); return

    safe_ok, reason = is_safe_url(url)
    if not safe_ok:
        await update.effective_message.reply_text(
            f"🚫 `{reason}`", parse_mode='Markdown'); return

    domain = urlparse(url).netloc
    msg = await update.effective_message.reply_text(
        f"🛡️ *Vuln Scan v4*\n🌐 `{domain}`\n\n"
        f"• Baseline & catch-all detection\n"
        f"• Subdomain discovery\n"
        f"• Path scanning\n\n_ခဏစောင့်ပါ..._",
        parse_mode='Markdown'
    )

    # ── AI: Targeted extra paths generate ────────
    ai_extra = []
    if GEMINI_AVAILABLE:
        try:
            await safe_edit(msg,
                f"🛡️ *Vuln Scan v4*\n🌐 `{domain}`\n\n"
                f"🤖 AI: site-specific paths ရှာနေပါတယ်...",
                parse_mode='Markdown'
            )
            ai_extra = await _ai_vuln_paths(url, domain)
            if ai_extra:
                await safe_edit(msg,
                    f"🛡️ *Vuln Scan v4*\n🌐 `{domain}`\n\n"
                    f"🤖 AI: `{len(ai_extra)}` extra paths ရပြီ\n"
                    f"🔍 Scanning...",
                    parse_mode='Markdown'
                )
        except Exception as e:
            logger.warning("AI vuln paths error: %s", e)

    progress_q: list = []

    async def _prog_loop():
        while True:
            await asyncio.sleep(3)
            if progress_q:
                txt = progress_q[-1]; progress_q.clear()
                try:
                    await msg.edit_text(
                        f"🛡️ *Scanning `{domain}`*\n\n{txt}",
                        parse_mode='Markdown')
                except Exception: pass

    prog = asyncio.create_task(_prog_loop())
    try:
        results = await asyncio.to_thread(_vuln_scan_sync, url, progress_q, ai_extra)
    except Exception as e:
        prog.cancel()
        await msg.edit_text(
            f"❌ Scan error: `{type(e).__name__}: {str(e)[:80]}`",
            parse_mode='Markdown'); return
    finally:
        prog.cancel()

    report = _format_vuln_report(results)
    try:
        if len(report) <= 4000:
            await msg.edit_text(report, parse_mode='Markdown')
        else:
            await msg.edit_text(report[:4000] + "\n_...continued_", parse_mode='Markdown')
            await update.effective_message.reply_text(report[4000:], parse_mode='Markdown')
    except Exception:
        await update.effective_message.reply_text(report[:4000], parse_mode='Markdown')


# ══════════════════════════════════════════════════
# 🔌  /api — API ENDPOINT DISCOVERY COMMAND
# ══════════════════════════════════════════════════

async def cmd_api(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/api <url> — Discover API endpoints, RSS feeds, hidden paths"""
    uid = update.effective_user.id
    if not context.args:
        await update.effective_message.reply_text(
            "📌 *Usage:* `/api https://example.com`\n\n"
            "🔍 *Discovery Method 4 ခု:*\n"
            "① HTML source mining _(data-attrs, inline JS)_\n"
            "② JS bundle mining _(fetch/axios/url patterns)_\n"
            "③ robots.txt / sitemap scan\n"
            f"④ `{len(ALL_API_PATHS)}` known paths brute-force\n\n"
            "🔌 *ရှာပေးသောအမျိုးအစားများ:*\n"
            "• REST API (v1/v2/v3)\n"
            "• GraphQL endpoints\n"
            "• WordPress / WooCommerce / Shopify\n"
            "• Auth (JWT, OAuth, Sanctum)\n"
            "• Admin / Dashboard APIs\n"
            "• Mobile / SaaS / Fintech APIs\n"
            "• Swagger / OpenAPI docs\n"
            "• RSS/Atom feeds\n"
            "• CORS detection\n\n"
            "📦 *Result ကို JSON file နဲ့ download ပေးမယ်*",
            parse_mode='Markdown'
        )
        return

    uid = update.effective_user.id
    allowed, wait = check_rate_limit(uid)
    if not allowed:
        await update.effective_message.reply_text("`%ds` စောင့်ပါ" % wait, parse_mode="Markdown")
        return

    url = context.args[0].strip()
    if not url.startswith('http'):
        url = 'https://' + url

    safe_ok, reason = is_safe_url(url)
    if not safe_ok:
        await update.effective_message.reply_text(f"🚫 `{reason}`", parse_mode='Markdown')
        return

    domain = urlparse(url).netloc
    msg    = await update.effective_message.reply_text(
        f"🔌 *API Discovery — `{domain}`*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🔍 Phase 1: HTML source mining...\n"
        f"📦 Phase 2: JS bundle mining...\n"
        f"🤖 Phase 3: robots.txt scan...\n"
        f"🔌 Phase 4: `{len(ALL_API_PATHS)}` paths brute-force...\n\n"
        f"⏳ ခဏစောင့်ပါ...",
        parse_mode='Markdown'
    )

    progress_q: list = []

    async def _prog_loop():
        while True:
            await asyncio.sleep(4)
            if progress_q:
                txt = progress_q[-1]; progress_q.clear()
                try:
                    await msg.edit_text(
                        f"🔌 *Scanning `{domain}`*\n\n{txt}",
                        parse_mode='Markdown')
                except Exception: pass

    prog = asyncio.create_task(_prog_loop())
    try:
        found = await asyncio.to_thread(
            discover_api_endpoints, url, lambda t: progress_q.append(t)
        )
    except Exception as e:
        prog.cancel()
        await msg.edit_text(f"❌ Error: `{e}`", parse_mode='Markdown')
        return
    finally:
        prog.cancel()

    result    = found   # found is now a dict
    endpoints = result.get("found", [])
    js_mined  = result.get("js_mined", [])
    html_mined= result.get("html_mined", [])
    robots    = result.get("robots", [])
    stats     = result.get("stats", {})

    # ── Summary message ───────────────────────────
    json_apis = [e for e in endpoints if e["type"] in ("JSON_API", "GRAPHQL")]
    xml_feeds = [e for e in endpoints if e["type"] == "XML/RSS"]
    api_docs  = [e for e in endpoints if e["type"] == "API_DOCS"]
    protected = [e for e in endpoints if e["type"] == "PROTECTED"]
    others    = [e for e in endpoints if e["type"] == "OTHER"]
    cors_list = [e for e in endpoints if e.get("cors")]

    all_mined = list(set(js_mined + html_mined + robots))

    if not endpoints and not all_mined:
        await msg.edit_text(
            f"🔌 *API Discovery — `{domain}`*\n\n"
            f"📭 API endpoints မတွေ့ပါ\n"
            f"_(protected or non-standard paths ဖြစ်နိုင်)_\n\n"
            f"🔍 Probed: `{stats.get('total_probed',0)}` paths",
            parse_mode='Markdown'
        )
        return

    report_lines = [
        f"🔌 *API Discovery — `{domain}`*",
        f"━━━━━━━━━━━━━━━━━━━━",
        f"📊 Endpoints: `{len(endpoints)}` | 🔍 Probed: `{stats.get('total_probed',0)}`",
        f"📦 JS mined: `{stats.get('js_urls_found',0)}` | 🌐 HTML mined: `{stats.get('html_urls_found',0)}`",
        "",
    ]

    if json_apis:
        report_lines.append(f"*✅ JSON / GraphQL APIs ({len(json_apis)}):*")
        for e in json_apis[:20]:
            path = urlparse(e["url"]).path or e["url"]
            tag  = " 〔GraphQL〕" if e["type"] == "GRAPHQL" else ""
            cors = " ✦CORS" if e.get("cors") else ""
            prev = e.get("preview","")[:60].replace("\n"," ")
            report_lines.append(f"  🟢 `{path}`{tag}{cors}")
            if prev: report_lines.append(f"     _{prev}_")
        report_lines.append("")

    if xml_feeds:
        report_lines.append(f"*📰 RSS / XML Feeds ({len(xml_feeds)}):*")
        for e in xml_feeds[:10]:
            path = urlparse(e["url"]).path or e["url"]
            report_lines.append(f"  📡 `{path}`")
        report_lines.append("")

    if api_docs:
        report_lines.append(f"*📖 API Docs / Swagger ({len(api_docs)}):*")
        for e in api_docs[:5]:
            path = urlparse(e["url"]).path or e["url"]
            report_lines.append(f"  📘 `{path}`")
        report_lines.append("")

    if protected:
        report_lines.append(f"*🔒 Protected — Exists ({len(protected)}):*")
        for e in protected[:10]:
            path = urlparse(e["url"]).path or e["url"]
            note = f" [{e.get('note',e['status'])}]"
            cors = " ✦CORS" if e.get("cors") else ""
            report_lines.append(f"  🔐 `{path}`{note}{cors}")
        report_lines.append("")

    if all_mined:
        unique_mined = sorted(set(
            urlparse(u).path for u in all_mined if urlparse(u).path
        ))[:20]
        report_lines.append(f"*🕵️ Mined from JS/HTML ({len(all_mined)} total):*")
        for p in unique_mined:
            report_lines.append(f"  🔎 `{p}`")
        report_lines.append("")

    if others:
        report_lines.append(f"*📄 Other ({len(others)}):*")
        for e in others[:5]:
            path = urlparse(e["url"]).path or e["url"]
            report_lines.append(f"  📋 `{path}`")
        report_lines.append("")

    if cors_list:
        report_lines.append(f"*🌍 CORS Enabled ({len(cors_list)}):*")
        for e in cors_list[:5]:
            path = urlparse(e["url"]).path
            report_lines.append(f"  🌐 `{path}` → `{e['cors']}`")
        report_lines.append("")

    report_lines.append("⚠️ _Passive scan only — no exploitation_")

    report_text = "\n".join(report_lines)

    # ── Send text report ──────────────────────────
    try:
        if len(report_text) <= 4000:
            await msg.edit_text(report_text, parse_mode='Markdown')
        else:
            await msg.edit_text(report_text[:4000], parse_mode='Markdown')
            await update.effective_message.reply_text(
                report_text[4000:8000], parse_mode='Markdown')
    except Exception:
        await update.effective_message.reply_text(
            report_text[:4000], parse_mode='Markdown')

    # ── Export full JSON report + send as file ────
    if endpoints or all_mined:
        try:
            safe_domain = re.sub(r'[^\w\-]', '_', domain)
            ts          = datetime.now().strftime("%Y%m%d_%H%M%S")
            json_path   = os.path.join(DOWNLOAD_DIR, f"api_{safe_domain}_{ts}.json")

            export_data = {
                "domain":     domain,
                "scanned_at": datetime.now().isoformat(),
                "stats":      stats,
                "endpoints": [{
                    "url":     e["url"],
                    "type":    e["type"],
                    "status":  e["status"],
                    "cors":    e.get("cors"),
                    "preview": e.get("preview","")[:200],
                    "size_b":  e.get("size_b",0),
                } for e in endpoints],
                "js_mined":   list(set(js_mined)),
                "html_mined": list(set(html_mined)),
                "robots":     robots,
            }

            with open(json_path, 'w', encoding='utf-8') as jf:
                json.dump(export_data, jf, ensure_ascii=False, indent=2)

            cap = (
                f"📦 *API Report — `{domain}`*\n"
                f"✅ `{len(endpoints)}` endpoints | 🕵️ `{len(all_mined)}` mined\n"
                f"🗓 {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            )
            with open(json_path, 'rb') as jf:
                await context.bot.send_document(
                    chat_id=update.effective_chat.id,
                    document=jf,
                    filename=f"api_{safe_domain}_{ts}.json",
                    caption=cap,
                    parse_mode='Markdown'
                )
            os.remove(json_path)
        except Exception as e:
            logger.warning("API JSON export error: %s", e)




def download_website(
    base_url: str,
    full_site: bool,
    use_js: bool,
    max_pages: int,
    max_assets: int,
    progress_cb=None,
    resume: bool = False,
    cancel_check=None,          # callable() → True ဆိုရင် cancel လုပ်မည်
    ai_seed_paths: list = None, # Gemini-generated extra paths to crawl
) -> tuple:

    domain     = urlparse(base_url).netloc
    safe       = re.sub(r'[^\w\-]','_', domain)
    domain_dir = os.path.join(DOWNLOAD_DIR, safe)
    os.makedirs(domain_dir, exist_ok=True)

    state       = load_resume(base_url) if resume else {"visited":[],"downloaded":[],"assets":[],"stats":{}}
    visited     = set(state["visited"])
    dl_done     = set(state["downloaded"])
    known_assets= set(state["assets"])
    stats = state.get("stats") or {'pages':0,'assets':0,'failed':0,'size_kb':0}

    session = requests.Session()
    session.headers.update(_get_headers())

    # ── Attach proxy to session if available ──────

    # ── Phase 0: Sitemap discovery ───────────────
    queue: list = [base_url]   # ← FIX: initialize before sitemap section
    if full_site and not resume:
        if progress_cb: progress_cb("🗺️ Sitemap ရှာနေပါတယ်...")
        sitemap_urls = fetch_sitemap(base_url)
        if sitemap_urls:
            stats['sitemap_urls'] = len(sitemap_urls)
            if progress_cb:
                progress_cb("🗺️ Sitemap: `%d` URLs တွေ့ပြီ" % len(sitemap_urls))
            for u in list(sitemap_urls)[:max_pages]:
                if u not in visited and u not in queue:
                    queue.append(u)

    # ── Phase 0.5: AI-generated hidden paths ─────
    if ai_seed_paths and not resume:
        base_root = f"{urlparse(base_url).scheme}://{urlparse(base_url).netloc}"
        ai_added  = 0
        for p in ai_seed_paths:
            full_p = base_root + p
            safe_ok2, _ = is_safe_url(full_p)
            if safe_ok2 and full_p not in visited and full_p not in queue:
                queue.append(full_p)
                ai_added += 1
        if ai_added and progress_cb:
            progress_cb(f"🤖 AI paths `{ai_added}` ခု queue ထဲ ထပ်ထည့်ပြီ")

    # ── Phase 1: Pages ──────────────────────────
    queue = list(dict.fromkeys(queue))
    queue = [u for u in queue if u not in visited]

    while queue and len(visited) < max_pages:
        # ── Cancel check (/cancel) ──────────────────
        if cancel_check and cancel_check():
            if progress_cb: progress_cb("🛑 Cancel လုပ်သောကြောင့် ရပ်တန့်နေပါတယ်...")
            return [], "cancelled", stats, 0.0

        url = queue.pop(0)
        if url in visited: continue

        # SSRF check per link
        safe_ok, reason = is_safe_url(url)
        if not safe_ok:
            log_warn(url, f"SSRF blocked: {reason}")
            stats['failed'] += 1
            visited.add(url)
            continue

        visited.add(url)
        html, js_used = fetch_page(url, use_js)
        if html is None:
            stats['failed'] += 1
            continue

        local = safe_local_path(domain_dir, url)
        try:
            with open(local,'w',encoding='utf-8',errors='replace') as f:
                f.write(html)
            stats['pages'] += 1
        except Exception:
            stats['failed'] += 1
            continue

        known_assets |= extract_assets(html, url)
        if full_site:
            for link in get_internal_links(html, url):
                if link not in visited:
                    queue.append(link)

        if stats['pages'] % 5 == 0:
            save_resume(base_url, {"visited":list(visited),"downloaded":list(dl_done),
                                   "assets":list(known_assets),"stats":stats})
        if progress_cb:
            bar = pbar(stats['pages'], max(len(visited), 1))
            progress_cb(
                f"📄 *Pages*\n`{bar}`\n"
                f"`{stats['pages']}` pages | `{len(known_assets)}` assets"
                + (" ⚡JS" if js_used else "")
            )

    # ── Phase 2: Assets ─────────────────────────
    asset_list   = [a for a in list(known_assets)[:max_assets] if a not in dl_done]
    total_assets = len(asset_list) + len(dl_done)
    extra_css    = set()
    max_bytes    = MAX_ASSET_MB * 1024 * 1024

    for i, asset_url in enumerate(asset_list):
        # ── Cancel check (/cancel) ──────────────────
        if cancel_check and cancel_check():
            if progress_cb: progress_cb("🛑 Cancel — assets ရပ်တန့်နေပါတယ်...")
            return [], "cancelled", stats, 0.0

        dl_done.add(asset_url)

        # SSRF check per asset
        safe_ok, reason = is_safe_url(asset_url)
        if not safe_ok:
            log_warn(asset_url, f"Asset SSRF blocked: {reason}")
            stats['failed'] += 1
            continue

        try:
            resp = session.get(asset_url, timeout=TIMEOUT, stream=True)
            resp.raise_for_status()

            # ── File size limit (DoS prevention) ──
            cl = resp.headers.get('Content-Length')
            if cl and int(cl) > max_bytes:
                log_warn(asset_url, f"Asset too large: {int(cl)//1024//1024}MB — skipped")
                stats['failed'] += 1
                continue

            content      = b''
            size_exceeded = False
            cancelled_mid = False
            for chunk in resp.iter_content(8192):
                if cancel_check and cancel_check():   # ← ချက်ချင်း cancel
                    cancelled_mid = True
                    break
                content += chunk
                if len(content) > max_bytes:
                    size_exceeded = True
                    break
            if cancelled_mid:
                return [], "cancelled", stats, 0.0
            if size_exceeded:
                log_warn(asset_url, "Asset size limit exceeded mid-stream — skipped")
                stats['failed'] += 1
                continue

            local = safe_local_path(domain_dir, asset_url)
            with open(local,'wb') as f: f.write(content)
            stats['assets'] += 1
            stats['size_kb'] += len(content)/1024

            ct = resp.headers.get('Content-Type','')
            if 'css' in ct or asset_url.lower().endswith('.css'):
                extra_css |= extract_css_assets(content.decode('utf-8','replace'), asset_url)
            # ── Mine JS bundles for media URLs ────
            if 'javascript' in ct or asset_url.lower().endswith('.js'):
                js_media = extract_media_from_js(content.decode('utf-8','replace'), base_url)
                known_assets |= js_media

        except Exception as e:
            stats['failed'] += 1

        if i % 30 == 0:
            save_resume(base_url, {"visited":list(visited),"downloaded":list(dl_done),
                                   "assets":list(known_assets),"stats":stats})
        if progress_cb and i % 10 == 0:
            bar = pbar(len(dl_done), total_assets)
            progress_cb(
                f"📦 *Assets*\n`{bar}`\n"
                f"`{stats['assets']}` done | `{stats['size_kb']/1024:.1f}` MB"
            )

    # ── Phase 3: CSS nested assets ──────────────
    for asset_url in list(extra_css - dl_done)[:200]:
        if cancel_check and cancel_check():
            break   # ZIP ဆက်လုပ်ပေမဲ့ CSS assets ကို stop
        safe_ok, _ = is_safe_url(asset_url)
        if not safe_ok: continue
        try:
            resp    = session.get(asset_url, timeout=TIMEOUT, stream=True)
            resp.raise_for_status()
            content = b''.join(resp.iter_content(8192))
            if len(content) > max_bytes: continue
            local   = safe_local_path(domain_dir, asset_url)
            with open(local,'wb') as f: f.write(content)
            stats['assets']  += 1
            stats['size_kb'] += len(content)/1024
        except Exception:
            stats['failed'] += 1

    # ── Phase 4: ZIP ─────────────────────────────
    if progress_cb: progress_cb("🗜️ ZIP ထုပ်နေပါတယ်...")

    zip_path = os.path.join(DOWNLOAD_DIR, f"{safe}.zip")
    with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED) as zf:
        for root,dirs,files in os.walk(domain_dir):
            for file in files:
                fp = os.path.join(root,file)
                zf.write(fp, os.path.relpath(fp, DOWNLOAD_DIR))

    shutil.rmtree(domain_dir, ignore_errors=True)
    clear_resume(base_url)

    size_mb = os.path.getsize(zip_path)/1024/1024

    if needs_split(zip_path):
        if progress_cb: progress_cb(f"✂️ {size_mb:.1f}MB split လုပ်နေပါတယ်...")
        parts = split_zip(zip_path)
        os.remove(zip_path)
        return parts, None, stats, size_mb
    return [zip_path], None, stats, size_mb


# ══════════════════════════════════════════════════
# 🔬  FEATURE 1 — /tech  Tech Stack Fingerprinter
# ══════════════════════════════════════════════════

_TECH_SIGNATURES = {
    # CMS
    "WordPress":        [r'wp-content/', r'wp-includes/', r'wordpress'],
    "Drupal":           [r'Drupal\.settings', r'/sites/default/files/'],
    "Joomla":           [r'/media/joomla_', r'Joomla!'],
    "Ghost CMS":        [r'ghost\.io', r'/ghost/api/'],
    "Shopify":          [r'cdn\.shopify\.com', r'Shopify\.theme'],
    # JS Frameworks
    "Next.js":          [r'__NEXT_DATA__', r'/_next/static/'],
    "Nuxt.js":          [r'__NUXT__', r'/_nuxt/'],
    "React":            [r'__reactFiber', r'react-dom\.production'],
    "Vue.js":           [r'__vue__', r'data-v-[a-f0-9]+'],
    "Angular":          [r'ng-version=', r'angular\.min\.js'],
    "Svelte":           [r'__svelte', r'svelte-'],
    # Servers
    "Nginx":            [r'server:\s*nginx'],
    "Apache":           [r'server:\s*apache'],
    "Caddy":            [r'server:\s*caddy'],
    "LiteSpeed":        [r'server:\s*litespeed'],
    "IIS":              [r'server:\s*microsoft-iis'],
    # CDN / WAF
    "Cloudflare":       [r'cf-ray', r'server:\s*cloudflare'],
    "Akamai":           [r'x-akamai-request-id', r'akamai\.net'],
    "Fastly":           [r'x-fastly-request-id', r'fastly\.net'],
    "AWS CloudFront":   [r'x-amz-cf-id', r'cloudfront\.net'],
    # Analytics / Tag
    "Google Analytics": [r'google-analytics\.com/analytics\.js', r'gtag\('],
    "Google Tag Manager":[r'googletagmanager\.com/gtm\.js', r'GTM-[A-Z0-9]+'],
    "Hotjar":           [r'hotjar\.com', r'hj\(\'create\''],
    # Libraries
    "jQuery":           [r'jquery\.min\.js', r'jquery-[0-9]'],
    "Bootstrap":        [r'bootstrap\.min\.css', r'bootstrap\.min\.js'],
    "Tailwind":         [r'tailwindcss', r'class="[^"]*(?:flex|grid|text-[a-z]+-[0-9])'],
    # Backend
    "PHP":              [r'x-powered-by:\s*php', r'\.php'],
    "Laravel":          [r'laravel_session', r'x-powered-by:\s*php.*laravel'],
    "Django":           [r'csrfmiddlewaretoken', r'django'],
    "Rails":            [r'x-powered-by:\s*phusion passenger', r'_rails_'],
    "ASP.NET":          [r'x-powered-by:\s*asp\.net', r'__viewstate'],
    # DB / Backend hints
    "WordPress (WooCommerce)": [r'woocommerce', r'wc-api/'],
    "Stripe":           [r'stripe\.com/v3', r'Stripe\('],
    "Firebase":         [r'firebaseapp\.com', r'firebase\.initializeApp'],
    "Supabase":         [r'supabase\.co', r'supabaseClient'],
}

_NOTABLE_HEADERS = [
    'server', 'x-powered-by', 'x-generator', 'x-framework',
    'cf-ray', 'via', 'x-drupal-cache', 'x-varnish',
    'x-shopify-stage', 'x-wix-request-id',
]

async def cmd_tech(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/tech <url> — Detect technology stack"""
    if not context.args:
        await update.effective_message.reply_text(
            "📌 *Usage:* `/tech https://example.com`\n\n"
            "🔬 *Detects:*  CMS, JS frameworks, servers, CDN/WAF,\n"
            "analytics, backend tech, JS libraries & more.\n\n"
            f"Checks `{len(_TECH_SIGNATURES)}` known tech signatures.",
            parse_mode='Markdown'
        )
        return

    uid = update.effective_user.id
    allowed, wait = check_rate_limit(uid)
    if not allowed:
        await update.effective_message.reply_text(f"⏳ `{wait}s` စောင့်ပါ", parse_mode='Markdown')
        return

    url = context.args[0].strip()
    if not url.startswith('http'):
        url = 'https://' + url

    safe_ok, reason = is_safe_url(url)
    if not safe_ok:
        await update.effective_message.reply_text(f"🚫 `{reason}`", parse_mode='Markdown')
        return

    msg = await update.effective_message.reply_text("🔬 Tech stack fingerprinting...")

    def _do_tech_scan():
        resp = requests.get(
            url, headers=_get_headers(), timeout=TIMEOUT, verify=False, allow_redirects=True
        )
        body         = resp.text[:80000]
        headers_str  = "\n".join(f"{k}: {v}" for k, v in resp.headers.items()).lower()
        combined     = (body + headers_str).lower()

        detected = {}
        for tech, patterns in _TECH_SIGNATURES.items():
            for p in patterns:
                if re.search(p, combined, re.I):
                    detected[tech] = p
                    break

        notable = {
            k: v for k, v in resp.headers.items()
            if k.lower() in _NOTABLE_HEADERS
        }
        return detected, notable, resp.status_code

    try:
        detected, notable, status = await asyncio.to_thread(_do_tech_scan)
    except Exception as e:
        await msg.edit_text(f"❌ Error: `{e}`", parse_mode='Markdown')
        return

    domain = urlparse(url).hostname
    lines  = [f"🔬 *Tech Stack — `{domain}`*", f"Status: `{status}`\n"]

    # Group by category
    _CAT = {
        "CMS":        ["WordPress","Drupal","Joomla","Ghost CMS","Shopify","WordPress (WooCommerce)"],
        "JS Frameworks":["Next.js","Nuxt.js","React","Vue.js","Angular","Svelte"],
        "JS Libraries": ["jQuery","Bootstrap","Tailwind"],
        "Server":     ["Nginx","Apache","Caddy","LiteSpeed","IIS"],
        "CDN / WAF":  ["Cloudflare","Akamai","Fastly","AWS CloudFront"],
        "Analytics":  ["Google Analytics","Google Tag Manager","Hotjar"],
        "Backend":    ["PHP","Laravel","Django","Rails","ASP.NET"],
        "Services":   ["Stripe","Firebase","Supabase"],
    }

    any_found = False
    for cat, techs in _CAT.items():
        hits = [t for t in techs if t in detected]
        if hits:
            lines.append(f"*{cat}:*")
            for h in hits:
                lines.append(f"  ✅ `{h}`")
            lines.append("")
            any_found = True

    # Uncategorised
    known_all = {t for ts in _CAT.values() for t in ts}
    extras    = [t for t in detected if t not in known_all]
    if extras:
        lines.append("*Other:*")
        for t in extras:
            lines.append(f"  ✅ `{t}`")
        lines.append("")
        any_found = True

    if not any_found:
        lines.append("⚠️ No known tech signatures matched.")

    if notable:
        lines.append("*📋 Notable Headers:*")
        for k, v in list(notable.items())[:8]:
            lines.append(f"  `{k}: {v[:60]}`")

    await msg.edit_text("\n".join(lines), parse_mode='Markdown')


# ══════════════════════════════════════════════════
# 🔔  FEATURE 3 — /monitor  Change Detection & Alerting
# ══════════════════════════════════════════════════
# DB structure: db["monitors"][str(uid)] = [{"url":..,"interval_min":..,"last_hash":..,"last_check":..,"label":..}]

_monitor_app_ref = None   # set in main() to access app.bot

async def monitor_loop():
    """Background task — check monitored URLs for content changes every 60s."""
    global _monitor_app_ref
    while True:
        try:
            await asyncio.sleep(60)
            async with db_lock:
                db = _load_db_sync()

            changed_alerts = []  # (uid, entry, new_hash)
            now = time.time()

            for uid_str, monitors in db.get("monitors", {}).items():
                for entry in monitors:
                    interval_sec = entry.get("interval_min", 30) * 60
                    if now - entry.get("last_check", 0) < interval_sec:
                        continue
                    try:
                        resp      = requests.get(
                            entry["url"], headers=_get_headers(),
                            timeout=TIMEOUT, verify=False
                        )
                        new_hash  = hashlib.sha256(resp.text.encode()).hexdigest()
                        old_hash  = entry.get("last_hash", "")
                        entry["last_check"] = now

                        if old_hash and old_hash != new_hash:
                            changed_alerts.append((uid_str, entry, new_hash, resp.status_code))
                        entry["last_hash"] = new_hash
                    except Exception as ex:
                        logger.debug("Monitor check error %s: %s", entry.get("url"), ex)

            async with db_lock:
                _save_db_sync(db)

            # Fire alerts
            if _monitor_app_ref and changed_alerts:
                for uid_str, entry, new_hash, status in changed_alerts:
                    try:
                        label = entry.get("label") or entry["url"][:40]
                        await _monitor_app_ref.bot.send_message(
                            chat_id=int(uid_str),
                            text=(
                                f"🔔 *Page Changed!*\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"🏷 *{label}*\n"
                                f"🔗 `{entry['url'][:60]}`\n"
                                f"📡 Status: `{status}`\n"
                                f"🕑 {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
                                f"Old: `{entry.get('last_hash','?')[:16]}…`\n"
                                f"New: `{new_hash[:16]}…`\n\n"
                                f"_Use /monitor list to manage alerts_"
                            ),
                            parse_mode='Markdown'
                        )
                    except Exception as e:
                        logger.warning("Monitor alert send error: %s", e)

        except Exception as e:
            logger.error("Monitor loop error: %s", e)
            await asyncio.sleep(30)


async def cmd_monitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/monitor add <url> [interval_min] [label] | list | del <n> | clear"""
    uid  = str(update.effective_user.id)
    args = context.args or []
    sub  = args[0].lower() if args else ""

    if not sub or sub == "help":
        await update.effective_message.reply_text(
            "🔔 *Page Monitor — Usage*\n\n"
            "`/monitor add <url> [interval] [label]`\n"
            "  └ interval = minutes (default 30, min 5)\n"
            "  └ label = custom name (optional)\n\n"
            "`/monitor list` — View all monitors\n"
            "`/monitor del <n>` — Remove by number\n"
            "`/monitor clear` — Remove all\n\n"
            "📣 Bot ကို alert ပို့ပေးမယ် page ပြောင်းတိုင်း",
            parse_mode='Markdown'
        )
        return

    async with db_lock:
        db = _load_db_sync()
        if "monitors" not in db:
            db["monitors"] = {}
        monitors = db["monitors"].setdefault(uid, [])

        if sub == "add":
            if len(args) < 2:
                await update.effective_message.reply_text("Usage: `/monitor add <url> [interval_min] [label]`", parse_mode='Markdown')
                _save_db_sync(db)
                return
            url   = args[1].strip()
            if not url.startswith('http'):
                url = 'https://' + url
            safe_ok, reason = is_safe_url(url)
            if not safe_ok:
                await update.effective_message.reply_text(f"🚫 `{reason}`", parse_mode='Markdown')
                _save_db_sync(db)
                return
            interval = max(5, int(args[2])) if len(args) > 2 and args[2].isdigit() else 30
            label    = " ".join(args[3:])[:40] if len(args) > 3 else urlparse(url).hostname
            if len(monitors) >= 10:
                await update.effective_message.reply_text("⚠️ Max 10 monitors per user.", parse_mode='Markdown')
                _save_db_sync(db)
                return
            monitors.append({
                "url": url, "label": label,
                "interval_min": interval,
                "last_hash": "", "last_check": 0,
                "added": datetime.now().strftime("%Y-%m-%d %H:%M")
            })
            _save_db_sync(db)
            await update.effective_message.reply_text(
                f"✅ *Monitor Added*\n"
                f"🏷 `{label}`\n🔗 `{url[:60]}`\n⏱ Every `{interval}` min",
                parse_mode='Markdown'
            )

        elif sub == "list":
            _save_db_sync(db)
            if not monitors:
                await update.effective_message.reply_text("📭 No monitors set up yet.")
                return
            lines = ["🔔 *Your Monitors*\n"]
            for i, m in enumerate(monitors, 1):
                lines.append(
                    f"*{i}.* `{m.get('label', m['url'][:30])}`\n"
                    f"   🔗 `{m['url'][:50]}`\n"
                    f"   ⏱ Every `{m['interval_min']}` min | Added `{m.get('added','?')}`"
                )
            await update.effective_message.reply_text("\n".join(lines), parse_mode='Markdown')

        elif sub == "del":
            idx = int(args[1]) - 1 if len(args) > 1 and args[1].isdigit() else -1
            if 0 <= idx < len(monitors):
                removed = monitors.pop(idx)
                _save_db_sync(db)
                await update.effective_message.reply_text(
                    f"🗑 Removed: `{removed.get('label', removed['url'][:40])}`",
                    parse_mode='Markdown'
                )
            else:
                _save_db_sync(db)
                await update.effective_message.reply_text("❌ Invalid number. Use `/monitor list` to see indexes.", parse_mode='Markdown')

        elif sub == "clear":
            monitors.clear()
            _save_db_sync(db)
            await update.effective_message.reply_text("🗑 All monitors cleared.")

        else:
            _save_db_sync(db)
            await update.effective_message.reply_text("❓ Unknown subcommand. Use `/monitor help`", parse_mode='Markdown')


# ══════════════════════════════════════════════════
# 🔑  FEATURE 7 — /extract  Secret & Sensitive Data Extractor
# ══════════════════════════════════════════════════

_SECRET_PATTERNS = {
    "AWS Access Key":    (r'AKIA[0-9A-Z]{16}',                              "🔴"),
    "AWS Secret":        (r'(?i)aws.{0,20}secret.{0,20}[0-9a-zA-Z/+]{40}', "🔴"),
    "Stripe Secret":     (r'sk_live_[0-9a-zA-Z]{24,}',                     "🔴"),
    "Stripe Public":     (r'pk_live_[0-9a-zA-Z]{24,}',                     "🟡"),
    "JWT Token":         (r'eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}', "🔴"),
    "Google API Key":    (r'AIza[0-9A-Za-z_-]{35}',                        "🔴"),
    "Firebase Config":   (r'"apiKey"\s*:\s*"AIza[0-9A-Za-z_-]{35}"',       "🔴"),
    "Private Key Block": (r'-----BEGIN (?:RSA |EC )?PRIVATE KEY-----',      "🔴"),
    "GitHub Token":      (r'ghp_[0-9a-zA-Z]{36}',                          "🔴"),
    "GitLab Token":      (r'glpat-[0-9a-zA-Z_-]{20}',                      "🔴"),
    "Slack Token":       (r'xox[baprs]-[0-9a-zA-Z\-]+',                    "🔴"),
    "Bearer Token":      (r'(?i)bearer\s+[a-zA-Z0-9_\-\.]{20,}',           "🟠"),
    "Basic Auth Header": (r'(?i)authorization:\s*basic\s+[A-Za-z0-9+/=]{8,}',"🟠"),
    "MongoDB URI":       (r'mongodb(?:\+srv)?://[^\s"\'<>]{10,}',           "🔴"),
    "MySQL DSN":         (r'mysql://[^\s"\'<>]{10,}',                       "🔴"),
    "Generic Password":  (r'(?i)(?:password|passwd|pwd)\s*[=:]\s*["\'][^"\']{8,}["\']', "🟠"),
    "Telegram Token":    (r'\d{8,10}:AA[0-9a-zA-Z_-]{33}',                 "🔴"),
    "Sendgrid Key":      (r'SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}',    "🔴"),
    "Twilio Key":        (r'SK[0-9a-fA-F]{32}',                             "🟠"),
    "HuggingFace Token": (r'hf_[a-zA-Z]{34}',                              "🟡"),
    "OpenAI Key":        (r'sk-[a-zA-Z0-9]{48}',                           "🔴"),
}

async def cmd_extract(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/extract <url> — Scan HTML + JS for secrets, always exports ZIP with all sources"""
    if not context.args:
        await update.effective_message.reply_text(
            "📌 *Usage:* `/extract https://example.com`\n\n"
            "🔑 Scans HTML source + all external/inline JS files for:\n"
            "AWS keys, Stripe, JWT, GitHub tokens, Firebase configs,\n"
            "private keys, MongoDB URIs, passwords & more.\n\n"
            f"Checks `{len(_SECRET_PATTERNS)}` secret patterns across all JS bundles.\n\n"
            "📦 *Always exports a ZIP* containing:\n"
            "  • `index.html` — raw HTML source\n"
            "  • `js/` folder — all external JS files\n"
            "  • `inline_scripts/` — all inline `<script>` blocks\n"
            "  • `report.json` — full findings report\n"
            "  • `report.txt` — human-readable summary\n\n"
            "⚠️ _For authorized security research only._",
            parse_mode='Markdown'
        )
        return

    uid = update.effective_user.id
    allowed, wait = check_rate_limit(uid)
    if not allowed:
        await update.effective_message.reply_text(f"⏳ `{wait}s` စောင့်ပါ", parse_mode='Markdown')
        return

    url = context.args[0].strip()
    if not url.startswith('http'):
        url = 'https://' + url

    safe_ok, reason = is_safe_url(url)
    if not safe_ok:
        await update.effective_message.reply_text(f"🚫 `{reason}`", parse_mode='Markdown')
        return

    domain = urlparse(url).hostname

    msg = await update.effective_message.reply_text(
        f"🔑 Scanning `{domain}`...\n\n"
        "⬇️ Phase 1: Fetching HTML source\n"
        "📦 Phase 2: Downloading JS bundles\n"
        "🔍 Phase 3: Pattern matching\n"
        "🗜️ Phase 4: Building ZIP\n\n⏳",
        parse_mode='Markdown'
    )

    def _do_extract():
        session   = requests.Session()
        session.headers.update(_get_headers())

        resp = session.get(url, timeout=TIMEOUT, verify=False, allow_redirects=True)
        soup = BeautifulSoup(resp.text, 'html.parser')

        # ── Build source map ──────────────────────────────
        # sources = { filename_in_zip : content_str }
        sources        = {}
        source_origins = {}   # filename → original URL or tag info
        inline_idx     = 0
        js_idx         = 0

        # 1. Main HTML
        sources["index.html"]        = resp.text
        source_origins["index.html"] = url

        # 2. External JS + inline scripts
        for script in soup.find_all('script'):
            src = script.get('src')
            if src:
                js_url    = urljoin(url, src) if not src.startswith('http') else src
                js_safe, _ = is_safe_url(js_url)
                if not js_safe:
                    continue
                try:
                    jr = session.get(js_url, timeout=12, verify=False)
                    if jr.status_code == 200 and jr.text.strip():
                        # Make a safe filename from the URL path
                        raw_name = src.split('/')[-1].split('?')[0][:60] or f"script_{js_idx}.js"
                        # Ensure .js extension
                        if not raw_name.endswith('.js'):
                            raw_name += '.js'
                        safe_name = re.sub(r'[^\w\.\-]', '_', raw_name)
                        fname     = f"js/{js_idx:03d}_{safe_name}"
                        sources[fname]        = jr.text
                        source_origins[fname] = js_url
                        js_idx += 1
                except Exception:
                    pass
            elif script.string and script.string.strip():
                content_str = script.string.strip()
                fname       = f"inline_scripts/inline_{inline_idx:03d}.js"
                sources[fname]        = content_str[:200000]   # cap at 200KB per inline
                source_origins[fname] = f"<script> tag #{inline_idx} on {url}"
                inline_idx += 1

        # ── Scan all sources ──────────────────────────────
        findings  = []
        seen_keys = set()

        for fname, content in sources.items():
            file_findings = []
            for stype, (pattern, risk) in _SECRET_PATTERNS.items():
                for match in re.finditer(pattern, content):
                    val = match.group(0)
                    # Store FULL value in findings (goes into ZIP report, not Telegram message)
                    dedup_key = stype + val[:40]
                    if dedup_key in seen_keys:
                        continue
                    seen_keys.add(dedup_key)
                    # Redacted copy for Telegram display
                    if len(val) > 16:
                        redacted = val[:8] + "…" + val[-4:]
                    else:
                        redacted = val[:6] + "…"
                    file_findings.append({
                        "type":     stype,
                        "risk":     risk,
                        "value_redacted": redacted,
                        "value_full":     val,       # full value stored in ZIP only
                        "file":     fname,
                        "origin":   source_origins.get(fname, ""),
                        "line":     content[:match.start()].count('\n') + 1,
                    })
            findings.extend(file_findings)

        return sources, source_origins, findings

    try:
        sources, source_origins, findings = await asyncio.to_thread(_do_extract)
    except Exception as e:
        await msg.edit_text(f"❌ Error: `{type(e).__name__}: {str(e)[:80]}`", parse_mode='Markdown')
        return

    # ── Sort findings by risk ────────────────────────────
    risk_order = {"🔴": 0, "🟠": 1, "🟡": 2}
    findings.sort(key=lambda x: risk_order.get(x["risk"], 9))

    critical = sum(1 for f in findings if f["risk"] == "🔴")
    high     = sum(1 for f in findings if f["risk"] == "🟠")
    med      = sum(1 for f in findings if f["risk"] == "🟡")

    # ── Build report.txt (human readable, full values) ──
    txt_lines = [
        f"=" * 60,
        f"  EXTRACT REPORT — {domain}",
        f"  Scanned: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"  URL: {url}",
        f"=" * 60,
        f"",
        f"SUMMARY",
        f"-------",
        f"Sources scanned : {len(sources)} files",
        f"Patterns checked: {len(_SECRET_PATTERNS)}",
        f"Findings total  : {len(findings)}",
        f"  Critical (🔴) : {critical}",
        f"  High     (🟠) : {high}",
        f"  Medium   (🟡) : {med}",
        f"",
        f"FILES SCANNED",
        f"-------------",
    ]
    for fname, origin in source_origins.items():
        size_kb = len(sources[fname].encode('utf-8', errors='replace')) / 1024
        txt_lines.append(f"  [{size_kb:6.1f} KB]  {fname}  ←  {origin[:80]}")

    txt_lines += ["", "FINDINGS", "--------"]
    if findings:
        for i, f in enumerate(findings, 1):
            txt_lines += [
                f"",
                f"[{i:03d}] {f['risk']} {f['type']}",
                f"  File  : {f['file']}",
                f"  Line  : {f['line']}",
                f"  Origin: {f['origin'][:80]}",
                f"  Value : {f['value_full']}",    # ← FULL value in ZIP file
            ]
    else:
        txt_lines.append("  No secrets found.")

    txt_lines += [
        "",
        "=" * 60,
        "  ⚠  This report contains unredacted values.",
        "  For authorized security research only.",
        "=" * 60,
    ]
    report_txt = "\n".join(txt_lines)

    # ── Build report.json ────────────────────────────────
    report_json = json.dumps({
        "domain":          domain,
        "url":             url,
        "scanned_at":      datetime.now().isoformat(),
        "files_scanned":   list(source_origins.values()),
        "pattern_count":   len(_SECRET_PATTERNS),
        "findings_count":  len(findings),
        "summary":         {"critical": critical, "high": high, "medium": med},
        "findings": [{
            "type":   f["type"],
            "risk":   f["risk"],
            "value":  f["value_full"],
            "file":   f["file"],
            "line":   f["line"],
            "origin": f["origin"],
        } for f in findings],
        "files": {fname: source_origins[fname] for fname in sources},
    }, ensure_ascii=False, indent=2)

    # ── Build ZIP in memory ──────────────────────────────
    await msg.edit_text(
        f"🗜️ Building ZIP for `{domain}`...\n"
        f"📂 `{len(sources)}` source files + reports",
        parse_mode='Markdown'
    )

    import io
    zip_buffer = io.BytesIO()
    safe_domain = re.sub(r'[^\w\-]', '_', domain)
    ts          = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_name    = f"extract_{safe_domain}_{ts}.zip"

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Source files
        for fname, content in sources.items():
            zf.writestr(f"sources/{fname}", content.encode('utf-8', errors='replace'))
        # Reports
        zf.writestr("report.txt",  report_txt.encode('utf-8'))
        zf.writestr("report.json", report_json.encode('utf-8'))
        # README
        _js_count     = sum(1 for f in sources if f.startswith("js/"))
        _inline_count = sum(1 for f in sources if f.startswith("inline_scripts/"))
        readme = (
            f"EXTRACT SCAN — {domain}\n"
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
            f"CONTENTS\n"
            f"  sources/index.html           — Raw HTML page\n"
            f"  sources/js/                  — External JS files ({_js_count} files)\n"
            f"  sources/inline_scripts/      — Inline <script> blocks ({_inline_count} blocks)\n"
            f"  report.txt                   — Human-readable findings (FULL values)\n"
            f"  report.json                  — Machine-readable JSON report\n\n"
            f"FINDINGS: {len(findings)} total  "
            f"(Critical:{critical} High:{high} Medium:{med})\n"
        )
        zf.writestr("README.txt", readme.encode('utf-8'))

    zip_buffer.seek(0)
    zip_size_mb = zip_buffer.getbuffer().nbytes / 1024 / 1024

    # ── Send Telegram summary (redacted) ────────────────
    if findings:
        tg_lines = [
            f"🚨 *{len(findings)} Secret(s) Found — `{domain}`*",
            f"🔴 Critical: `{critical}` | 🟠 High: `{high}` | 🟡 Medium: `{med}`",
            f"📂 Scanned: `{len(sources)}` files\n",
        ]
        for f in findings[:15]:
            tg_lines.append(
                f"{f['risk']} *{f['type']}*\n"
                f"   Value: `{f['value_redacted']}`\n"
                f"   File:  `{f['file']}`  Line `{f['line']}`"
            )
        if len(findings) > 15:
            tg_lines.append(f"\n_…and {len(findings)-15} more — see ZIP report_")
        tg_lines.append("\n⚠️ _Telegram: values redacted. Full values in ZIP report._")
    else:
        tg_lines = [
            f"✅ *No Secrets Found*",
            f"🔗 `{domain}`",
            f"📂 Sources scanned: `{len(sources)}` files",
            f"🔍 Patterns checked: `{len(_SECRET_PATTERNS)}`",
            f"\n_ZIP contains all raw source files for manual review._",
        ]

    tg_text = "\n".join(tg_lines)
    try:
        if len(tg_text) > 4000:
            await msg.edit_text(tg_text[:4000], parse_mode='Markdown')
        else:
            await msg.edit_text(tg_text, parse_mode='Markdown')
    except Exception:
        pass

    # ── Send ZIP ─────────────────────────────────────────
    cap = (
        f"📦 *Extract ZIP — `{domain}`*\n"
        f"🔍 `{len(sources)}` source files | `{len(findings)}` findings\n"
        f"🔴`{critical}` 🟠`{high}` 🟡`{med}` | 💾 `{zip_size_mb:.2f} MB`\n\n"
        f"📄 `report.txt` — full unredacted values\n"
        f"📋 `report.json` — machine-readable\n"
        f"📁 `sources/` — raw HTML + JS files"
    )
    try:
        await context.bot.send_document(
            chat_id=update.effective_chat.id,
            document=zip_buffer,
            filename=zip_name,
            caption=cap,
            parse_mode='Markdown'
        )
    except Exception as e:
        await update.effective_message.reply_text(
            f"❌ ZIP send error: `{type(e).__name__}: {str(e)[:60]}`",
            parse_mode='Markdown'
        )



# ══════════════════════════════════════════════════
# 🔓  /bypass403 — 403 Forbidden Bypass Tester
# ══════════════════════════════════════════════════

_BYPASS_HEADERS = [
    {"X-Original-URL":             "{path}"},
    {"X-Rewrite-URL":              "{path}"},
    {"X-Custom-IP-Authorization":  "127.0.0.1"},
    {"X-Forwarded-For":            "127.0.0.1"},
    {"X-Forwarded-For":            "localhost"},
    {"X-Remote-IP":                "127.0.0.1"},
    {"X-Remote-Addr":              "127.0.0.1"},
    {"X-Host":                     "localhost"},
    {"X-Real-IP":                  "127.0.0.1"},
    {"X-ProxyUser-Ip":             "127.0.0.1"},
    {"Referer":                    "{url}"},
    {"X-Originating-IP":           "127.0.0.1"},
    {"True-Client-IP":             "127.0.0.1"},
    {"Client-IP":                  "127.0.0.1"},
    {"CF-Connecting-IP":           "127.0.0.1"},
    {"Forwarded":                  "for=127.0.0.1"},
    {"X-Frame-Options":            "Allow"},
    {"X-WAF-Bypass":               "1"},
    {"X-Bypass":                   "1"},
    {"Authorization":              "Bearer null"},
]

_BYPASS_PATH_VARIANTS = [
    "{path}",
    "{path}/",
    "{path}//",
    "{path}/.",
    "{path}/..",
    "/{path_no_slash}%20",
    "/{path_no_slash}%09",
    "/{path_no_slash}%00",
    "/{path_no_slash}..;/",
    "/{path_no_slash};/",
    "/{path_no_slash}?",
    "//{path_no_slash}",
    "/{path_upper}",
    "/{path_lower}",
    "{path_dot_slash}",
]

_BYPASS_METHODS = ["POST", "PUT", "PATCH", "OPTIONS", "HEAD", "TRACE", "CONNECT"]

def _bypass_sync(url: str) -> list:
    """Run all 403 bypass techniques against a URL."""
    parsed     = urlparse(url)
    path       = parsed.path or "/"
    path_clean = path.lstrip("/")
    base       = f"{parsed.scheme}://{parsed.netloc}"
    results    = []


    def _probe(test_url: str, extra_headers: dict = None, method: str = "GET",
               label: str = "") -> dict | None:
        try:
            h = dict(_get_headers())
            if extra_headers:
                # Resolve {path} / {url} placeholders in header values
                for k, v in extra_headers.items():
                    v = v.replace("{path}", path).replace("{url}", url)
                    h[k] = v
            r = requests.request(
                method, test_url, headers=h,
                timeout=8, verify=False,
                allow_redirects=False
            )
            return {
                "url":    test_url,
                "method": method,
                "status": r.status_code,
                "size":   len(r.content),
                "label":  label,
                "headers": dict(r.headers),
            }
        except Exception:
            return None

    # ── Baseline: confirm it's actually 403 ────────
    baseline = _probe(url, label="baseline")
    if not baseline:
        return []
    results.append({**baseline, "technique": "Baseline"})
    baseline_status = baseline["status"]
    baseline_size   = baseline["size"]

    def _is_bypass(r: dict) -> bool:
        if not r:
            return False
        st = r["status"]
        # Success: 200/201/204/301/302 when baseline was 403/401
        if baseline_status in (403, 401):
            if st in (200, 201, 204, 301, 302):
                return True
            # Different size even on 403 might indicate WAF bypass
            if st == baseline_status and abs(r["size"] - baseline_size) > 500:
                return True
        return False

    # ── Header manipulation ──────────────────────────
    for hdr_template in _BYPASS_HEADERS:
        hdrs = {}
        for k, v in hdr_template.items():
            hdrs[k] = v.replace("{path}", path).replace("{url}", url)
        label = "Header: " + ", ".join(f"{k}: {v}" for k, v in hdr_template.items())
        r = _probe(url, hdrs, label=label)
        if r:
            r["technique"] = "header_manipulation"
            results.append(r)

    # ── Path variants ────────────────────────────────
    path_variants = [
        (f"{base}{path}/",                    "path/"),
        (f"{base}{path}//",                   "path//"),
        (f"{base}{path}/.",                   "path/."),
        (f"{base}/{path_clean}%20",           "url_encode_space"),
        (f"{base}/{path_clean}%09",           "url_encode_tab"),
        (f"{base}/{path_clean}%00",           "null_byte"),
        (f"{base}/{path_clean}..;/",          "path_dotdot"),
        (f"{base}/{path_clean};/",            "semicolon"),
        (f"{base}//{path_clean}",             "double_slash"),
        (f"{base}/{path_clean.upper()}",      "uppercase"),
        (f"{base}/{path_clean.lower()}",      "lowercase"),
        (f"{base}/{path_clean}?anything",     "query_append"),
        (f"{base}/{path_clean}#",             "fragment"),
        (f"{base}/./{ path_clean}",           "dot_prefix"),
        (f"{base}/{path_clean}/..",           "dotdot_suffix"),
    ]
    for test_url, label in path_variants:
        safe_ok, _ = is_safe_url(test_url)
        if not safe_ok:
            continue
        r = _probe(test_url, label=label)
        if r:
            r["technique"] = "path_variant"
            results.append(r)

    # ── HTTP method override ─────────────────────────
    for method in _BYPASS_METHODS:
        r = _probe(url, method=method, label=f"Method: {method}")
        if r:
            r["technique"] = "method_override"
            results.append(r)

    # ── Method override via header ───────────────────
    for method in ["GET", "POST", "PUT", "DELETE"]:
        r = _probe(url,
                   extra_headers={"X-HTTP-Method-Override": method,
                                  "X-Method-Override": method},
                   label=f"X-HTTP-Method-Override: {method}")
        if r:
            r["technique"] = "method_override_header"
            results.append(r)

    # ── Content-Type tricks ──────────────────────────
    for ct in ["application/json", "text/xml", "application/x-www-form-urlencoded"]:
        r = _probe(url, extra_headers={"Content-Type": ct, "Content-Length": "0"},
                   method="POST", label=f"POST Content-Type: {ct}")
        if r:
            r["technique"] = "content_type"
            results.append(r)

    # Tag bypasses
    for res in results:
        res["bypassed"] = _is_bypass(res)

    return results


async def cmd_bypass403(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/bypass403 <url> — Test 403 Forbidden bypass techniques"""
    if not context.args:
        await update.effective_message.reply_text(
            "📌 *Usage:* `/bypass403 https://example.com/admin`\n\n"
            "🔓 *Tests 50+ bypass techniques:*\n"
            "  • Header manipulation (X-Original-URL, X-Forwarded-For...)\n"
            "  • Path normalization variants (/admin/, /ADMIN, /admin/..)\n"
            "  • HTTP method override (POST, PUT, OPTIONS...)\n"
            "  • X-HTTP-Method-Override header\n"
            "  • Content-Type tricks\n"
            "  • URL encoding bypass (%20, %09, %00)\n\n"
            "⚠️ _For authorized security testing only._",
            parse_mode='Markdown'
        )
        return

    uid = update.effective_user.id
    allowed, wait = check_rate_limit(uid)
    if not allowed:
        await update.effective_message.reply_text(f"⏳ `{wait}s` စောင့်ပါ", parse_mode='Markdown')
        return

    url = context.args[0].strip()
    if not url.startswith('http'):
        url = 'https://' + url

    safe_ok, reason = is_safe_url(url)
    if not safe_ok:
        await update.effective_message.reply_text(f"🚫 `{reason}`", parse_mode='Markdown')
        return

    domain = urlparse(url).hostname
    path   = urlparse(url).path or "/"

    msg = await update.effective_message.reply_text(
        f"🔓 *Bypass Testing — `{domain}`*\n"
        f"Path: `{path}`\n\n"
        "Running 50+ bypass techniques...\n⏳",
        parse_mode='Markdown'
    )

    try:
        results = await asyncio.to_thread(_bypass_sync, url)
    except Exception as e:
        await msg.edit_text(f"❌ Error: `{e}`", parse_mode='Markdown')
        return

    baseline    = next((r for r in results if r.get("technique") == "Baseline"), None)
    baseline_st = baseline["status"] if baseline else "?"
    bypasses    = [r for r in results if r.get("bypassed")]
    tested      = len(results) - 1   # exclude baseline

    lines = [
        f"🔓 *Bypass Results — `{path}`*",
        f"🌐 `{domain}` | Baseline: `{baseline_st}`",
        f"🧪 Tested: `{tested}` techniques | ✅ Bypassed: `{len(bypasses)}`\n",
    ]

    if not bypasses:
        lines.append("🔒 No bypasses found — endpoint is well-protected.")
    else:
        lines.append(f"*🚨 {len(bypasses)} Bypass(es) Found:*")
        for b in bypasses[:15]:
            st_icon = "✅" if b["status"] in (200,201,204) else "↪️"
            lines.append(
                f"  {st_icon} `{b['status']}` [{b['method']}] `{b['label'][:55]}`"
            )
            if b["status"] in (301, 302):
                loc = b.get("headers", {}).get("Location", "")
                if loc:
                    lines.append(f"      → `{loc[:60]}`")

    # ── Summary by technique type ────────────────────
    tech_counts = {}
    for b in bypasses:
        t = b.get("technique", "other")
        tech_counts[t] = tech_counts.get(t, 0) + 1
    if tech_counts:
        lines.append("\n*By technique:*")
        for t, c in sorted(tech_counts.items(), key=lambda x: -x[1]):
            lines.append(f"  • `{t}`: {c}")

    lines.append("\n⚠️ _Authorized testing only._")

    # ── Export JSON if bypasses found ────────────────
    if bypasses:
        import io
        report = json.dumps({
            "url": url, "baseline_status": baseline_st,
            "tested": tested, "bypasses_found": len(bypasses),
            "bypass_details": [{
                "label": b["label"], "method": b["method"],
                "status": b["status"], "size": b["size"],
                "technique": b["technique"],
                "location": b.get("headers",{}).get("Location",""),
            } for b in bypasses],
            "all_results": [{
                "label": r["label"], "method": r["method"],
                "status": r["status"], "size": r["size"],
            } for r in results],
        }, indent=2)
        buf = io.BytesIO(report.encode())
        try:
            await msg.edit_text("\n".join(lines), parse_mode='Markdown')
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            await context.bot.send_document(
                chat_id=update.effective_chat.id,
                document=buf,
                filename=f"bypass403_{domain}_{ts}.json",
                caption=f"🔓 Bypass report — `{domain}` — `{len(bypasses)}` bypasses",
                parse_mode='Markdown'
            )
        except Exception:
            await update.effective_message.reply_text("\n".join(lines)[:4000], parse_mode='Markdown')
    else:
        await msg.edit_text("\n".join(lines), parse_mode='Markdown')


# ══════════════════════════════════════════════════
# 📡  /subdomains — Advanced Subdomain Enumerator
# ══════════════════════════════════════════════════

_SUBDOMAIN_WORDLIST = [
    "www","mail","smtp","pop","imap","ftp","sftp","ssh","vpn","remote",
    "api","api2","api3","dev","dev2","staging","stage","beta","alpha","test",
    "admin","administrator","portal","panel","dashboard","manage","manager",
    "blog","shop","store","pay","payment","billing","invoice","checkout",
    "app","apps","mobile","m","wap","static","assets","cdn","media","img",
    "images","uploads","files","docs","docs2","help","support","kb","wiki",
    "status","monitor","grafana","prometheus","kibana","elastic","jenkins",
    "git","gitlab","github","bitbucket","jira","confluence","redmine",
    "internal","intranet","corp","corporate","private","secure","ssl",
    "login","auth","sso","oauth","id","identity","account","accounts",
    "db","database","mysql","postgres","redis","mongo","memcache","cache",
    "backup","old","legacy","v1","v2","v3","new","next","preview",
    "sandbox","demo","lab","labs","research","data","analytics","stats",
    "mx","mx1","mx2","ns","ns1","ns2","ns3","dns","dns1","dns2",
    "web","web1","web2","web3","server","server1","host","node","node1",
    "cloud","aws","azure","gcp","heroku","k8s","kubernetes","docker",
    "ci","cd","build","deploy","ops","devops","infra","infrastructure",
    "us","eu","asia","uk","au","jp","de","fr","ca","in","br",
    "prod","production","live","uat","qa","qas","rc","release",
    "autodiscover","autoconfig","cpanel","whm","plesk","webmail",
    "forum","forums","community","social","chat","slack","meet",
    "careers","jobs","press","news","events","about","contact",
]

def _subdomains_sync(domain: str, progress_q: list) -> dict:
    """Enumerate subdomains via crt.sh + DNS brute-force + HackerTarget."""
    results      = {"crtsh": [], "bruteforce": [], "hackertarget": [], "errors": []}
    found_all    = set()


    # ── Source 1: crt.sh (Certificate Transparency) ─
    progress_q.append("🔍 Querying crt.sh (Certificate Transparency)...")
    try:
        r = requests.get(
            f"https://crt.sh/?q=%.{domain}&output=json",
            timeout=15, headers={"Accept": "application/json"}
        )
        if r.status_code == 200:
            seen = set()
            for entry in r.json():
                names = entry.get("name_value", "").split("\n")
                for name in names:
                    name = name.strip().lower().lstrip("*.")
                    if name.endswith(f".{domain}") or name == domain:
                        sub = name.replace(f".{domain}", "").replace(domain, "")
                        if sub and sub not in seen and len(sub) < 60:
                            seen.add(sub)
                            results["crtsh"].append(name)
                            found_all.add(name)
            progress_q.append(f"✅ crt.sh: `{len(results['crtsh'])}` subdomains found")
    except Exception as e:
        results["errors"].append(f"crt.sh: {e}")

    # ── Source 2: HackerTarget API (free) ────────────
    progress_q.append("🔍 Querying HackerTarget API...")
    try:
        r = requests.get(
            f"https://api.hackertarget.com/hostsearch/?q={domain}",
            timeout=12
        )
        if r.status_code == 200 and "error" not in r.text.lower()[:30]:
            for line in r.text.strip().split("\n"):
                if "," in line:
                    hostname = line.split(",")[0].strip().lower()
                    if hostname.endswith(f".{domain}"):
                        found_all.add(hostname)
                        results["hackertarget"].append(hostname)
            progress_q.append(f"✅ HackerTarget: `{len(results['hackertarget'])}` found")
    except Exception as e:
        results["errors"].append(f"HackerTarget: {e}")

    # ── Source 3: DNS Brute-force ────────────────────
    progress_q.append(f"🔍 DNS brute-force ({len(_SUBDOMAIN_WORDLIST)} words)...")
    live_subs  = []
    wildcard_ip = None

    # Wildcard detection
    try:
        wc_ip = socket.gethostbyname(f"thissubdomaindoesnotexist99.{domain}")
        wildcard_ip = wc_ip
        progress_q.append(f"⚠️ Wildcard DNS detected (`{wc_ip}`) — filtering...")
    except socket.gaierror:
        pass

    def _check_sub(word):
        hostname = f"{word}.{domain}"
        try:
            ip = socket.gethostbyname(hostname)
            # Filter wildcard
            if wildcard_ip and ip == wildcard_ip:
                return None
            return (hostname, ip)
        except socket.gaierror:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=25) as ex:
        futs = {ex.submit(_check_sub, w): w for w in _SUBDOMAIN_WORDLIST}
        done = 0
        for fut in concurrent.futures.as_completed(futs, timeout=45):
            done += 1
            if done % 50 == 0:
                progress_q.append(f"🔍 Brute-force: `{done}/{len(_SUBDOMAIN_WORDLIST)}` tested | `{len(live_subs)}` live")
            try:
                res = fut.result(timeout=4)
                if res:
                    hostname, ip = res
                    live_subs.append({"hostname": hostname, "ip": ip})
                    found_all.add(hostname)
            except Exception:
                pass

    results["bruteforce"] = live_subs
    progress_q.append(f"✅ Brute-force: `{len(live_subs)}` live subdomains")

    # ── Deduplicate and resolve all found ────────────
    all_unique = sorted(found_all)
    resolved   = {}
    for h in all_unique[:100]:
        try:
            resolved[h] = socket.gethostbyname(h)
        except Exception:
            resolved[h] = "unresolved"

    results["all_unique"]    = all_unique
    results["resolved"]      = resolved
    results["total_unique"]  = len(all_unique)
    results["wildcard_detected"] = wildcard_ip is not None

    return results


async def cmd_subdomains(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/subdomains <domain> — Advanced subdomain enumeration"""
    if not context.args:
        await update.effective_message.reply_text(
            "📌 *Usage:* `/subdomains example.com`\n\n"
            "📡 *3 sources combined:*\n"
            "  ① crt.sh — Certificate Transparency logs (passive)\n"
            "  ② HackerTarget API — public dataset\n"
            f"  ③ DNS brute-force — {len(_SUBDOMAIN_WORDLIST)} wordlist\n\n"
            "🛡 Wildcard DNS auto-detection & filtering\n"
            "📦 Exports full list as `.txt` + `.json` files",
            parse_mode='Markdown'
        )
        return

    uid = update.effective_user.id
    allowed, wait = check_rate_limit(uid)
    if not allowed:
        await update.effective_message.reply_text(f"⏳ `{wait}s` စောင့်ပါ", parse_mode='Markdown')
        return

    raw = context.args[0].strip().replace("https://","").replace("http://","").split("/")[0].lower()

    # Basic domain validation
    if not re.match(r'^[a-z0-9][a-z0-9\-.]+\.[a-z]{2,}$', raw):
        await update.effective_message.reply_text("❌ Invalid domain format. Example: `example.com`", parse_mode='Markdown')
        return

    # SSRF: block private IPs for the apex domain
    try:
        apex_ip = socket.gethostbyname(raw)
        if not _is_safe_ip(apex_ip):
            await update.effective_message.reply_text(f"🚫 Private IP blocked: `{apex_ip}`", parse_mode='Markdown')
            return
    except socket.gaierror:
        pass  # domain may not have A record — still continue

    msg = await update.effective_message.reply_text(
        f"📡 *Subdomain Enumeration — `{raw}`*\n\n"
        f"① crt.sh (CT logs)\n② HackerTarget API\n"
        f"③ DNS brute-force ({len(_SUBDOMAIN_WORDLIST)} words)\n\n⏳",
        parse_mode='Markdown'
    )

    progress_q = []

    async def _prog():
        while True:
            await asyncio.sleep(4)
            if progress_q:
                txt = progress_q[-1]; progress_q.clear()
                try:
                    await msg.edit_text(
                        f"📡 *Enumerating `{raw}`*\n\n{txt}", parse_mode='Markdown')
                except Exception:
                    pass

    prog = asyncio.create_task(_prog())
    try:
        data = await asyncio.to_thread(_subdomains_sync, raw, progress_q)
    except Exception as e:
        prog.cancel()
        await msg.edit_text(f"❌ Error: `{e}`", parse_mode='Markdown')
        return
    finally:
        prog.cancel()

    total    = data["total_unique"]
    resolved = data["resolved"]
    crtsh_c  = len(data["crtsh"])
    ht_c     = len(data["hackertarget"])
    bf_c     = len(data["bruteforce"])
    wc       = data["wildcard_detected"]

    lines = [
        f"📡 *Subdomain Enumeration — `{raw}`*",
        f"━━━━━━━━━━━━━━━━━━━━",
        f"🔎 Total unique: `{total}`",
        f"  crt.sh:       `{crtsh_c}`",
        f"  HackerTarget: `{ht_c}`",
        f"  Brute-force:  `{bf_c}` live",
        f"{'⚠️ Wildcard DNS detected & filtered' if wc else '✅ No wildcard DNS'}\n",
    ]

    # Show top results
    if data["all_unique"]:
        lines.append("*Found Subdomains:*")
        for h in data["all_unique"][:30]:
            ip = resolved.get(h, "?")
            # Flag interesting ones
            flag = ""
            for keyword in ("dev","staging","admin","internal","test","beta","old","backup","api"):
                if keyword in h:
                    flag = " 🔴"
                    break
            lines.append(f"  `{h}` → `{ip}`{flag}")
        if total > 30:
            lines.append(f"  _…and {total-30} more in export file_")

    lines.append("\n📦 _Full list exported below_")

    await msg.edit_text("\n".join(lines), parse_mode='Markdown')

    # ── Export files ──────────────────────────────────
    import io
    txt_content  = "\n".join(
        f"{h}\t{resolved.get(h,'?')}" for h in data["all_unique"]
    )
    json_content = json.dumps({
        "domain": raw, "scanned_at": datetime.now().isoformat(),
        "total_unique": total, "wildcard_detected": wc,
        "sources": {"crtsh": crtsh_c, "hackertarget": ht_c, "bruteforce": bf_c},
        "subdomains": [{
            "hostname": h, "ip": resolved.get(h,"?"),
            "interesting": any(k in h for k in ("dev","staging","admin","internal","test","backup","api"))
        } for h in data["all_unique"]],
    }, indent=2)

    import zipfile as _zf2
    zip_buf = io.BytesIO()
    ts      = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_d  = re.sub(r'[^\w\-]', '_', raw)
    with _zf2.ZipFile(zip_buf, 'w', _zf2.ZIP_DEFLATED) as zf:
        zf.writestr("subdomains.txt",  txt_content.encode())
        zf.writestr("subdomains.json", json_content.encode())
        interesting = [h for h in data["all_unique"]
                       if any(k in h for k in ("dev","staging","admin","internal","test","backup","api"))]
        zf.writestr("interesting.txt", "\n".join(interesting).encode())
    zip_buf.seek(0)

    await context.bot.send_document(
        chat_id=update.effective_chat.id,
        document=zip_buf,
        filename=f"subdomains_{safe_d}_{ts}.zip",
        caption=(
            f"📡 *Subdomains — `{raw}`*\n"
            f"Total: `{total}` | Interesting: `{len(interesting)}`\n"
            f"Files: `subdomains.txt` + `interesting.txt` + `subdomains.json`"
        ),
        parse_mode='Markdown'
    )


# ══════════════════════════════════════════════════
# 🧪  /fuzz — HTTP Path & Parameter Fuzzer
# ══════════════════════════════════════════════════

_FUZZ_PATHS = [
    # Hidden admin / debug
    "admin","administrator","admin.php","admin/login","login","login.php",
    "dashboard","panel","control","manage","manager","cpanel","wp-admin",
    "debug","test","testing","dev","development","staging","beta","old",
    # Backup files
    "backup","backup.zip","backup.sql","dump.sql","db.sql","site.zip",
    "index.php.bak","index.html.bak","config.php.bak",".env",".env.bak",
    ".env.example",".env.local",".env.production",
    # Info disclosure
    "info.php","phpinfo.php","server-info","server-status","status",
    "health","ping","version","api/version","build","trace",
    # Source leaks
    ".git","git/config",".svn","web.config",".htaccess","crossdomain.xml",
    "robots.txt","sitemap.xml","humans.txt","security.txt",
    ".well-known/security.txt","readme.md","README.md","CHANGELOG.md",
    # CMS paths
    "wp-login.php","wp-config.php","xmlrpc.php","wp-json",
    "joomla","wp-content/debug.log","config/database.yml",
    "configuration.php","config.php","config.yml","config.json",
    "settings.py","database.yml","credentials.json","secrets.json",
    # API
    "api","api/v1","api/v2","api/v3","api/users","api/admin","graphql",
    "swagger.json","openapi.json","api-docs","redoc","swagger-ui.html",
    # Logs
    "error.log","access.log","debug.log","app.log","laravel.log",
    "storage/logs/laravel.log","logs/error.log","var/log/app.log",
    # Common uploads/files
    "uploads","files","static","assets","media","public",
    "download","downloads","export","exports","report","reports",
    # Framework specific
    "actuator","actuator/health","actuator/env","actuator/mappings",
    "metrics","prometheus","grafana","kibana","phpmyadmin","adminer.php",
    # Common hidden files
    "id_rsa","id_rsa.pub","authorized_keys","known_hosts",
    "passwd","shadow","hosts","resolv.conf",
]

_FUZZ_PARAMS = [
    "id","user","username","email","file","path","page","url","redirect",
    "next","return","callback","debug","test","admin","token","key","secret",
    "cmd","exec","command","query","search","q","type","action","method",
    "format","output","lang","language","locale","theme","template","view",
    "include","require","load","src","source","data","payload","input",
    "name","pass","password","hash","sig","signature","auth","session",
    "api_key","access_token","refresh_token","client_id","client_secret",
]

def _fuzz_sync(base: str, mode: str, progress_q: list) -> tuple:
    """Run path or parameter fuzzing."""
    found    = []

    # ── Baseline: get 404 fingerprint ───────────────
    try:
        r404 = requests.get(
            base.rstrip("/") + "/this_path_will_never_exist_xyz_abc_123",
            timeout=6, verify=False, headers=_get_headers()
        )
        baseline_status = r404.status_code
        baseline_size   = len(r404.content)
        baseline_hash   = hashlib.md5(r404.content[:512]).hexdigest()
    except Exception:
        baseline_status, baseline_size, baseline_hash = 404, 0, ""

    def _is_interesting(r_status, r_size, r_hash):
        """Filter out baseline 404 catch-all responses."""
        if r_status == baseline_status:
            if r_hash and r_hash == baseline_hash:
                return False
            if baseline_size > 0 and abs(r_size - baseline_size) < 50:
                return False
        return r_status in (200, 201, 204, 301, 302, 307, 401, 403, 500)

    def _probe(target_url):
        try:
            r = requests.get(
                target_url, timeout=5, verify=False, headers=_get_headers(),
                allow_redirects=True, stream=True
            )
            chunk = b""
            for part in r.iter_content(1024):
                chunk += part
                if len(chunk) >= 1024: break
            r.close()
            r_size = int(r.headers.get("Content-Length", len(chunk)))
            r_hash = hashlib.md5(chunk[:512]).hexdigest()
            r_ct   = r.headers.get("Content-Type","")[:30]
            if _is_interesting(r.status_code, r_size, r_hash):
                return {
                    "url":    target_url,
                    "status": r.status_code,
                    "size":   r_size,
                    "ct":     r_ct,
                    "title":  "",
                }
        except Exception:
            pass
        return None

    if mode == "params":
        targets = [f"{base}?{p}=FUZZ" for p in _FUZZ_PARAMS]
    else:
        targets = [f"{base.rstrip('/')}/{p}" for p in _FUZZ_PATHS]

    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as ex:
        fmap = {ex.submit(_probe, t): t for t in targets}
        for fut in concurrent.futures.as_completed(fmap, timeout=90):
            done += 1
            if done % 20 == 0:
                progress_q.append(
                    f"🧪 Fuzzing... `{done}/{len(targets)}` tested | `{len(found)}` found"
                )
            try:
                res = fut.result(timeout=8)
                if res:
                    found.append(res)
            except Exception:
                pass

    found.sort(key=lambda x: (x["status"] != 200, x["status"]))
    return found, baseline_status


async def cmd_fuzz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/fuzz <url> [paths|params] — HTTP path & parameter fuzzer"""
    if not context.args:
        await update.effective_message.reply_text(
            "📌 *Usage:*\n"
            f"`/fuzz https://example.com` — Path fuzzing ({len(_FUZZ_PATHS)} paths)\n"
            f"`/fuzz https://example.com params` — Parameter fuzzing ({len(_FUZZ_PARAMS)} params)\n\n"
            "🧪 *Path mode detects:*\n"
            "  • Hidden admin panels & login pages\n"
            "  • Backup & config files (.env, .sql, .bak)\n"
            "  • Debug endpoints & info disclosure\n"
            "  • Framework internals (Actuator, GraphQL...)\n"
            "  • Log files & source leaks\n\n"
            "🔬 *Param mode detects:*\n"
            "  • Active query parameters\n"
            "  • Open redirect parameters\n"
            "  • Debug/admin param flags\n\n"
            "✅ Baseline fingerprinting to eliminate false positives\n"
            "⚠️ _Authorized testing only._",
            parse_mode='Markdown'
        )
        return

    uid = update.effective_user.id
    allowed, wait = check_rate_limit(uid)
    if not allowed:
        await update.effective_message.reply_text(f"⏳ `{wait}s` စောင့်ပါ", parse_mode='Markdown')
        return

    url = context.args[0].strip()
    if not url.startswith('http'):
        url = 'https://' + url
    mode = context.args[1].lower() if len(context.args) > 1 and context.args[1].lower() in ('paths','params') else 'paths'

    safe_ok, reason = is_safe_url(url)
    if not safe_ok:
        await update.effective_message.reply_text(f"🚫 `{reason}`", parse_mode='Markdown')
        return

    domain   = urlparse(url).hostname
    base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    wordlist = _FUZZ_PATHS if mode == 'paths' else _FUZZ_PARAMS

    msg = await update.effective_message.reply_text(
        f"🧪 *Fuzzing `{domain}`* [{mode}]\n"
        f"Wordlist: `{len(wordlist)}` entries\n"
        "Baseline fingerprinting active...\n⏳",
        parse_mode='Markdown'
    )

    progress_q = []

    async def _prog():
        while True:
            await asyncio.sleep(3)
            if progress_q:
                txt = progress_q[-1]; progress_q.clear()
                try:
                    await msg.edit_text(
                        f"🧪 *Fuzzing `{domain}`* [{mode}]\n\n{txt}", parse_mode='Markdown')
                except Exception:
                    pass

    prog = asyncio.create_task(_prog())
    try:
        found, baseline_st = await asyncio.to_thread(
            _fuzz_sync, base_url if mode == 'paths' else url, mode, progress_q
        )
    except Exception as e:
        prog.cancel()
        await msg.edit_text(f"❌ Error: `{e}`", parse_mode='Markdown')
        return
    finally:
        prog.cancel()

    st_icons = {
        200:"✅", 201:"✅", 204:"✅",
        301:"↪️", 302:"↩️", 307:"🔄",
        401:"🔑", 403:"🔒", 500:"💥"
    }
    risk_words = {
        "paths": ['backup','.env','admin','config','debug','.sql','.bak',
                   'password','secret','credential','id_rsa','passwd','shadow',
                   'actuator','phpinfo','phpmyadmin','adminer'],
        "params": ['cmd','exec','command','file','path','url','redirect',
                   'include','require','load','src'],
    }

    lines = [
        f"🧪 *Fuzz Results — `{domain}`* [{mode}]",
        f"Baseline: `{baseline_st}` | Found: `{len(found)}` interesting\n",
    ]

    if not found:
        lines.append("🔒 Nothing found — well hardened!")
    else:
        # Categorize
        critical = [r for r in found if r["status"] == 200 and
                    any(w in r["url"].lower() for w in risk_words.get(mode, []))]
        normal   = [r for r in found if r not in critical]

        if critical:
            lines.append(f"*🔴 High-Risk ({len(critical)}):*")
            for item in critical[:10]:
                icon = st_icons.get(item["status"], f"⚙️")
                path = item["url"].replace(base_url, "")
                lines.append(
                    f"  {icon} `{item['status']}` `{path[:60]}` _{item['size']}b_"
                )
            lines.append("")

        if normal:
            lines.append(f"*🟡 Interesting ({len(normal)}):*")
            for item in normal[:20]:
                icon = st_icons.get(item["status"], f"⚙️")
                path = item["url"].replace(base_url, "")
                lines.append(
                    f"  {icon} `{item['status']}` `{path[:60]}` _{item['size']}b_"
                )
            if len(normal) > 20:
                lines.append(f"  _…{len(normal)-20} more in report_")

    lines.append("\n⚠️ _Passive fuzzing. No exploitation._")

    # ── Always export JSON report ──────────────────
    import io as _io
    report = json.dumps({
        "target": url, "mode": mode, "domain": domain,
        "scanned_at": datetime.now().isoformat(),
        "baseline_status": baseline_st,
        "wordlist_size": len(wordlist),
        "findings_count": len(found),
        "findings": [{
            "url":    r["url"],
            "path":   r["url"].replace(base_url,""),
            "status": r["status"],
            "size":   r["size"],
            "content_type": r["ct"],
            "high_risk": any(w in r["url"].lower() for w in risk_words.get(mode,[])),
        } for r in found],
    }, indent=2)

    tg_text = "\n".join(lines)
    try:
        await msg.edit_text(tg_text[:4000], parse_mode='Markdown')
    except Exception:
        pass

    buf = _io.BytesIO(report.encode())
    ts  = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_d = re.sub(r'[^\w\-]', '_', domain)
    await context.bot.send_document(
        chat_id=update.effective_chat.id,
        document=buf,
        filename=f"fuzz_{mode}_{safe_d}_{ts}.json",
        caption=(
            f"🧪 *Fuzz Report — `{domain}`* [{mode}]\n"
            f"Found: `{len(found)}` | Baseline: `{baseline_st}`\n"
            f"Wordlist: `{len(wordlist)}` entries"
        ),
        parse_mode='Markdown'
    )


