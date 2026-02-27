#!/usr/bin/env python3
# Auto-split from aicmd.py (Website Downloader Bot v17.0)

# ══════════════════════════════════════════════════
# 🤖  GEMINI AI — Extra Info & Path Gatherer
# ══════════════════════════════════════════════════

# ══════════════════════════════════════════════════
# 🤖  GEMINI AI — Extra Info & Path Gatherer
#     Pure HTTP — google-generativeai package မလို
# ══════════════════════════════════════════════════

GEMINI_API_KEY   = "AIzaSyBerXkPhi9baO0N5cj5B-Zpy5sZbWEEU4g"
GEMINI_API_URL   = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.0-flash:generateContent?key=" + GEMINI_API_KEY
)


async def gemini_ask(prompt: str) -> str:
    """
    Gemini API ကို pure HTTP (requests) နဲ့ call —
    google-generativeai package မလိုဘဲ Termux မှာ အလုပ်လုပ်တယ်
    """
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": 1024, "temperature": 0.2}
    }
    try:
        loop = asyncio.get_event_loop()
        def _call():
            r = requests.post(
                GEMINI_API_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=20
            )
            r.raise_for_status()
            data = r.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        return await loop.run_in_executor(None, _call)
    except Exception as e:
        logger.warning("Gemini API error: %s", e)
        return ""


async def _ai_get_hidden_paths(url: str) -> list:
    """
    Gemini ကို website URL ပေးပြီး crawler မသိနိုင်တဲ့
    hidden/extra paths တွေ generate ခိုင်းတယ်
    """
    domain = urlparse(url).netloc
    prompt = f"""Website URL: {url}
Domain: {domain}

Based on the domain name and URL, identify what type of website this likely is
(e-commerce, blog, news, corporate, portfolio, SaaS, etc.).

Then generate a JSON array of hidden or non-standard paths that a web crawler should visit
to get complete content from this specific type of website.

Include: sitemaps, feeds, paginated pages, API endpoints returning HTML/JSON content,
CMS-specific paths, pagination, category pages, language variants.

Return ONLY a valid JSON array of path strings. Example:
["/sitemap.xml", "/feed", "/api/posts?page=2", "/wp-json/wp/v2/posts", "/page/2"]

Rules:
- Max 30 paths
- Paths must start with /
- No explanation, JSON array only
- Tailor specifically to the likely site type based on domain"""

    raw = await gemini_ask(prompt)
    if not raw:
        return []
    try:
        start = raw.find('[')
        end   = raw.rfind(']') + 1
        if start != -1 and end > start:
            paths = json.loads(raw[start:end])
            return [p for p in paths if isinstance(p, str) and p.startswith('/')]
    except Exception:
        pass
    return []


async def _ai_vuln_paths(url: str, domain: str) -> list:
    """
    Gemini ကို domain ပေးပြီး vulnerability scan အတွက်
    targeted extra paths generate ခိုင်းတယ်
    """
    prompt = f"""Target website: {url}
Domain: {domain}

Identify the likely technology stack and website type from the domain name.

Generate a JSON array of file paths to test for security vulnerabilities,
specifically tailored for this website's likely CMS/framework/type.

Include: backup files, config leaks, debug endpoints, exposed admin paths,
framework-specific sensitive files, database dumps, log files,
git/svn artifacts, environment files, API key exposure points.

Focus on paths NOT commonly tested (avoid /admin, /.env, /.git — those are already covered).
Generate SPECIFIC paths for this site type.

Return ONLY a valid JSON array. Example:
["/wp-content/debug.log", "/storage/logs/laravel.log", "/api/v1/admin/users", "/.git/COMMIT_EDITMSG", "/backup/db.sql.gz"]

Rules:
- Max 40 paths
- Paths must start with /
- No explanation, JSON array only"""

    raw = await gemini_ask(prompt)
    if not raw:
        return []
    try:
        start = raw.find('[')
        end   = raw.rfind(']') + 1
        if start != -1 and end > start:
            paths = json.loads(raw[start:end])
            return [p for p in paths if isinstance(p, str) and p.startswith('/')]
    except Exception:
        pass
    return []

# ── Puppeteer check ───────────────────────────────
def _check_puppeteer() -> bool:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    return (
        os.path.exists(JS_RENDER) and
        os.path.exists(os.path.join(script_dir, "node_modules", "puppeteer")) and
        shutil.which("node") is not None
    )

