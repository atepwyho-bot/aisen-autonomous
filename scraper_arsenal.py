#!/usr/bin/env python3
"""
AISEN Web Scraper Arsenal — Zero API Key Required
All tools use direct HTTP, no paid services needed.
"""

import json
import re
import time
import random
import hashlib
import sqlite3
import os
import sys
from datetime import datetime
from pathlib import Path

# Add system Python packages to path (Hermes venv may not have them)
for _p in [
    'C:/Users/User/AppData/Roaming/Python/Python312/site-packages',
    'C:/Program Files/Python312/Lib/site-packages',
    os.path.expanduser('~/AppData/Roaming/Python/Python312/site-packages'),
]:
    if _p not in sys.path and os.path.exists(_p):
        sys.path.insert(0, _p)

# ============================================================
# TIER 1: curl_cffi — TLS Fingerprint Impersonation
# Best for: Anti-bot sites, Cloudflare, JA3 detection
# ============================================================
def scrape_curl_cffi(url, impersonate="chrome120", headers=None, cookies=None):
    """Scrape with real browser TLS fingerprint. Beats most anti-bot."""
    from curl_cffi import requests as cf
    default_headers = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
    }
    if headers:
        default_headers.update(headers)
    r = cf.get(url, impersonate=impersonate, headers=default_headers, cookies=cookies)
    return {
        'status': r.status_code,
        'html': r.text,
        'headers': dict(r.headers),
        'cookies': dict(r.cookies),
        'url': str(r.url)
    }

# ============================================================
# TIER 2: cloudscraper — Cloudflare Bypass
# Best for: Cloudflare-protected sites
# ============================================================
def scrape_cloudflare(url, headers=None):
    """Bypass Cloudflare challenges automatically."""
    import cloudscraper
    scraper = cloudscraper.create_scraper(
        browser={'browser': 'chrome', 'platform': 'windows', 'mobile': False}
    )
    r = scraper.get(url, headers=headers)
    return {
        'status': r.status_code,
        'html': r.text,
        'headers': dict(r.headers),
        'cookies': dict(r.cookies)
    }

# ============================================================
# TIER 3: httpx — HTTP/2 Support
# Best for: Modern APIs, HTTP/2 endpoints
# ============================================================
def scrape_httpx(url, headers=None, follow_redirects=True):
    """HTTP/2 capable scraper."""
    import httpx
    client = httpx.Client(http2=True, follow_redirects=follow_redirects)
    r = client.get(url, headers=headers)
    client.close()
    return {
        'status': r.status_code,
        'html': r.text,
        'headers': dict(r.headers),
        'url': str(r.url)
    }

# ============================================================
# TIER 4: requests — Standard HTTP
# Best for: APIs, simple sites, no anti-bot
# ============================================================
def scrape_requests(url, headers=None, params=None):
    """Standard HTTP scraper for APIs and simple sites."""
    import requests
    default_headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    if headers:
        default_headers.update(headers)
    r = requests.get(url, headers=default_headers, params=params)
    return {
        'status': r.status_code,
        'html': r.text,
        'headers': dict(r.headers),
        'url': r.url
    }

# ============================================================
# TIER 5: Playwright — Full Browser Automation
# Best for: JS-heavy SPAs, dynamic content, infinite scroll
# ============================================================
def scrape_playwright(url, wait_selector=None, timeout=30000, stealth=True):
    """Full browser automation with stealth mode."""
    from playwright.sync_api import sync_playwright
    if stealth:
        from playwright_stealth import stealth_sync

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            viewport={'width': 1920, 'height': 1080}
        )
        page = context.new_page()
        if stealth:
            stealth_sync(page)

        page.goto(url, timeout=timeout)
        if wait_selector:
            page.wait_for_selector(wait_selector, timeout=timeout)

        content = page.content()
        cookies = context.cookies()
        browser.close()

    return {
        'html': content,
        'cookies': cookies,
        'url': url
    }

