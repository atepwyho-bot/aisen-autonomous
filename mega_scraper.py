#!/usr/bin/env python3
"""
AISEN Mega Scraper — 50+ sources, no API keys.
Scrapes everything: news, tech, crypto, social, academic, government, markets.
"""

import sys
import os
import json
import time
import random
import re
import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path

# Add system packages
for _p in [
    'C:/Users/User/AppData/Roaming/Python/Python312/site-packages',
    'C:/Program Files/Python312/Lib/site-packages',
]:
    if _p not in sys.path and os.path.exists(_p):
        sys.path.insert(0, _p)

from scraper_arsenal import (
    scrape_curl_cffi, scrape_requests, scrape_httpx,
    parse_html_bs4, extract_links, smart_scrape,
    RateLimiter, random_ua, save_to_file
)
from data_pipeline import init_db, DB_PATH, DATA_ROOT

# ============================================================
# 50+ SCRAPE TARGETS — ALL FREE, NO API KEY
# ============================================================
TARGETS = {
    # ---- TECH NEWS ----
    'hackernews': {
        'url': 'https://news.ycombinator.com/',
        'parser': lambda html: parse_html_bs4(html, 'span.titleline > a'),
        'category': 'tech_news'
    },
    'lobsters': {
        'url': 'https://lobste.rs/',
        'parser': lambda html: parse_html_bs4(html, 'a.u-url'),
        'category': 'tech_news'
    },
    'techmeme': {
        'url': 'https://www.techmeme.com/',
        'parser': lambda html: parse_html_bs4(html, 'strong a'),
        'category': 'tech_news'
    },
    'arstechnica': {
        'url': 'https://arstechnica.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a'),
        'category': 'tech_news'
    },
    'theverge': {
        'url': 'https://www.theverge.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'tech_news'
    },
    'wired': {
        'url': 'https://www.wired.com/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a'),
        'category': 'tech_news'
    },
    'slashdot': {
        'url': 'https://slashdot.org/',
        'parser': lambda html: parse_html_bs4(html, 'span.story-title a'),
        'category': 'tech_news'
    },
    'theregister': {
        'url': 'https://www.theregister.com/',
        'parser': lambda html: parse_html_bs4(html, 'h4 a, h3 a'),
        'category': 'tech_news'
    },

    # ---- AI / ML ----
    'arxiv_ai': {
        'url': 'https://arxiv.org/list/cs.AI/recent',
        'parser': lambda html: parse_html_bs4(html, 'div.list-title'),
        'category': 'ai_ml'
    },
    'arxiv_ml': {
        'url': 'https://arxiv.org/list/cs.LG/recent',
        'parser': lambda html: parse_html_bs4(html, 'div.list-title'),
        'category': 'ai_ml'
    },
    'arxiv_cl': {
        'url': 'https://arxiv.org/list/cs.CL/recent',
        'parser': lambda html: parse_html_bs4(html, 'div.list-title'),
        'category': 'ai_ml'
    },
    'hf_papers': {
        'url': 'https://huggingface.co/papers',
        'parser': lambda html: parse_html_bs4(html, 'h3, article h2'),
        'category': 'ai_ml'
    },
    'openai_blog': {
        'url': 'https://openai.com/blog',
        'parser': lambda html: parse_html_bs4(html, 'h3, h2'),
        'category': 'ai_ml'
    },
    'anthropic_news': {
        'url': 'https://www.anthropic.com/news',
        'parser': lambda html: parse_html_bs4(html, 'h3, h2'),
        'category': 'ai_ml'
    },
    'deepmind_blog': {
        'url': 'https://deepmind.google/discover/blog/',
        'parser': lambda html: parse_html_bs4(html, 'h3, h2'),
        'category': 'ai_ml'
    },

    # ---- SECURITY ----
    'thehackernews': {
        'url': 'https://thehackernews.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2.home-title'),
        'category': 'security'
    },
    'krebs': {
        'url': 'https://krebsonsecurity.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2.entry-title a'),
        'category': 'security'
    },
    'bleeping': {
        'url': 'https://www.bleepingcomputer.com/',
        'parser': lambda html: parse_html_bs4(html, 'h4 a, h3 a'),
        'category': 'security'
    },
    'securityweek': {
        'url': 'https://www.securityweek.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'security'
    },
    'darkreading': {
        'url': 'https://www.darkreading.com/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h2 a'),
        'category': 'security'
    },

    # ---- CRYPTO ----
    'coindesk': {
        'url': 'https://www.coindesk.com/',
        'parser': lambda html: parse_html_bs4(html, 'h3, h2'),
        'category': 'crypto'
    },
    'cointelegraph': {
        'url': 'https://cointelegraph.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a'),
        'category': 'crypto'
    },
    'decrypt': {
        'url': 'https://decrypt.co/',
        'parser': lambda html: parse_html_bs4(html, 'h2, h3'),
        'category': 'crypto'
    },

    # ---- OPEN SOURCE ----
    'github_trending': {
        'url': 'https://github.com/trending',
        'parser': lambda html: parse_html_bs4(html, 'h2 a'),
        'category': 'open_source'
    },
    'github_trending_python': {
        'url': 'https://github.com/trending/python',
        'parser': lambda html: parse_html_bs4(html, 'h2 a'),
        'category': 'open_source'
    },
    'producthunt': {
        'url': 'https://www.producthunt.com/',
        'parser': lambda html: parse_html_bs4(html, 'h3, strong a'),
        'category': 'open_source'
    },

    # ---- INDONESIA ----
    'detik': {
        'url': 'https://www.detik.com/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h2 a'),
        'category': 'indonesia'
    },
    'kompas': {
        'url': 'https://www.kompas.com/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h2 a'),
        'category': 'indonesia'
    },
    'tempo': {
        'url': 'https://www.tempo.co/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'indonesia'
    },
    'tirto': {
        'url': 'https://tirto.id/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'indonesia'
    },
    'kumparan': {
        'url': 'https://kumparan.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2, h3'),
        'category': 'indonesia'
    },
    'cnn_indonesia': {
        'url': 'https://www.cnnindonesia.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'indonesia'
    },

    # ---- PROGRAMMING ----
    'devto': {
        'url': 'https://dev.to/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'programming'
    },
    'hackernews_show': {
        'url': 'https://news.ycombinator.com/show',
        'parser': lambda html: parse_html_bs4(html, 'span.titleline > a'),
        'category': 'programming'
    },
    'stackoverflow_blog': {
        'url': 'https://stackoverflow.blog/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'programming'
    },

    # ---- SCIENCE ----
    'nature_news': {
        'url': 'https://www.nature.com/news',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h2 a'),
        'category': 'science'
    },
    'sciencedaily': {
        'url': 'https://www.sciencedaily.com/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h2 a'),
        'category': 'science'
    },
    'phys_org': {
        'url': 'https://phys.org/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h4 a'),
        'category': 'science'
    },

    # ---- MARKET DATA ----
    'yahoo_finance': {
        'url': 'https://finance.yahoo.com/markets/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, td a'),
        'category': 'markets'
    },
    'coingecko': {
        'url': 'https://www.coingecko.com/',
        'parser': lambda html: parse_html_bs4(html, 'a.tw-text-sm'),
        'category': 'markets'
    },

    # ---- STARTUPS / BUSINESS ----
    'techcrunch': {
        'url': 'https://techcrunch.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'business'
    },
    'crunchbase_news': {
        'url': 'https://news.crunchbase.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'business'
    },

    # ---- WORLD NEWS ----
    'bbc_tech': {
        'url': 'https://www.bbc.com/news/technology',
        'parser': lambda html: parse_html_bs4(html, 'h3 a'),
        'category': 'world_news'
    },
    'reuters_tech': {
        'url': 'https://www.reuters.com/technology/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h2 a'),
        'category': 'world_news'
    },
    'aljazeera': {
        'url': 'https://www.aljazeera.com/',
        'parser': lambda html: parse_html_bs4(html, 'h2 a, h3 a'),
        'category': 'world_news'
    },

    # ---- GOVERNMENT / DATA ----
    'data_gov': {
        'url': 'https://data.gov/',
        'parser': lambda html: parse_html_bs4(html, 'h3 a, h2 a'),
        'category': 'government'
    },

    # ---- DEVELOPER ----
    'dev_hn': {
        'url': 'https://news.ycombinator.com/ask',
        'parser': lambda html: parse_html_bs4(html, 'span.titleline > a'),
        'category': 'developer'
    },
    'reddit_programming': {
        'url': 'https://old.reddit.com/r/programming/',
        'parser': lambda html: parse_html_bs4(html, 'p.title > a'),
        'category': 'programming'
    },
    'reddit_python': {
        'url': 'https://old.reddit.com/r/Python/',
        'parser': lambda html: parse_html_bs4(html, 'p.title > a'),
        'category': 'programming'
    },
    'reddit_machinelearning': {
        'url': 'https://old.reddit.com/r/MachineLearning/',
        'parser': lambda html: parse_html_bs4(html, 'p.title > a'),
        'category': 'ai_ml'
    },
    'reddit_netsec': {
        'url': 'https://old.reddit.com/r/netsec/',
        'parser': lambda html: parse_html_bs4(html, 'p.title > a'),
        'category': 'security'
    },
}

