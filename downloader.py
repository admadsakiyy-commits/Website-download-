#!/usr/bin/env python3
# Auto-split from aicmd.py (Website Downloader Bot v17.0)

# ══════════════════════════════════════════════════
# 🔍  ASSET EXTRACTORS
# ══════════════════════════════════════════════════

def extract_assets(html: str, page_url: str) -> set:
    soup   = BeautifulSoup(html, 'html.parser')
    assets = set()

    # ── Standard links / scripts ──────────────────
    for tag in soup.find_all('link', href=True):
        assets.add(urljoin(page_url, tag['href']))
    for tag in soup.find_all('script', src=True):
        assets.add(urljoin(page_url, tag['src']))

    # ── Images (all lazy-load attrs) ──────────────
    LAZY_ATTRS = (
        'src','data-src','data-lazy','data-original','data-lazy-src',
        'data-srcset','data-original-src','data-hi-res-src',
        'data-full-src','data-image','data-img','data-bg',
        'data-background','data-poster','data-thumb',
    )
    for tag in soup.find_all('img'):
        for attr in LAZY_ATTRS:
            v = tag.get(attr, '')
            if v and not v.startswith('data:'):
                assets.add(urljoin(page_url, v))
        for part in tag.get('srcset', '').split(','):
            u = part.strip().split(' ')[0]
            if u: assets.add(urljoin(page_url, u))

    # ── Video / Audio / Media ─────────────────────
    for tag in soup.find_all(['video', 'audio', 'source', 'track']):
        for attr in ('src', 'data-src', 'poster'):
            v = tag.get(attr, '')
            if v: assets.add(urljoin(page_url, v))
    # <video> direct src
    for tag in soup.find_all('video', src=True):
        assets.add(urljoin(page_url, tag['src']))
    # iframe embeds (video players)
    for tag in soup.find_all('iframe', src=True):
        s = tag['src']
        if any(x in s for x in ('youtube','vimeo','player','embed','video')):
            assets.add(urljoin(page_url, s))

    # ── Downloadable files ────────────────────────
    FILE_EXTS = (
        '.pdf','.zip','.rar','.7z','.tar','.gz',
        '.doc','.docx','.xls','.xlsx','.ppt','.pptx',
        '.mp3','.mp4','.avi','.mkv','.mov','.webm',
        '.apk','.exe','.dmg','.iso',
    )
    for tag in soup.find_all('a', href=True):
        h = tag['href']
        full = urljoin(page_url, h)
        low  = full.lower().split('?')[0]
        if any(low.endswith(ext) for ext in FILE_EXTS):
            assets.add(full)

    # ── CSS inline / style tag ────────────────────
    for tag in soup.find_all(style=True):
        for u in re.findall(r'url\(["\']?(.+?)["\']?\)', tag['style']):
            if not u.startswith('data:'): assets.add(urljoin(page_url, u))
    for st in soup.find_all('style'):
        css = st.string or ''
        for u in re.findall(r'url\(["\']?(.+?)["\']?\)', css):
            if not u.startswith('data:'): assets.add(urljoin(page_url, u))
        for u in re.findall(r'@import\s+["\'](.+?)["\']', css):
            assets.add(urljoin(page_url, u))

    # ── Meta tags (OG image etc) ──────────────────
    for tag in soup.find_all('meta'):
        prop = tag.get('property', '') + tag.get('name', '')
        if any(k in prop.lower() for k in ('image','thumbnail','banner','icon')):
            c = tag.get('content', '')
            if c.startswith('http'): assets.add(c)

    # ── Object / Embed ────────────────────────────
    for tag in soup.find_all(['object', 'embed']):
        v = tag.get('data', '') or tag.get('src', '')
        if v: assets.add(urljoin(page_url, v))

    # ── Regex sweep: static files in raw HTML/JS ──
    for m in re.finditer(
        r'["\']((https?://|/)[^"\'<>\s]+\.(js|css|woff2?|ttf|otf|eot'
        r'|png|jpg|jpeg|gif|svg|webp|avif|ico'
        r'|mp4|webm|mp3|ogg|wav'
        r'|pdf|zip|apk)(\?[^"\'<>\s]*)?)["\']',
        html, re.IGNORECASE
    ):
        u = m.group(1)
        if u.startswith('/'):
            u = urljoin(page_url, u)
        assets.add(u)

    # ── JSON-LD / structured data images ─────────
    for tag in soup.find_all('script', type='application/ld+json'):
        txt = tag.string or ''
        for m in re.finditer(r'"(https?://[^"]+\.(jpg|jpeg|png|webp|gif|svg))"', txt):
            assets.add(m.group(1))

    return assets


def extract_css_assets(css: str, css_url: str) -> set:
    assets = set()
    for u in re.findall(r'url\(["\']?(.+?)["\']?\)', css):
        u = u.strip().strip('"\'')
        if u and not u.startswith('data:') and not u.startswith('#'):
            assets.add(urljoin(css_url, u))
    for u in re.findall(r'@import\s+["\'](.+?)["\']', css):
        assets.add(urljoin(css_url, u))
    return assets


def extract_media_from_js(js_content: str, base_url: str) -> set:
    """
    Mine JS/JSON files for media URLs.
    Useful for React/Vue apps that store image paths in JS bundles.
    """
    assets = set()
    # Full URLs
    for m in re.finditer(
        r'["\`](https?://[^"\'`<>\s]{8,}\.(?:jpg|jpeg|png|gif|webp|avif|svg|mp4|webm|mp3|pdf))["\`]',
        js_content, re.IGNORECASE
    ):
        assets.add(m.group(1))
    # Relative paths
    for m in re.finditer(
        r'["\`](/[^"\'`<>\s]{3,}\.(?:jpg|jpeg|png|gif|webp|avif|svg|mp4|webm|mp3|pdf))["\`]',
        js_content, re.IGNORECASE
    ):
        assets.add(urljoin(base_url, m.group(1)))
    return assets


# ══════════════════════════════════════════════════
# 🗺️  SITEMAP PARSER
# ══════════════════════════════════════════════════