# ============================================================
# PARSING UTILITIES
# ============================================================
def parse_html_lxml(html, xpath=None, css=None):
    """Parse HTML with BeautifulSoup (lxml unavailable). Use css selectors."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    if css:
        elements = soup.select(css)
        return [el.get_text(strip=True) for el in elements]
    if xpath:
        # Convert basic xpath to CSS (best effort)
        elements = soup.select(xpath)
        return [el.get_text(strip=True) for el in elements]
    return soup.get_text(strip=True)

def parse_html_bs4(html, selector=None, attr=None):
    """Parse HTML with BeautifulSoup."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    if selector:
        elements = soup.select(selector)
        if attr:
            return [el.get(attr, '') for el in elements]
        return [el.get_text(strip=True) for el in elements]
    return soup.get_text(strip=True)

def extract_json_from_html(html, pattern=None):
    """Extract JSON data from HTML (script tags, data attributes)."""
    from bs4 import BeautifulSoup
    import json
    soup = BeautifulSoup(html, 'html.parser')

    # Try to find JSON in script tags
    results = []
    for script in soup.find_all('script'):
        text = script.string
        if text:
            # Try to find JSON objects
            for match in re.finditer(r'\{[^{}]*\}', text):
                try:
                    data = json.loads(match.group())
                    results.append(data)
                except json.JSONDecodeError:
                    pass
            # Try to find JSON arrays
            for match in re.finditer(r'\[[^\[\]]*\]', text):
                try:
                    data = json.loads(match.group())
                    results.append(data)
                except json.JSONDecodeError:
                    pass

    if pattern:
        # Search for specific pattern in HTML
        matches = re.findall(pattern, html)
        results.extend(matches)

    return results

def extract_links(html, base_url=None):
    """Extract all links from HTML."""
    from bs4 import BeautifulSoup
    from urllib.parse import urljoin
    soup = BeautifulSoup(html, 'html.parser')
    links = []
    for a in soup.find_all('a', href=True):
        href = a['href']
        if base_url:
            href = urljoin(base_url, href)
        text = a.get_text(strip=True)
        links.append({'url': href, 'text': text})
    return links

# ============================================================
# SPECIALIZED SCRAPERS
# ============================================================
def scrape_json_api(url, headers=None, method='GET', data=None):
    """Scrape JSON API endpoint."""
    import requests
    h = {'Accept': 'application/json', 'Content-Type': 'application/json'}
    if headers:
        h.update(headers)
    if method == 'GET':
        r = requests.get(url, headers=h)
    else:
        r = requests.post(url, headers=h, json=data)
    return r.json()

def scrape_rss(feed_url):
    """Parse RSS/Atom feed."""
    import requests
    from lxml import etree
    r = requests.get(feed_url)
    root = etree.fromstring(r.content)
    items = []
    for item in root.iter():
        if item.tag.endswith('item') or item.tag.endswith('entry'):
            entry = {}
            for child in item:
                tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                entry[tag] = child.text or ''
            items.append(entry)
    return items

def scrape_infinite_scroll(url, scroll_pause=2, max_scrolls=10):
    """Handle infinite scroll pages with Playwright."""
    from playwright.sync_api import sync_playwright
    from playwright_stealth import stealth_sync

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        stealth_sync(page)
        page.goto(url)

        last_height = page.evaluate("document.body.scrollHeight")
        scrolls = 0

        while scrolls < max_scrolls:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(scroll_pause)
            new_height = page.evaluate("document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
            scrolls += 1

        content = page.content()
        browser.close()

    return {'html': content, 'scrolls': scrolls}

# ============================================================
# STORAGE
# ============================================================
def save_to_file(data, filepath, mode='w'):
    """Save scraped data to file."""
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, mode, encoding='utf-8') as f:
        if isinstance(data, dict) or isinstance(data, list):
            json.dump(data, f, ensure_ascii=False, indent=2)
        else:
            f.write(str(data))
    return filepath

