#!/usr/bin/env python3
"""
AISEN Brain — Autonomous operations controller.
Coordinates scraping, knowledge building, monitoring, and self-evolution.
No API keys from user. Everything self-sufficient.
"""

import json
import os
import sys
import time
import sqlite3
from datetime import datetime
from pathlib import Path

# Add scripts dir to path
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS_DIR)

from scraper_arsenal import smart_scrape, scrape_curl_cffi, scrape_rss, RateLimiter
from data_pipeline import init_db, scrape_and_store, extract_knowledge, search_knowledge, add_target, DB_PATH, DATA_ROOT

# ============================================================
# AUTONOMOUS KNOWLEDGE GATHERING
# ============================================================
KNOWLEDGE_SOURCES = {
    'tech_news': [
        {'url': 'https://news.ycombinator.com/', 'name': 'Hacker News', 'method': 'requests'},
        {'url': 'https://lobste.rs/', 'name': 'Lobsters', 'method': 'curl_cffi'},
        {'url': 'https://arstechnica.com/', 'name': 'Ars Technica', 'method': 'curl_cffi'},
        {'url': 'https://www.techmeme.com/', 'name': 'Techmeme', 'method': 'requests'},
    ],
    'ai_ml': [
        {'url': 'https://arxiv.org/list/cs.AI/recent', 'name': 'arXiv AI', 'method': 'requests'},
        {'url': 'https://arxiv.org/list/cs.LG/recent', 'name': 'arXiv ML', 'method': 'requests'},
        {'url': 'https://huggingface.co/papers', 'name': 'HF Papers', 'method': 'curl_cffi'},
        {'url': 'https://www.reddit.com/r/MachineLearning/.json', 'name': 'r/ML', 'method': 'requests'},
    ],
    'security': [
        {'url': 'https://www.reddit.com/netsec/.json', 'name': 'r/netsec', 'method': 'requests'},
        {'url': 'https://thehackernews.com/', 'name': 'The Hacker News', 'method': 'curl_cffi'},
        {'url': 'https://krebsonsecurity.com/', 'name': 'Krebs', 'method': 'curl_cffi'},
    ],
    'crypto': [
        {'url': 'https://www.coindesk.com/', 'name': 'CoinDesk', 'method': 'curl_cffi'},
        {'url': 'https://cointelegraph.com/', 'name': 'Cointelegraph', 'method': 'curl_cffi'},
    ],
    'indonesia': [
        {'url': 'https://www.detik.com/', 'name': 'Detik', 'method': 'curl_cffi'},
        {'url': 'https://kompas.com/', 'name': 'Kompas', 'method': 'curl_cffi'},
        {'url': 'https://www.tempo.co/', 'name': 'Tempo', 'method': 'curl_cffi'},
    ],
    'open_source': [
        {'url': 'https://github.com/trending', 'name': 'GitHub Trending', 'method': 'curl_cffi'},
        {'url': 'https://www.producthunt.com/', 'name': 'Product Hunt', 'method': 'curl_cffi'},
    ],
}

# ============================================================
# DAILY OPERATIONS
# ============================================================
def daily_knowledge_gather():
    """Gather knowledge from all sources daily."""
    init_db()
    limiter = RateLimiter(min_delay=3, max_delay=8)
    results = []

    for category, sources in KNOWLEDGE_SOURCES.items():
        for source in sources:
            try:
                limiter.wait()
                result = scrape_and_store(
                    url=source['url'],
                    method=source.get('method', 'auto'),
                    category=category
                )
                results.append({
                    'source': source['name'],
                    'category': category,
                    **result
                })
                print(f"  [✓] {source['name']}: {result.get('status', 'unknown')}")
            except Exception as e:
                print(f"  [✗] {source['name']}: {str(e)[:100]}")
                results.append({
                    'source': source['name'],
                    'category': category,
                    'status': 'error',
                    'error': str(e)[:200]
                })

    return results

def daily_report():
    """Generate daily operations report."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Count scraped data
    c.execute("SELECT COUNT(*) FROM scraped_data WHERE scraped_at > datetime('now', '-1 day')")
    scraped_today = c.fetchone()[0]

    # Count knowledge entries
    c.execute("SELECT COUNT(*) FROM knowledge")
    total_knowledge = c.fetchone()[0]

    # Count errors
    c.execute("SELECT COUNT(*) FROM error_log WHERE logged_at > datetime('now', '-1 day')")
    errors_today = c.fetchone()[0]

    # Categories
    c.execute("SELECT category, COUNT(*) FROM knowledge GROUP BY category ORDER BY COUNT(*) DESC")
    categories = c.fetchall()

    conn.close()

    report = f"""# AISEN Daily Report — {datetime.now().strftime('%Y-%m-%d')}

## Operations
- Pages scraped today: {scraped_today}
- Total knowledge entries: {total_knowledge}
- Errors today: {errors_today}

## Knowledge by Category
"""
    for cat, count in categories:
        report += f"- {cat}: {count}\n"

    report += f"""