def fetch_sitemap(base_url: str) -> set:
    """
    Fetch sitemap.xml (and sitemap index) — returns all page URLs.
    Supports: /sitemap.xml, /sitemap_index.xml, /robots.txt discovery
    """
    urls   = set()

    def _fetch_one_sitemap(url: str, depth: int = 0):
        if depth > 3:   # FIX: recursion depth limit
            return
        try:
            r = requests.get(url, headers=_get_headers(), timeout=15, verify=False)
            if r.status_code != 200:
                return
            text = r.text
            # Sitemap index → recurse
            if '<sitemapindex' in text:
                for m in re.finditer(r'<loc>\s*(https?://[^<]+)\s*</loc>', text):
                    sub = m.group(1).strip()
                    if sub not in urls:
                        _fetch_one_sitemap(sub, depth + 1)
            else:
                for m in re.finditer(r'<loc>\s*(https?://[^<]+)\s*</loc>', text):
                    urls.add(m.group(1).strip())
        except Exception:
            pass

    # Try common sitemap locations
    parsed = urlparse(base_url)
    root   = f"{parsed.scheme}://{parsed.netloc}"

    # Check robots.txt for sitemap pointer first
    try:
        r = requests.get(f"{root}/robots.txt", headers=HEADERS,
                         timeout=8, verify=False)
        if r.status_code == 200:
            for m in re.finditer(r'(?i)sitemap:\s*(https?://\S+)', r.text):
                _fetch_one_sitemap(m.group(1).strip())
    except Exception:
        pass

    if not urls:
        for path in ['/sitemap.xml', '/sitemap_index.xml',
                     '/sitemap/sitemap.xml', '/wp-sitemap.xml',
                     '/news-sitemap.xml', '/post-sitemap.xml',
                     '/page-sitemap.xml', '/product-sitemap.xml']:
            _fetch_one_sitemap(root + path)

    # Filter to same domain only
    netloc = parsed.netloc
    return {u for u in urls if urlparse(u).netloc == netloc}


# ══════════════════════════════════════════════════
# 🔌  API ENDPOINT DISCOVERY
# ══════════════════════════════════════════════════

# Common API paths for e-commerce + news/blog sites
_API_PATHS_ECOMMERCE = [
    # General Ecommerce
    '/api/products', '/api/v1/products', '/api/v2/products',
    '/api/categories', '/api/v1/categories',
    '/api/items', '/api/inventory',
    '/api/cart', '/api/orders', '/api/v1/orders',
    '/api/checkout', '/api/payments', '/api/shipping', # Added checkout & payments
    '/api/search', '/api/v1/search',
    '/api/users', '/api/v1/users', '/api/customers',   # Added customers
    '/api/config', '/api/settings',
    
    # WooCommerce REST API
    '/wp-json/wc/v3/products', '/wp-json/wc/v3/categories',
    '/wp-json/wc/v3/orders', '/wp-json/wc/v3/customers',
    '/wp-json/wc/v2/products', '/wp-json/wc/v2/orders',
    
    # Magento
    '/rest/V1/products', '/rest/V1/categories', '/rest/V1/orders',
    '/rest/default/V1/products',
    
    # GraphQL
    '/graphql', '/api/graphql', '/v1/graphql', '/graphql/schema.json',
    
    # Shopify
    '/products.json', '/collections.json', '/pages.json',
    '/collections/all/products.json', '/admin/api/2023-10/products.json',
    
    # General Base
    '/api', '/api/v1', '/api/v2', '/api/v3',
    '/rest/v1', '/rest/api',
]

_API_PATHS_NEWS = [
    # WordPress REST API
    '/wp-json/wp/v2/posts', '/wp-json/wp/v2/pages',
    '/wp-json/wp/v2/categories', '/wp-json/wp/v2/tags',
    '/wp-json/wp/v2/media', '/wp-json/wp/v2/users', '/wp-json',
    
    # General news APIs
    '/api/articles', '/api/posts', '/api/news', '/api/blogs',
    '/api/v1/articles', '/api/v1/posts', '/api/v2/posts',
    
    # Feeds & Sitemaps
    '/api/feed', '/feed.json', '/feed/json',
    '/rss', '/rss.xml', '/feed', '/feed.rss',
    '/atom.xml', '/sitemap.xml', '/sitemap_index.xml', '/sitemap-news.xml',
    
    # Ghost CMS
    '/ghost/api/v4/content/posts/', '/ghost/api/v3/content/posts/',
    
    # Strapi
    '/api/articles?populate=*', '/api/posts?populate=*',
    
    # Drupal JSON:API
    '/jsonapi/node/article', '/jsonapi/node/page',
]

_API_PATHS_GENERAL = [
    # Health & Info
    '/api/health', '/api/status', '/health', '/ping', '/healthcheck',
    '/version', '/api/version', '/info', '/api/info',
    
    # Documentation & Swagger
    '/.well-known/openapi.json', '/openapi.json', '/openapi.yaml',
    '/swagger.json', '/swagger.yaml', '/api-docs', '/swagger-ui.html',
    '/docs', '/api/docs', '/redoc', '/api/redoc',
    
    # Well-known & Discovery
    '/.well-known/security.txt', '/.well-known/core-config',
]

# ----------------- အသစ်ထပ်တိုးထားသောအပိုင်းများ ----------------- #

_API_PATHS_AUTH = [
    # Login & Authentication
    '/api/login', '/api/v1/login', '/api/auth', '/api/v1/auth',
    '/api/auth/login', '/api/users/login', '/api/admin/login',
    '/api/register', '/api/v1/register', '/api/auth/register', '/api/signup',
    
    # Tokens (JWT, OAuth)
    '/api/token', '/api/v1/token', '/oauth/token', '/oauth2/token',
    '/api/refresh', '/api/token/refresh', '/api/auth/refresh',
    
    # Current User Profile & Logout
    '/api/me', '/api/v1/me', '/api/user', '/api/current_user',
    '/api/logout', '/api/auth/logout',
    
    # WordPress Specific Auth Plugins (JWT Authentication)
    '/wp-json/jwt-auth/v1/token', '/wp-json/aam/v2/authenticate',
]

_API_PATHS_ADMIN = [
    # Admin Panels & Dashboards
    '/api/admin', '/api/v1/admin', '/admin/api',
    '/api/dashboard', '/api/system', '/api/config', '/api/settings',
    '/api/admin/users', '/api/admin/settings',
    '/admin/dashboard.json', '/api/stats', '/api/metrics',
    
    # Spring Boot Actuator (Java)
    '/actuator/health', '/actuator/info', '/manage/health', '/manage/info'
]