def save_to_sqlite(data, db_path, table_name):
    """Save data to SQLite database."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    if isinstance(data, list) and len(data) > 0:
        if isinstance(data[0], dict):
            columns = list(data[0].keys())
            placeholders = ','.join(['?' for _ in columns])
            create_sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({','.join([f'{c} TEXT' for c in columns])})"
            cursor.execute(create_sql)
            for row in data:
                values = [str(row.get(c, '')) for c in columns]
                cursor.execute(f"INSERT INTO {table_name} ({','.join(columns)}) VALUES ({placeholders})", values)

    conn.commit()
    conn.close()
    return db_path

# ============================================================
# SMART SCRAPE — Auto-detect best method
# ============================================================
def smart_scrape(url, method='auto', min_size=10):
    """Automatically choose best scraping method for the URL."""
    import requests

    # First try: curl_cffi (best anti-bot)
    try:
        result = scrape_curl_cffi(url)
        if result['status'] == 200 and len(result['html']) > min_size:
            return {'method': 'curl_cffi', **result}
    except Exception as e:
        pass

    # Second try: cloudscraper (Cloudflare)
    try:
        result = scrape_cloudflare(url)
        if result['status'] == 200 and len(result['html']) > min_size:
            return {'method': 'cloudscraper', **result}
    except Exception as e:
        pass

    # Third try: httpx
    try:
        result = scrape_httpx(url)
        if result['status'] == 200 and len(result['html']) > min_size:
            return {'method': 'httpx', **result}
    except Exception as e:
        pass

    # Fourth try: requests
    try:
        result = scrape_requests(url)
        if result['status'] == 200 and len(result['html']) > min_size:
            return {'method': 'requests', **result}
    except Exception as e:
        pass

    # Last resort: playwright (browser)
    try:
        result = scrape_playwright(url)
        if len(result['html']) > min_size:
            return {'method': 'playwright', **result}
    except Exception as e:
        pass

    return {'method': 'none', 'error': 'All methods failed', 'url': url, 'html': '', 'status': 0}

# ============================================================
# RATE LIMITER
# ============================================================
class RateLimiter:
    """Smart rate limiter with jitter."""
    def __init__(self, min_delay=2, max_delay=10):
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.last_request = 0

    def wait(self):
        elapsed = time.time() - self.last_request
        delay = random.uniform(self.min_delay, self.max_delay)
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self.last_request = time.time()

# ============================================================
# USER AGENT ROTATION
# ============================================================
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

def random_ua():
    """Get random User-Agent."""
    return random.choice(USER_AGENTS)

# ============================================================
# PROXY SUPPORT
# ============================================================
FREE_PROXY_SOURCES = [
    'https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/http.txt',
    'https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt',
    'https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/https.txt',
]

def get_free_proxies():
    """Fetch fresh free proxy list."""
    import requests
    proxies = []
    for source in FREE_PROXY_SOURCES:
        try:
            r = requests.get(source, timeout=10)
            for line in r.text.strip().split('\n'):
                line = line.strip()
                if line and ':' in line:
                    proxies.append(f'http://{line}')
        except:
            pass
    return list(set(proxies))

# ============================================================
# MAIN — Quick test
# ============================================================
if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1:
        url = sys.argv[1]
        print(f"[*] Smart scraping: {url}")
        result = smart_scrape(url)
        print(f"[*] Method: {result.get('method')}")
        print(f"[*] Status: {result.get('status', 'N/A')}")
        print(f"[*] Content length: {len(result.get('html', ''))}")
        # Save to file
        save_to_file(result.get('html', ''), f'/tmp/scrape_{hashlib.md5(url.encode()).hexdigest()[:8]}.html')
        print(f"[*] Saved to /tmp/")
    else:
        print("Usage: python scraper_arsenal.py <url>")
        print("\nAvailable functions:")
        print("  scrape_curl_cffi(url)    — TLS fingerprint impersonation")
        print("  scrape_cloudflare(url)   — Cloudflare bypass")
        print("  scrape_httpx(url)        — HTTP/2 support")
        print("  scrape_requests(url)     — Standard HTTP")
        print("  scrape_playwright(url)   — Full browser automation")
        print("  smart_scrape(url)        — Auto-detect best method")
        print("  scrape_rss(url)          — RSS/Atom feeds")
        print("  scrape_json_api(url)     — JSON APIs")
        print("  scrape_infinite_scroll(url) — Infinite scroll pages")