# ============================================================
# SCRAPE ALL
# ============================================================
def scrape_all(limit=None, categories=None):
    """Scrape all targets. Filter by category if specified."""
    init_db()
    limiter = RateLimiter(min_delay=2, max_delay=6)
    
    targets = TARGETS
    if categories:
        targets = {k: v for k, v in targets.items() if v['category'] in categories}
    if limit:
        items = list(targets.items())[:limit]
        targets = dict(items)
    
    results = []
    success = 0
    failed = 0
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    for name, config in targets.items():
        try:
            limiter.wait()
            r = scrape_curl_cffi(config['url'])
            
            if r['status'] != 200:
                # Fallback to requests
                r = scrape_requests(config['url'])
            
            items = config['parser'](r['html'])
            items = [i for i in items if i and len(i) > 5]  # Filter junk
            
            # Store in DB
            for item in items[:20]:  # Max 20 per source
                c.execute("""INSERT OR IGNORE INTO knowledge 
                            (title, content, category, tags, source_url)
                            VALUES (?, ?, ?, ?, ?)""",
                         (item[:200], item[:5000], config['category'], name, config['url']))
            
            conn.commit()
            success += 1
            results.append({
                'name': name,
                'status': 'ok',
                'items': len(items),
                'category': config['category'],
                'sample': items[0] if items else 'N/A'
            })
            print(f'  [✓] {name}: {len(items)} items')
            
        except Exception as e:
            failed += 1
            results.append({
                'name': name,
                'status': 'error',
                'error': str(e)[:100],
                'category': config['category']
            })
            print(f'  [✗] {name}: {str(e)[:80]}')
    
    conn.close()
    
    print(f'\n[*] DONE: {success} success, {failed} failed, {success+failed} total')
    return results