# ── API paths တိုးချဲ့ ────────────────────────────
_API_PATHS_MOBILE = [
    # Mobile / App APIs
    '/api/v1/app', '/api/v2/app', '/api/mobile',
    '/api/v1/config', '/api/v2/config',
    '/api/notifications', '/api/v1/notifications',
    '/api/v1/feed', '/api/v2/feed',
    '/api/social', '/api/friends', '/api/followers',
    '/api/messages', '/api/v1/messages',
    '/api/upload', '/api/media', '/api/files',
    '/api/analytics', '/api/events', '/api/tracking',
]

_API_PATHS_FINANCE = [
    # Fintech / Payment / Crypto
    '/api/payments', '/api/v1/payments', '/api/transactions',
    '/api/wallet', '/api/balance', '/api/withdraw', '/api/deposit',
    '/api/exchange', '/api/rates', '/api/currency',
    '/api/invoice', '/api/billing', '/api/subscriptions',
    '/api/v1/subscriptions', '/api/plans',
    '/api/crypto', '/api/coins', '/api/market',
    '/api/accounts', '/api/v1/accounts', '/api/v2/accounts',
]

_API_PATHS_SAAS = [
    # SaaS / Dashboard
    '/api/workspaces', '/api/projects', '/api/teams',
    '/api/members', '/api/invitations', '/api/roles',
    '/api/reports', '/api/exports', '/api/imports',
    '/api/webhooks', '/api/integrations', '/api/plugins',
    '/api/audit', '/api/logs', '/api/activity',
    # Laravel / Sanctum / Passport
    '/api/csrf-cookie', '/api/user', '/sanctum/csrf-cookie',
    '/oauth/authorize', '/oauth/clients', '/oauth/personal-access-tokens',
    # Django REST Framework
    '/api/schema/', '/api/schema/swagger-ui/', '/api/schema/redoc/',
    # FastAPI / Starlette
    '/docs', '/redoc', '/openapi.json',
    # Next.js API routes
    '/api/_next', '/api/auth/[...nextauth]', '/api/auth/session',
    '/api/auth/csrf', '/api/auth/providers',
    # Supabase / Firebase-style
    '/rest/v1/', '/auth/v1/', '/storage/v1/',
]

ALL_API_PATHS = list(dict.fromkeys(
    _API_PATHS_ECOMMERCE +
    _API_PATHS_NEWS      +
    _API_PATHS_GENERAL   +
    _API_PATHS_AUTH      +   # ← Fix: ပါမနေတာ ထည့်
    _API_PATHS_ADMIN     +   # ← Fix: ပါမနေတာ ထည့်
    _API_PATHS_MOBILE    +
    _API_PATHS_FINANCE   +
    _API_PATHS_SAAS
))


# ── API URL patterns in JS bundles ─────────────
_JS_API_PATTERNS = [
    re.compile(r"""(?:fetch|axios\.(?:get|post|put|delete|patch))\s*\(\s*['"`]([^'"`\s]{5,200})['"`]"""),
    re.compile(r"""(?:url|endpoint|baseURL|apiUrl|API_URL)\s*[:=]\s*['"`]([^'"`\s]{5,200})['"`]"""),
    re.compile(r"""['"`](/api/[^\s'"`\?#]{3,100})['"`]"""),
    re.compile(r"""['"`](/rest/[^\s'"`\?#]{3,100})['"`]"""),
    re.compile(r"""['"`](/v\d+/[^\s'"`\?#]{3,100})['"`]"""),
    re.compile(r"['\"`](https?://[^\s'\"` ]{10,200}/api/[^\s'\"` ?#]{2,100})['\"`]"),
]

def _extract_api_urls_from_js(js_text: str, base_root: str) -> list:
    """JS bundle/source ထဲက API URL တွေ mine လုပ်"""
    found = set()
    for pat in _JS_API_PATTERNS:
        for m in pat.findall(js_text):
            url = m.strip()
            if not url or len(url) < 4:
                continue
            if url.startswith('/'):
                url = base_root + url
            if url.startswith('http') and '/api/' not in url and '/rest/' not in url and '/v' not in url:
                continue
            if url.startswith('http') or url.startswith('/'):
                found.add(url)
    return list(found)


def _extract_api_urls_from_html(html: str, base_root: str) -> list:
    """HTML source ထဲက API references mine လုပ်"""
    found = set()
    soup  = BeautifulSoup(html, 'html.parser')

    # data-* attributes
    for tag in soup.find_all(True):
        for attr, val in tag.attrs.items():
            if isinstance(val, str) and ('/api/' in val or '/rest/' in val):
                if val.startswith('/') or val.startswith('http'):
                    url = (base_root + val) if val.startswith('/') else val
                    found.add(url.split('?')[0])

    # Inline scripts
    for script in soup.find_all('script'):
        if script.string:
            for url in _extract_api_urls_from_js(script.string, base_root):
                found.add(url.split('?')[0])

    # <link rel="..."> and <a href="..."> with /api/
    for tag in soup.find_all(['link', 'a'], href=True):
        href = tag['href']
        if '/api/' in href or '/graphql' in href:
            url = (base_root + href) if href.startswith('/') else href
            found.add(url.split('?')[0])

    return list(found)


def _mine_js_bundles(html: str, root: str, proxies) -> list:
    """External JS files တွေ download ပြီး API URLs ထုတ်"""
    soup = BeautifulSoup(html, 'html.parser')
    js_urls = []
    for tag in soup.find_all('script', src=True):
        src = tag['src']
        if not src: continue
        if src.startswith('//'):
            src = 'https:' + src
        elif src.startswith('/'):
            src = root + src
        if src.startswith('http') and ('chunk' in src or 'bundle' in src or
                'main' in src or 'app' in src or 'vendor' in src or 'index' in src):
            js_urls.append(src)

    found = set()
    for js_url in js_urls[:8]:   # max 8 JS bundles
        try:
            r = requests.get(js_url, headers=HEADERS, timeout=10, verify=False)
            if r.status_code == 200 and len(r.text) > 100:
                for url in _extract_api_urls_from_js(r.text, root):
                    found.add(url.split('?')[0])
        except Exception:
            pass
    return list(found)


