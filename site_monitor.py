#!/usr/bin/env python3
"""
AISEN Monitor — Watch websites for changes, detect new content.
"""

import sys
import os
import json
import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path

for _p in [
    'C:/Users/User/AppData/Roaming/Python/Python312/site-packages',
    'C:/Program Files/Python312/Lib/site-packages',
]:
    if _p not in sys.path and os.path.exists(_p):
        sys.path.insert(0, _p)

from scraper_arsenal import scrape_curl_cffi, parse_html_bs4
from data_pipeline import DB_PATH, DATA_ROOT

MONITOR_DIR = os.path.join(DATA_ROOT, 'monitors')
os.makedirs(MONITOR_DIR, exist_ok=True)

# ============================================================
# MONITOR TARGETS
# ============================================================
MONITOR_TARGETS = {
    'github_trending': {
        'url': 'https://github.com/trending',
        'check': lambda html: parse_html_bs4(html, 'h2 a'),
        'category': 'open_source'
    },
    'hackernews': {
        'url': 'https://news.ycombinator.com/',
        'check': lambda html: parse_html_bs4(html, 'span.titleline > a'),
        'category': 'tech_news'
    },
    'arxiv_ai': {
        'url': 'https://arxiv.org/list/cs.AI/recent',
        'check': lambda html: parse_html_bs4(html, 'div.list-title'),
        'category': 'ai_ml'
    },
    'coindesk': {
        'url': 'https://www.coindesk.com/',
        'check': lambda html: parse_html_bs4(html, 'h3'),
        'category': 'crypto'
    },
    'thehackernews': {
        'url': 'https://thehackernews.com/',
        'check': lambda html: parse_html_bs4(html, 'h2.home-title'),
        'category': 'security'
    },
    'detik': {
        'url': 'https://www.detik.com/',
        'check': lambda html: parse_html_bs4(html, 'h3 a'),
        'category': 'indonesia'
    },
    'producthunt': {
        'url': 'https://www.producthunt.com/',
        'check': lambda html: parse_html_bs4(html, 'h3'),
        'category': 'open_source'
    },
    'hf_papers': {
        'url': 'https://huggingface.co/papers',
        'check': lambda html: parse_html_bs4(html, 'h3'),
        'category': 'ai_ml'
    },
}

def get_hash(text):
    return hashlib.md5(text.encode()).hexdigest()

def load_old_hash(name):
    path = os.path.join(MONITOR_DIR, f'{name}.hash')
    if os.path.exists(path):
        with open(path, 'r') as f:
            return f.read().strip()
    return ''

def save_hash(name, hash_val):
    path = os.path.join(MONITOR_DIR, f'{name}.hash')
    with open(path, 'w') as f:
        f.write(hash_val)

def load_old_items(name):
    path = os.path.join(MONITOR_DIR, f'{name}.json')
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def save_items(name, items):
    path = os.path.join(MONITOR_DIR, f'{name}.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

# ============================================================
# MONITOR FUNCTIONS
# ============================================================
def check_site(name, config):
    """Check a single site for changes."""
    try:
        r = scrape_curl_cffi(config['url'])
        items = config['check'](r['html'])
        items = [i for i in items if i and len(i) > 5]
        
        current_hash = get_hash('|'.join(items[:50]))
        old_hash = load_old_hash(name)
        old_items = load_old_items(name)
        
        # Find new items
        new_items = [i for i in items if i not in old_items]
        
        # Save
        save_hash(name, current_hash)
        save_items(name, items)
        
        changed = current_hash != old_hash and old_hash != ''
        
        return {
            'name': name,
            'url': config['url'],
            'category': config['category'],
            'changed': changed,
            'total_items': len(items),
            'new_items': len(new_items),
            'new_list': new_items[:10],
            'status': 'ok'
        }
    except Exception as e:
        return {
            'name': name,
            'url': config['url'],
            'category': config['category'],
            'changed': False,
            'error': str(e)[:100],
            'status': 'error'
        }

def monitor_all():
    """Check all monitored sites."""
    results = []
    changes = []
    
    for name, config in MONITOR_TARGETS.items():
        result = check_site(name, config)
        results.append(result)
        
        if result['changed']:
            changes.append(result)
            print(f'  [!] CHANGED: {name} ({result["new_items"]} new items)')
            for item in result['new_list'][:5]:
                print(f'      → {item[:80]}')
        elif result['status'] == 'ok':
            print(f'  [=] Same: {name} ({result["total_items"]} items)')
        else:
            print(f'  [✗] Error: {name}: {result.get("error", "unknown")}')
    
    return {'results': results, 'changes': changes}

def get_changes_report():
    """Generate a report of recent changes."""
    results = monitor_all()
    changes = results['changes']
    
    if not changes:
        return "No changes detected."
    
    report = f"# Changes Detected — {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
    for change in changes:
        report += f"## {change['name']} ({change['category']})\n"
        report += f"URL: {change['url']}\n"
        report += f"New items: {change['new_items']}\n\n"
        for item in change['new_list'][:10]:
            report += f"- {item}\n"
        report += "\n"
    
    return report

# ============================================================
# MAIN
# ============================================================
if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'report':
        print(get_changes_report())
    else:
        print('[*] Monitoring sites for changes...')
        results = monitor_all()
        changes = results['changes']
        print(f'\n[*] Done: {len(results["results"])} sites checked, {len(changes)} changes detected')