# ============================================================
# CATEGORY SCRAPERS
# ============================================================
def scrape_tech_news():
    return scrape_all(categories=['tech_news'])

def scrape_ai_ml():
    return scrape_all(categories=['ai_ml'])

def scrape_security():
    return scrape_all(categories=['security'])

def scrape_crypto():
    return scrape_all(categories=['crypto'])

def scrape_indonesia():
    return scrape_all(categories=['indonesia'])

def scrape_programming():
    return scrape_all(categories=['programming'])

def scrape_all_categories():
    return scrape_all()

# ============================================================
# SPECIAL SCRAPERS
# ============================================================
def scrape_reddit(subreddit, sort='hot'):
    """Scrape Reddit via old.reddit.com (no OAuth needed)."""
    url = f'https://old.reddit.com/r/{subreddit}/{sort}/'
    r = scrape_curl_cffi(url)
    titles = parse_html_bs4(r['html'], 'p.title > a')
    scores = parse_html_bs4(r['html'], 'div.score.unvoted')
    comments = parse_html_bs4(r['html'], 'a.comments')
    
    posts = []
    for i, title in enumerate(titles):
        if 'reddit.com' not in title.lower() and len(title) > 5:
            posts.append({
                'title': title,
                'score': scores[i] if i < len(scores) else '0',
                'comments': comments[i] if i < len(comments) else '0',
            })
    return posts

def scrape_github_repo(owner, repo):
    """Scrape GitHub repo info without API key."""
    url = f'https://github.com/{owner}/{repo}'
    r = scrape_curl_cffi(url)
    
    desc = parse_html_bs4(r['html'], 'p.f4')
    stars = parse_html_bs4(r['html'], 'span#repo-stars-counter-star')
    forks = parse_html_bs4(r['html'], 'span#repo-network-counter')
    lang = parse_html_bs4(r['html'], 'span.Progress-item')
    
    return {
        'repo': f'{owner}/{repo}',
        'description': desc[0] if desc else '',
        'stars': stars[0] if stars else '0',
        'forks': forks[0] if forks else '0',
        'language': lang[0] if lang else '',
    }

def scrape_google_scholar(query, start=0):
    """Scrape Google Scholar without API key."""
    url = f'https://scholar.google.com/scholar?q={query}&start={start}'
    r = scrape_curl_cffi(url)
    titles = parse_html_bs4(r['html'], 'h3.gs_rt a')
    snippets = parse_html_bs4(r['html'], 'div.gs_rs')
    
    papers = []
    for i, title in enumerate(titles):
        papers.append({
            'title': title,
            'snippet': snippets[i] if i < len(snippets) else '',
        })
    return papers