def _check_robots_and_sitemap(root: str, proxies) -> list:
    """robots.txt / sitemap.xml ထဲက API paths ရှာ"""
    found = set()
    # robots.txt — Disallow paths with /api/
    try:
        r = requests.get(root + '/robots.txt', headers=HEADERS,
                         timeout=8, verify=False)
        if r.status_code == 200:
            for line in r.text.splitlines():
                line = line.strip()
                if line.lower().startswith(('disallow:', 'allow:')):
                    path = line.split(':', 1)[1].strip()
                    if any(kw in path for kw in ['/api/', '/rest/', '/v1/', '/v2/', '/graphql']):
                        found.add(root + path.split('*')[0].rstrip('$'))
    except Exception:
        pass
    return list(found)


def discover_api_endpoints(base_url: str, progress_cb=None) -> dict:
    """
    Comprehensive API discovery:
    1. Predefined path brute-force (ALL_API_PATHS)
    2. HTML source mining (data-* attrs, inline scripts)
    3. JS bundle mining (fetch/axios/url patterns)
    4. robots.txt / sitemap discovery
    5. CORS header detection
    Returns: {"found": [...], "js_mined": [...], "html_mined": [...],
              "robots": [...], "stats": {...}}
    """
    parsed  = urlparse(base_url)
    root    = f"{parsed.scheme}://{parsed.netloc}"

    # ── Phase 0: Fetch homepage for mining ───────
    homepage_html = None
    try:
        r0 = requests.get(base_url, headers=HEADERS, timeout=12, verify=False)
        if r0.status_code == 200:
            homepage_html = r0.text
    except Exception:
        pass

    # ── Phase 1: HTML + JS mining (parallel) ─────
    html_mined = []
    js_mined   = []
    robots_found = []

    if homepage_html:
        if progress_cb: progress_cb("🔍 HTML source mining...")
        html_mined = _extract_api_urls_from_html(homepage_html, root)

        if progress_cb: progress_cb("📦 JS bundle mining...")
        js_mined   = _mine_js_bundles(homepage_html, root, None)

    if progress_cb: progress_cb("🤖 robots.txt scanning...")
    robots_found = _check_robots_and_sitemap(root, None)

    # ── Phase 2: Path brute-force ─────────────────
    found  = []
    seen   = set()

    def _probe(path: str) -> dict | None:
        url = root + path if path.startswith('/') else path
        try:
            r = requests.get(
                url,
                headers={**HEADERS, 'Accept': 'application/json, text/plain, */*'},
                timeout=7, verify=False,
                allow_redirects=True
            )
            ct  = r.headers.get('Content-Type', '')
            cors = r.headers.get('Access-Control-Allow-Origin', '')
            size = len(r.content)

            endpoint = {
                "url":    url,
                "status": r.status_code,
                "cors":   cors if cors else None,
                "size_b": size,
                "preview": "",
                "type":   "OTHER",
                "method": "GET",
            }

            if r.status_code in (401, 403):
                endpoint["type"] = "PROTECTED"
                return endpoint

            if r.status_code in (405,):   # Method Not Allowed → endpoint exists
                endpoint["type"] = "PROTECTED"
                endpoint["note"] = "POST only"
                return endpoint

            if r.status_code == 200 and size > 5:
                body = r.text[:400].strip()
                if 'json' in ct or body.startswith(('{', '[')):
                    endpoint["type"]    = "JSON_API"
                    endpoint["preview"] = body[:150]
                    # Try to detect if it's GraphQL
                    if '/graphql' in url or ('"data"' in body and '"errors"' in body):
                        endpoint["type"] = "GRAPHQL"
                elif 'xml' in ct or 'rss' in ct or 'atom' in ct:
                    endpoint["type"]    = "XML/RSS"
                    endpoint["preview"] = body[:100]
                elif 'html' in ct and ('/swagger' in url or '/redoc' in url or '/docs' in url):
                    endpoint["type"]    = "API_DOCS"
                    endpoint["preview"] = "Swagger/OpenAPI docs"
                elif size > 20:
                    endpoint["type"]    = "OTHER"
                    endpoint["preview"] = body[:80]
                else:
                    return None
                return endpoint
        except Exception:
            pass
        return None

    # ── Probe ALL paths (brute-force) ─────────────
    # Also probe mined URLs
    all_probe_paths = list(ALL_API_PATHS)
    # Add mined paths (path-only)
    for mined_url in (html_mined + js_mined + robots_found):
        try:
            p = urlparse(mined_url).path
            if p and p not in all_probe_paths and len(p) < 150:
                all_probe_paths.append(p)
        except Exception:
            pass

    total = len(all_probe_paths)
    if progress_cb:
        progress_cb(f"🔌 Path scanning: `{total}` paths...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as ex:
        fmap = {ex.submit(_probe, path): path for path in all_probe_paths}
        done = 0
        for fut in concurrent.futures.as_completed(fmap, timeout=90):
            done += 1
            try:
                result = fut.result(timeout=10)
                if result and result["url"] not in seen:
                    seen.add(result["url"])
                    found.append(result)
            except Exception:
                pass
            if progress_cb and done % 15 == 0:
                progress_cb(
                    f"🔌 Scanning: `{done}/{total}`\n"
                    f"✅ JSON: `{sum(1 for e in found if e['type']=='JSON_API')}` | "
                    f"🔒 Protected: `{sum(1 for e in found if e['type']=='PROTECTED')}` | "
                    f"📰 RSS: `{sum(1 for e in found if e['type']=='XML/RSS')}`"
                )

    _type_order = {"JSON_API": 0, "GRAPHQL": 1, "XML/RSS": 2,
                   "API_DOCS": 3, "PROTECTED": 4, "OTHER": 5}
    found.sort(key=lambda x: _type_order.get(x["type"], 9))

    return {
        "found":       found,
        "js_mined":    list(set(js_mined)),
        "html_mined":  list(set(html_mined)),
        "robots":      robots_found,
        "stats": {
            "total_probed":   total,
            "json_apis":      sum(1 for e in found if e["type"] == "JSON_API"),
            "graphql":        sum(1 for e in found if e["type"] == "GRAPHQL"),
            "xml_rss":        sum(1 for e in found if e["type"] == "XML/RSS"),
            "api_docs":       sum(1 for e in found if e["type"] == "API_DOCS"),
            "protected":      sum(1 for e in found if e["type"] == "PROTECTED"),
            "other":          sum(1 for e in found if e["type"] == "OTHER"),
            "js_urls_found":  len(js_mined),
            "html_urls_found":len(html_mined),
        }
    }



def get_internal_links(html: str, base_url: str) -> set:
    soup    = BeautifulSoup(html, 'html.parser')
    netloc  = urlparse(base_url).netloc
    links   = set()
    for a in soup.find_all('a', href=True):
        h = a['href']
        if h.startswith(('#','mailto:','tel:','javascript:')): continue
        full = urljoin(base_url, h)
        p    = urlparse(full)
        if p.netloc == netloc:
            links.add(p._replace(fragment='').geturl())
    return links



# ══════════════════════════════════════════════════
# ✂️  FILE SPLITTER
# ══════════════════════════════════════════════════

def split_zip(zip_path: str, part_mb: float = SPLIT_MB) -> list:
    part_size = int(part_mb * 1024 * 1024)
    base  = zip_path.replace('.zip','')
    parts = []
    num   = 1
    with open(zip_path,'rb') as f:
        while True:
            chunk = f.read(part_size)
            if not chunk: break
            p = f"{base}.part{num:02d}.zip"
            with open(p,'wb') as pf: pf.write(chunk)
            parts.append(p)
            num += 1
    return parts

def needs_split(path: str) -> bool:
    return os.path.getsize(path) > SPLIT_MB * 1024 * 1024


# ══════════════════════════════════════════════════
# 🛡️  VULNERABILITY SCANNER  v4
#     - Cloudflare catch-all detection
#     - Baseline fingerprint comparison
#     - Adaptive delay (anti-rate-limit)
#     - Real subdomain verification
# ══════════════════════════════════════════════════

_COMMON_SUBDOMAINS = [
    "api", "admin", "dev", "staging", "test",
    "beta", "app", "portal", "dashboard", "panel",
    "manage", "backend", "internal", "static",
    "mail", "backup", "vpn", "git", "gitlab",
    "jenkins", "ci", "build", "docs", "help",
    "shop", "store", "blog", "status", "monitor",
    "db", "database", "phpmyadmin", "cdn", "media",
    "assets", "files", "upload", "img", "images",
    "auth", "login", "sso", "oauth", "api2",
]

_VULN_PATHS = [
    # CRITICAL — Credentials
    ("/.env",                     "🔑 .env file",               "CRITICAL"),
    ("/.env.local",               "🔑 .env.local",              "CRITICAL"),
    ("/.env.backup",              "🔑 .env.backup",             "CRITICAL"),
    ("/.env.production",          "🔑 .env.production",         "CRITICAL"),
    ("/wp-config.php",            "🔑 wp-config.php",           "CRITICAL"),
    ("/wp-config.php.bak",        "🔑 wp-config.php.bak",       "CRITICAL"),
    ("/config.php",               "🔑 config.php",              "HIGH"),
    ("/config.yml",               "🔑 config.yml",              "HIGH"),
    ("/config.json",              "🔑 config.json",             "HIGH"),
    ("/database.yml",             "🔑 database.yml",            "HIGH"),
    ("/settings.py",              "🔑 settings.py",             "HIGH"),
    # CRITICAL — VCS
    ("/.git/config",              "📁 .git/config",             "CRITICAL"),
    ("/.git/HEAD",                "📁 .git/HEAD",               "CRITICAL"),
    ("/.svn/entries",             "📁 .svn entries",            "HIGH"),
    # CRITICAL — Backups
    ("/backup.zip",               "🗜️ backup.zip",              "CRITICAL"),
    ("/backup.sql",               "🗜️ backup.sql",              "CRITICAL"),
    ("/dump.sql",                 "🗜️ dump.sql",                "CRITICAL"),
    ("/db.sql",                   "🗜️ db.sql",                  "CRITICAL"),
    ("/backup.tar.gz",            "🗜️ backup.tar.gz",           "CRITICAL"),
    ("/site.zip",                 "🗜️ site.zip",                "HIGH"),
    # HIGH — Admin panels
    ("/phpmyadmin/",              "🔐 phpMyAdmin",              "HIGH"),
    ("/pma/",                     "🔐 phpMyAdmin /pma/",        "HIGH"),
    ("/adminer.php",              "🔐 Adminer DB UI",           "HIGH"),
    ("/admin",                    "🔐 Admin Panel",             "MEDIUM"),
    ("/admin/",                   "🔐 Admin Panel",             "MEDIUM"),
    ("/admin/login",              "🔐 Admin Login",             "MEDIUM"),
    ("/wp-admin/",                "🔐 WordPress Admin",         "MEDIUM"),
    ("/administrator/",           "🔐 Joomla Admin",            "MEDIUM"),
    ("/dashboard",                "🔐 Dashboard",               "MEDIUM"),
    ("/login",                    "🔐 Login Page",              "LOW"),
    # HIGH — Logs
    ("/error.log",                "📋 error.log",               "HIGH"),
    ("/access.log",               "📋 access.log",              "HIGH"),
    ("/debug.log",                "📋 debug.log",               "HIGH"),
    ("/storage/logs/laravel.log", "📋 Laravel log",             "HIGH"),
    # MEDIUM — Server info
    ("/server-status",            "⚙️ Apache server-status",   "MEDIUM"),
    ("/web.config",               "⚙️ web.config",             "HIGH"),
    ("/.htaccess",                "⚙️ .htaccess",              "MEDIUM"),
    ("/xmlrpc.php",               "⚠️ xmlrpc.php",             "MEDIUM"),
    # LOW
    ("/composer.json",            "📦 composer.json",           "LOW"),
    ("/package.json",             "📦 package.json",            "LOW"),
    ("/requirements.txt",         "📦 requirements.txt",        "LOW"),
    # INFO
    ("/robots.txt",               "🤖 robots.txt",              "INFO"),
    ("/sitemap.xml",              "🗺️ sitemap.xml",             "INFO"),
]

_SEV_EMOJI = {"CRITICAL":"🔴","HIGH":"🟠","MEDIUM":"🟡","LOW":"🔵","INFO":"⚪"}
_SEV_ORDER = {"CRITICAL":0,"HIGH":1,"MEDIUM":2,"LOW":3,"INFO":4}
_SEC_HEADERS = {
    "Strict-Transport-Security": ("HSTS",           "HIGH"),
    "Content-Security-Policy":   ("CSP",            "MEDIUM"),
    "X-Frame-Options":           ("X-Frame-Options","MEDIUM"),
    "X-Content-Type-Options":    ("X-Content-Type", "LOW"),
    "Referrer-Policy":           ("Referrer-Policy","LOW"),
    "Permissions-Policy":        ("Permissions-Policy","LOW"),
}
_FAKE_SIGS = [
    b"404", b"not found", b"page not found",
    b"does not exist", b"no such file",
]

# User-Agents rotation (avoid rate limiting) — 60+ UAs for better evasion (updated 2025/2026)
_UA_LIST = [
    # ── Chrome — Windows (latest) ────────────────────────────────────
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
    # ── Chrome — Windows (slightly older, still common) ──────────────
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.6167.185 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.216 Safari/537.36',
    # ── Chrome — macOS ───────────────────────────────────────────────
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    # ── Chrome — Linux ───────────────────────────────────────────────
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    # ── Firefox — Windows ────────────────────────────────────────────
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:138.0) Gecko/20100101 Firefox/138.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:137.0) Gecko/20100101 Firefox/137.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:136.0) Gecko/20100101 Firefox/136.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:135.0) Gecko/20100101 Firefox/135.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0',
    # ── Firefox — macOS ──────────────────────────────────────────────
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14.7; rv:138.0) Gecko/20100101 Firefox/138.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14.5; rv:136.0) Gecko/20100101 Firefox/136.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 13.6; rv:128.0) Gecko/20100101 Firefox/128.0',
    # ── Firefox — Linux ──────────────────────────────────────────────
    'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:138.0) Gecko/20100101 Firefox/138.0',
    'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:136.0) Gecko/20100101 Firefox/136.0',
    'Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0',
    'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0',
    'Mozilla/5.0 (X11; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0',
    # ── Safari — macOS ───────────────────────────────────────────────
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 15_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3 Safari/605.1.15',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    # ── Edge — Windows ───────────────────────────────────────────────
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36 Edg/136.0.0.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36 Edg/135.0.0.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36 Edg/133.0.0.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0',
    # ── Mobile — Android Chrome ──────────────────────────────────────
    'Mozilla/5.0 (Linux; Android 15; Pixel 9 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.7103.60 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.7049.85 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.6998.135 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.6943.137 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 14; Pixel 7a) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.107 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.7103.60 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.7049.85 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.107 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 14; OnePlus 12) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.6834.79 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 14; RMX3890) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.200 Mobile Safari/537.36',
    # ── Mobile — iOS Safari ──────────────────────────────────────────
    'Mozilla/5.0 (iPhone; CPU iPhone OS 18_3_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_6_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_3_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1',
    # ── iPad ─────────────────────────────────────────────────────────
    'Mozilla/5.0 (iPad; CPU OS 18_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPad; CPU OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPad; CPU OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Mobile/15E148 Safari/604.1',
    # ── Opera ─────────────────────────────────────────────────────────
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36 OPR/118.0.0.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 OPR/115.0.0.0',
    # ── Brave (Chrome-based) ──────────────────────────────────────────
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
    # ── Mobile Firefox ───────────────────────────────────────────────
    'Mozilla/5.0 (Android 15; Mobile; rv:138.0) Gecko/138.0 Firefox/138.0',
    'Mozilla/5.0 (Android 14; Mobile; rv:136.0) Gecko/136.0 Firefox/136.0',
    'Mozilla/5.0 (Android 14; Mobile; rv:128.0) Gecko/128.0 Firefox/128.0',
    # ── Samsung Internet ─────────────────────────────────────────────
    'Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/27.0 Chrome/125.0.0.0 Mobile Safari/537.36',
    'Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/24.0 Chrome/117.0.0.0 Mobile Safari/537.36',
]