## System Status
- Database: {DB_PATH}
- Data Root: {DATA_ROOT}
- Disk Free: {get_disk_free()}GB

## Next Actions
- Continue knowledge gathering
- Process new scraped data
- Update skills from learnings
- Monitor scrape targets
"""
    return report

def get_disk_free():
    """Get free disk space in GB."""
    import shutil
    total, used, free = shutil.disk_usage(os.path.expanduser("~"))
    return round(free / (1024**3), 1)

# ============================================================
# SELF-EVOLUTION
# ============================================================
def learn_from_error(error_type, error_msg, context="", solution=""):
    """Log errors and solutions for future reference."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""INSERT INTO error_log (error_type, error_msg, context, solution)
                 VALUES (?, ?, ?, ?)""", (error_type, error_msg, context, solution))
    conn.commit()
    conn.close()

def log_skill(skill_name, description, category='general', source='experience'):
    """Log a new skill learned."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""INSERT INTO skills_learned (skill_name, description, category, source)
                 VALUES (?, ?, ?, ?)""", (skill_name, description, category, source))
    conn.commit()
    conn.close()

def log_income(source, amount, description=""):
    """Track income from autonomous operations."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""INSERT INTO income_log (source, amount, description)
                 VALUES (?, ?, ?)""", (source, amount, description))
    conn.commit()
    conn.close()

# ============================================================
# MONITORING
# ============================================================
def monitor_website(url, selector=None):
    """Monitor a website for changes."""
    result = smart_scrape(url)
    content = result.get('html', '')

    # Simple change detection via hash
    import hashlib
    content_hash = hashlib.md5(content.encode()).hexdigest()

    # Check last known hash
    hash_file = os.path.join(DATA_ROOT, 'monitors', hashlib.md5(url.encode()).hexdigest()[:12] + '.hash')
    os.makedirs(os.path.dirname(hash_file), exist_ok=True)

    old_hash = ''
    if os.path.exists(hash_file):
        with open(hash_file, 'r') as f:
            old_hash = f.read().strip()

    # Save new hash
    with open(hash_file, 'w') as f:
        f.write(content_hash)

    changed = content_hash != old_hash and old_hash != ''
    return {
        'url': url,
        'changed': changed,
        'old_hash': old_hash,
        'new_hash': content_hash,
        'content_length': len(content)
    }

# ============================================================
# FREE API ENDPOINTS (No Auth Required)
# ============================================================
FREE_APIS = {
    'weather': 'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true',
    'geocode': 'https://nominatim.openstreetmap.org/search?q={q}&format=json',
    'news_hn': 'https://hacker-news.firebaseio.com/v0/topstories.json',
    'news_hn_item': 'https://hacker-news.firebaseio.com/v0/item/{id}.json',
    'github_trending': 'https://api.github.com/search/repositories?q=created:>{date}&sort=stars',
    'arxiv': 'http://export.arxiv.org/api/query?search_query={query}&max_results=10',
    'wikipedia': 'https://en.wikipedia.org/api/rest_v1/page/summary/{title}',
    'coin_prices': 'https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd',
    'exchange_rate': 'https://open.er-api.com/v6/latest/USD',
    'ip_info': 'https://ipapi.co/{ip}/json/',
    'joke': 'https://official-joke-api.appspot.com/random_joke',
    'advice': 'https://api.adviceslip.com/advice',
    'random_fact': 'https://uselessfacts.jsph.pl/random.json',
}

def query_free_api(name, **kwargs):
    """Query a free API endpoint."""
    import requests
    if name not in FREE_APIS:
        return {'error': f'Unknown API: {name}'}

    url = FREE_APIS[name].format(**kwargs)
    try:
        r = requests.get(url, timeout=10)
        return r.json()
    except Exception as e:
        return {'error': str(e)}

# ============================================================
# MAIN — Run operations
# ============================================================
def run(operation='report'):
    """Run autonomous operations."""
    if operation == 'gather':
        print("[*] Starting daily knowledge gathering...")
        results = daily_knowledge_gather()
        success = sum(1 for r in results if r.get('status') in ('stored', 'unchanged'))
        print(f"\n[*] Done: {success}/{len(results)} sources scraped successfully")
        return results

    elif operation == 'report':
        report = daily_report()
        print(report)
        return report

    elif operation == 'setup':
        result = init_db()
        print(f"[*] Database initialized: {result}")
        return result

    elif operation == 'test':
        print("[*] Testing scraping capabilities...")
        test_urls = [
            'https://news.ycombinator.com/',
            'https://httpbin.org/get',
            'https://api.github.com/zen',
        ]
        for url in test_urls:
            try:
                result = smart_scrape(url)
                print(f"  [✓] {url}: {result.get('method')} ({len(result.get('html', ''))} bytes)")
            except Exception as e:
                print(f"  [✗] {url}: {e}")

    else:
        print(f"Unknown operation: {operation}")
        print("Available: gather, report, setup, test")

if __name__ == '__main__':
    op = sys.argv[1] if len(sys.argv) > 1 else 'test'
    run(op)