def scrape_news_rss():
    """Scrape multiple RSS feeds."""
    feeds = {
        'HN': 'https://hnrss.org/frontpage',
        'Lobsters': 'https://lobste.rs/rss',
        'Ars Technica': 'https://feeds.arstechnica.com/arstechnica/index',
        'TechCrunch': 'https://techcrunch.com/feed/',
        'The Verge': 'https://www.theverge.com/rss/index.xml',
        'Wired': 'https://www.wired.com/feed/rss',
        'BBC Tech': 'https://feeds.bbci.co.uk/news/technology/rss.xml',
        'Reuters': 'https://www.reutersagency.com/feed/',
    }
    
    all_items = {}
    for name, feed_url in feeds.items():
        try:
            r = scrape_requests(feed_url)
            # Simple XML parsing
            titles = re.findall(r'<title><!\[CDATA\[(.*?)\]\]></title>', r['html'])
            if not titles:
                titles = re.findall(r'<title>(.*?)</title>', r['html'])
            all_items[name] = titles[:15]
            print(f'  [✓] {name}: {len(titles)} items')
        except Exception as e:
            print(f'  [✗] {name}: {e}')
            all_items[name] = []
    
    return all_items

def scrape_wikipedia_summary(topic):
    """Scrape Wikipedia summary without API."""
    url = f'https://en.wikipedia.org/wiki/{topic.replace(" ", "_")}'
    r = scrape_curl_cffi(url)
    paragraphs = parse_html_bs4(r['html'], 'div.mw-parser-output > p')
    return ' '.join(paragraphs[:3])

# ============================================================
# MARKET DATA (No API Key)
# ============================================================
def scrape_crypto_prices():
    """Scrape crypto prices from CoinGecko."""
    r = scrape_curl_cffi('https://www.coingecko.com/')
    coins = parse_html_bs4(r['html'], 'a.tw-text-sm')
    prices = parse_html_bs4(r['html'], 'td.td-price')
    
    result = []
    for i, coin in enumerate(coins[:20]):
        price = prices[i] if i < len(prices) else 'N/A'
        result.append({'coin': coin, 'price': price})
    return result

def scrape_stock_movers():
    """Scrape stock market movers."""
    r = scrape_curl_cffi('https://finance.yahoo.com/markets/stocks/gainers/')
    tickers = parse_html_bs4(r['html'], 'td a')
    changes = parse_html_bs4(r['html'], 'td span')
    
    result = []
    for i, ticker in enumerate(tickers[:20]):
        change = changes[i] if i < len(changes) else 'N/A'
        result.append({'ticker': ticker, 'change': change})
    return result

# ============================================================
# MONITORING
# ============================================================
def monitor_sites(urls):
    """Monitor websites for changes."""
    results = []
    for url in urls:
        r = scrape_curl_cffi(url)
        content_hash = hashlib.md5(r['html'].encode()).hexdigest()
        
        hash_file = os.path.join(DATA_ROOT, 'monitors', hashlib.md5(url.encode()).hexdigest()[:12] + '.hash')
        os.makedirs(os.path.dirname(hash_file), exist_ok=True)
        
        old_hash = ''
        if os.path.exists(hash_file):
            with open(hash_file, 'r') as f:
                old_hash = f.read().strip()
        
        with open(hash_file, 'w') as f:
            f.write(content_hash)
        
        changed = content_hash != old_hash and old_hash != ''
        results.append({'url': url, 'changed': changed})
        
        if changed:
            print(f'  [!] CHANGED: {url}')
        else:
            print(f'  [=] Same: {url}')
    
    return results

# ============================================================
# MAIN
# ============================================================
if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        if cmd == 'all':
            results = scrape_all()
        elif cmd == 'tech':
            results = scrape_tech_news()
        elif cmd == 'ai':
            results = scrape_ai_ml()
        elif cmd == 'security':
            results = scrape_security()
        elif cmd == 'crypto':
            results = scrape_crypto()
        elif cmd == 'indonesia':
            results = scrape_indonesia()
        elif cmd == 'programming':
            results = scrape_programming()
        elif cmd == 'rss':
            results = scrape_news_rss()
        elif cmd == 'reddit':
            sub = sys.argv[2] if len(sys.argv) > 2 else 'programming'
            results = scrape_reddit(sub)
            for i, p in enumerate(results[:15], 1):
                print(f"  {i}. {p['title']}")
        elif cmd == 'scholar':
            q = sys.argv[2] if len(sys.argv) > 2 else 'machine learning'
            results = scrape_google_scholar(q)
            for i, p in enumerate(results[:10], 1):
                print(f"  {i}. {p['title']}")
        elif cmd == 'crypto_prices':
            results = scrape_crypto_prices()
            for r in results:
                print(f"  {r['coin']}: {r['price']}")
        elif cmd == 'test':
            print('[*] Testing 5 random targets...')
            import random as rnd
            keys = rnd.sample(list(TARGETS.keys()), min(5, len(TARGETS)))
            test_targets = {k: TARGETS[k] for k in keys}
            results = scrape_all(limit=5)
        else:
            print(f'Unknown command: {cmd}')
            print('Available: all, tech, ai, security, crypto, indonesia, programming, rss, reddit, scholar, crypto_prices, test')
    else:
        # Default: scrape all
        results = scrape_all()