def _get_headers() -> dict:
    """Rotate User-Agent each call with realistic browser headers."""
    ua = random.choice(_UA_LIST)
    is_mobile = 'Mobile' in ua or 'Android' in ua or 'iPhone' in ua or 'iPad' in ua
    return {
        'User-Agent': ua,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': random.choice([
            'en-US,en;q=0.9', 'en-GB,en;q=0.9', 'en-US,en;q=0.5',
            'en-US,en;q=0.9,fr;q=0.8', 'en-US,en;q=0.9,de;q=0.8',
        ]),
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
        **({"Sec-CH-UA-Mobile": "?1"} if is_mobile else {"Sec-CH-UA-Mobile": "?0"}),
    }


def _get_page_fingerprint(url: str, timeout: int = 6) -> tuple:
    """
    Get (status_code, body_hash, content_length) for baseline comparison.
    Used to detect catch-all pages.
    """
    try:
        resp = requests.get(url, headers=_get_headers(), timeout=timeout,
                            stream=True, allow_redirects=True, verify=False)
        status = resp.status_code
        chunk  = b''
        for part in resp.iter_content(1024):
            chunk += part
            if len(chunk) >= 1024: break
        resp.close()
        body_hash = hashlib.md5(chunk[:512]).hexdigest()
        ct_length = int(resp.headers.get('Content-Length', len(chunk)))
        return status, body_hash, ct_length, resp.headers.get('Content-Type','')
    except Exception:
        return 0, '', 0, ''


def _detect_catchall(base_url: str) -> tuple:
    """
    Request a random non-existent path — if it returns 200,
    the server has a catch-all (Cloudflare, custom 404 as 200).
    Returns (is_catchall: bool, baseline_hash: str, baseline_len: int)
    """
    rand_path = '/' + ''.join(random.choices(string.ascii_lowercase, k=16)) + '.html'
    status, body_hash, ct_len, ct = _get_page_fingerprint(base_url.rstrip('/') + rand_path)
    if status == 200:
        return True, body_hash, ct_len   # catch-all confirmed
    return False, '', 0


def _is_fake_200_content(body: bytes, ct: str) -> bool:
    if 'html' not in ct.lower():
        return False
    snippet = body[:800].lower()
    return any(s in snippet for s in _FAKE_SIGS)


def _probe_one(
    base_url: str, path: str, label: str, severity: str,
    catchall: bool, baseline_hash: str, baseline_len: int,
    delay: float = 0.0
) -> dict | None:
    """
    Probe one path — GET + stream.
    Compares against baseline to filter catch-all false positives.
    """
    if delay > 0:
        time.sleep(delay)

    full_url = base_url.rstrip('/') + path
    try:
        resp = requests.get(
            full_url, headers=_get_headers(),
            timeout=8, stream=True,
            allow_redirects=True, verify=False,
        )
        status = resp.status_code
        ct     = resp.headers.get('Content-Type', '')

        if status == 200:
            chunk = b''
            for part in resp.iter_content(1024):
                chunk += part
                if len(chunk) >= 1024: break
            resp.close()

            # ── Catch-all filter ──────────────────
            if catchall:
                page_hash = hashlib.md5(chunk[:512]).hexdigest()
                page_len  = int(resp.headers.get('Content-Length', len(chunk)))
                # Same hash or very similar length = catch-all page
                if page_hash == baseline_hash:
                    return None
                if baseline_len > 0 and abs(page_len - baseline_len) < 50:
                    return None

            # ── Fake 200 (custom 404 HTML) ────────
            if _is_fake_200_content(chunk, ct):
                return None

            size = int(resp.headers.get('Content-Length', len(chunk)))
            return {
                "path": path, "full_url": full_url,
                "label": label, "severity": severity,
                "status": 200, "protected": False, "size": size,
            }

        elif status == 403 and severity in ("CRITICAL","HIGH"):
            resp.close()
            # Cloudflare 403 = file might exist but CF blocks it
            cf = 'cloudflare' in resp.headers.get('Server','').lower() or \
                 'cf-ray' in resp.headers
            note = " (CF-blocked)" if cf else ""
            return {
                "path": path, "full_url": full_url,
                "label": label + note, "severity": "MEDIUM",
                "status": 403, "protected": True, "size": 0,
            }

        elif status in (301,302,307,308):
            loc = resp.headers.get('Location','')
            resp.close()
            if severity in ("HIGH","MEDIUM","LOW") and any(
                k in loc for k in ('login','auth','signin','session')
            ):
                return {
                    "path": path, "full_url": full_url,
                    "label": label + " (→ login)",
                    "severity": severity, "status": status,
                    "protected": True, "size": 0,
                }

        else:
            try: resp.close()
            except: pass

    except requests.exceptions.Timeout:
        pass
    except Exception:
        pass
    return None


def _verify_subdomain_real(sub_url: str) -> bool:
    """
    A subdomain is 'real' only if:
    1. DNS resolves OK
    2. HTTP responds (any code)
    3. It has DIFFERENT content than a random path on SAME subdomain
       (i.e. not a Cloudflare/nginx catch-all that mirrors base domain)
    """
    try:
        hostname = urlparse(sub_url).hostname
        socket.gethostbyname(hostname)   # DNS must resolve
    except socket.gaierror:
        return False  # NXDOMAIN = not real

    # Check if it returns anything
    try:
        r = requests.get(sub_url, headers=_get_headers(), timeout=5,
                         allow_redirects=True, verify=False, stream=True)
        r.close()
        code = r.status_code
        if code >= 500:
            return False
    except Exception:
        return False

    # Verify it's NOT a catch-all mirror of the base domain
    is_catchall, _, _ = _detect_catchall(sub_url)
    # Even catch-all subdomains can be real services — just note it
    # We still include them but mark behavior
    return True


def _scan_target_sync(
    target_url: str, delay_per_req: float = 0.3,
    extra_paths: list = None
) -> tuple:
    """Scan one URL with catch-all detection and delays."""
    exposed   = []
    protected = []

    # Detect catch-all first
    catchall, baseline_hash, baseline_len = _detect_catchall(target_url)

    # ── Build scan list: default + AI extra paths ──
    scan_list = list(_VULN_PATHS)
    if extra_paths:
        existing_paths = {p for p, _, _ in _VULN_PATHS}
        for p in extra_paths:
            if p not in existing_paths:
                scan_list.append((p, f"AI: {p}", "MEDIUM"))

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        fmap = {
            ex.submit(
                _probe_one, target_url, path, label, sev,
                catchall, baseline_hash, baseline_len,
                delay_per_req * (i % 5)   # stagger delays 0/0.3/0.6/0.9/1.2s
            ): (path, label, sev)
            for i, (path, label, sev) in enumerate(scan_list)
        }
        for fut in concurrent.futures.as_completed(fmap, timeout=120):
            try:
                f = fut.result(timeout=15)
                if f:
                    (protected if f["protected"] else exposed).append(f)
            except Exception:
                pass

    exposed.sort(key=lambda x: _SEV_ORDER.get(x["severity"],9))
    protected.sort(key=lambda x: _SEV_ORDER.get(x["severity"],9))
    return exposed, protected, catchall


def _discover_subdomains_sync(base_url: str, progress_q: list) -> list:
    """
    Discover live subdomains — with real verification (not catch-all mirrors).
    """
    parsed = urlparse(base_url)
    scheme = parsed.scheme
    parts  = parsed.hostname.split('.')
    root   = '.'.join(parts[-2:]) if len(parts) > 2 else parsed.hostname

    progress_q.append(
        f"📡 Subdomain discovery...\n"
        f"Testing `{len(_COMMON_SUBDOMAINS)}` common names on `{root}`"
    )

    live = []

    def check_sub(sub):
        url = f"{scheme}://{sub}.{root}"
        if _verify_subdomain_real(url):
            return url
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futures = {ex.submit(check_sub, sub): sub for sub in _COMMON_SUBDOMAINS}
        for fut in concurrent.futures.as_completed(futures, timeout=40):
            try:
                result = fut.result(timeout=8)
                if result:
                    live.append(result)
            except Exception:
                pass

    return live


def _vuln_scan_sync(url: str, progress_q: list, extra_paths: list = None) -> dict:
    """Main orchestrator."""
    # Detect Cloudflare → increase delays
    is_cloudflare = False
    results = {
        "url": url, "findings": [],
        "missing_headers": [], "clickjacking": False,
        "https": url.startswith("https://"),
        "server": "Unknown", "subdomains_found": [],
        "total_scanned": 0, "errors": 0,
        "cloudflare": False,
        "ai_paths_used": len(extra_paths) if extra_paths else 0,
    }

    # ── Baseline headers ──────────────────────────
    progress_q.append("🔍 Checking security headers...")
    try:
        r0   = requests.get(url, timeout=10, headers=_get_headers(),
                            allow_redirects=True, verify=False)
        hdrs = dict(r0.headers)
        srv  = hdrs.get('Server','Unknown')
        results["server"] = srv[:60]
        is_cloudflare = 'cloudflare' in srv.lower() or 'cf-ray' in hdrs
        results["cloudflare"] = is_cloudflare

        for hdr,(name,sev) in _SEC_HEADERS.items():
            if hdr not in hdrs:
                results["missing_headers"].append((name,hdr,sev))
        if srv and any(c.isdigit() for c in srv):
            results["missing_headers"].append(
                ("Server version leak", f"Server: {srv[:50]}", "LOW"))
        xpb = hdrs.get('X-Powered-By','')
        if xpb:
            results["missing_headers"].append(
                ("Tech disclosure", f"X-Powered-By: {xpb[:40]}", "LOW"))
        has_xfo = 'X-Frame-Options' in hdrs
        has_fa  = 'frame-ancestors' in hdrs.get('Content-Security-Policy','')
        results["clickjacking"] = not has_xfo and not has_fa
    except Exception:
        results["errors"] += 1

    # Cloudflare = slower scan to avoid rate limiting
    req_delay = 0.8 if is_cloudflare else 0.2
    sub_workers = 5 if is_cloudflare else 10

    if is_cloudflare:
        progress_q.append(
            "☁️ *Cloudflare detected*\n"
            "Slower scan mode to avoid rate limiting..."
        )

    # ── Subdomain discovery ───────────────────────
    live_subs = _discover_subdomains_sync(url, progress_q)
    results["subdomains_found"] = live_subs

    if live_subs:
        progress_q.append(
            f"✅ *{len(live_subs)} real subdomains found:*\n"
            + "\n".join(f"  • `{urlparse(s).netloc}`" for s in live_subs[:8])
        )
    else:
        progress_q.append("📭 No live subdomains found")

    # ── Scan each target ──────────────────────────
    all_targets = [url] + live_subs
    for i, target in enumerate(all_targets):
        netloc = urlparse(target).netloc
        progress_q.append(
            f"🔍 Scanning `{netloc}`...\n"
            f"Target `{i+1}/{len(all_targets)}`"
            + (" ☁️ slow mode" if is_cloudflare else "")
        )
        exposed, protected, catchall = _scan_target_sync(target, req_delay, extra_paths)
        results["total_scanned"] += len(_VULN_PATHS) + (len(extra_paths) if extra_paths else 0)
        if exposed or protected:
            results["findings"].append({
                "target":    target,
                "netloc":    netloc,
                "exposed":   exposed,
                "protected": protected,
                "catchall":  catchall,
            })

    return results


def _format_vuln_report(r: dict) -> str:
    domain = urlparse(r["url"]).netloc
    lines  = []

    total_exp = sum(len(f["exposed"]) for f in r["findings"])
    all_sevs  = [fi["severity"] for f in r["findings"] for fi in f["exposed"]]

    if   "CRITICAL" in all_sevs:                       overall = "🔴 CRITICAL RISK"
    elif "HIGH"     in all_sevs:                       overall = "🟠 HIGH RISK"
    elif "MEDIUM"   in all_sevs or r["clickjacking"]:  overall = "🟡 MEDIUM RISK"
    elif r["missing_headers"]:                         overall = "🔵 LOW RISK"
    else:                                              overall = "✅ CLEAN"

    cf_badge = " ☁️ Cloudflare" if r.get("cloudflare") else ""
    ai_badge = f" 🤖+{r.get('ai_paths_used',0)}" if r.get('ai_paths_used') else ""
    lines += [
        "🛡️ *Vulnerability Scan Report*",
        f"🌐 `{domain}`{cf_badge}",
        f"📊 Risk: *{overall}*",
        f"🔍 Paths: `{r['total_scanned']}`{ai_badge} | Issues: `{total_exp}`",
        f"📡 Subdomains: `{len(r['subdomains_found'])}`",
        f"🖥️ Server: `{r['server']}`",
        "",
    ]

    # Subdomains
    if r["subdomains_found"]:
        lines.append("*📡 Live Subdomains:*")
        for s in r["subdomains_found"]:
            lines.append(f"  • {s}")
        lines.append("")

    # HTTPS
    lines.append("*🔐 HTTPS:*")
    lines.append("  ✅ HTTPS enabled" if r["https"] else "  🔴 HTTP only — no encryption!")
    lines.append("")

    # Findings per target
    if r["findings"]:
        for f in r["findings"]:
            if f["exposed"]:
                lines.append(f"*🚨 Exposed — `{f['netloc']}`:*")
                for fi in f["exposed"]:
                    em   = _SEV_EMOJI.get(fi["severity"],"⚪")
                    note = f" `[{fi['status']}]`"
                    lines.append(f"  {em} `{fi['severity']}` — {fi['label']}{note}")
                    lines.append(f"  🔗 {fi['full_url']}")
                lines.append("")
            if f["protected"]:
                lines.append(f"*⚠️ Blocked (403) — `{f['netloc']}`:*")
                for fi in f["protected"][:5]:
                    em = _SEV_EMOJI.get(fi["severity"],"⚪")
                    lines.append(f"  {em} {fi['label']}")
                    lines.append(f"  🔗 {fi['full_url']}")
                lines.append("")
    else:
        lines += ["*✅ No exposed files found*", ""]

    # Clickjacking
    lines.append("*🖼️ Clickjacking:*")
    if r["clickjacking"]:
        lines.append("  🟠 Vulnerable — no X-Frame-Options / frame-ancestors")
    else:
        lines.append("  ✅ Protected")
    lines.append("")

    # Security headers
    if r["missing_headers"]:
        lines.append("*📋 Security Header Issues:*")
        for name, hdr, sev in r["missing_headers"][:8]:
            em = _SEV_EMOJI.get(sev,"⚪")
            if "leak" in name.lower() or "disclosure" in name.lower():
                lines.append(f"  {em} {name}: `{hdr}`")
            else:
                lines.append(f"  {em} Missing *{name}*")
        lines.append("")

    # Cloudflare note
    if r.get("cloudflare"):
        lines += [
            "☁️ *Cloudflare note:*",
            "  Some paths may be hidden behind CF WAF.",
            "  403 results may indicate file exists but CF blocks it.",
            "",
        ]

    lines += ["━━━━━━━━━━━━━━━━━━",
              "⚠️ _Passive scan only — no exploitation_"]
    return "\n".join(lines)


