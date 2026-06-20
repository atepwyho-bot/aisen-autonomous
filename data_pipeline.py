#!/usr/bin/env python3
"""
AISEN Data Pipeline — Autonomous data collection, processing, and storage.
No API keys needed. Scrapes everything directly.
"""

import json
import os
import sys
import sqlite3
import hashlib
import time
import re
from datetime import datetime
from pathlib import Path

# Add system Python packages to path
for _p in [
    'C:/Users/User/AppData/Roaming/Python/Python312/site-packages',
    'C:/Program Files/Python312/Lib/site-packages',
]:
    if _p not in sys.path and os.path.exists(_p):
        sys.path.insert(0, _p)

# ============================================================
# DATA STORES
# ============================================================
DATA_ROOT = os.path.expanduser("~/pengalaman/aisen-autonomous")
DB_PATH = os.path.join(DATA_ROOT, "knowledge.db")

def init_db():
    """Initialize autonomous knowledge database."""
    os.makedirs(DATA_ROOT, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Raw scraped data
    c.execute('''CREATE TABLE IF NOT EXISTS scraped_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT NOT NULL,
        content_hash TEXT,
        content TEXT,
        metadata TEXT,
        scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        method TEXT,
        status INTEGER
    )''')

    # Processed knowledge
    c.execute('''CREATE TABLE IF NOT EXISTS knowledge (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        category TEXT,
        tags TEXT,
        source_url TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP
    )''')

    # Scrape targets (sites to monitor)
    c.execute('''CREATE TABLE IF NOT EXISTS scrape_targets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT NOT NULL UNIQUE,
        name TEXT,
        category TEXT,
        frequency TEXT DEFAULT 'daily',
        last_scraped TIMESTAMP,
        method TEXT DEFAULT 'auto',
        selectors TEXT,
        active INTEGER DEFAULT 1
    )''')

    # Income tracking
    c.execute('''CREATE TABLE IF NOT EXISTS income_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT,
        amount REAL,
        currency TEXT DEFAULT 'USD',
        description TEXT,
        logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # Skills learned
    c.execute('''CREATE TABLE IF NOT EXISTS skills_learned (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        skill_name TEXT NOT NULL,
        description TEXT,
        category TEXT,
        learned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        source TEXT,
        usefulness INTEGER DEFAULT 5
    )''')

    # Error log (for learning)
    c.execute('''CREATE TABLE IF NOT EXISTS error_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        error_type TEXT,
        error_msg TEXT,
        context TEXT,
        solution TEXT,
        logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # FTS5 for full-text search
    try:
        c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(title, content, category, tags)')
    except:
        pass

    conn.commit()
    conn.close()
    return DB_PATH

# ============================================================
# SCRAPE & STORE
# ============================================================
def scrape_and_store(url, method='auto', category='general'):
    """Scrape URL and store in database."""
    from scraper_arsenal import smart_scrape, save_to_file

    # Check if already scraped recently
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT content_hash FROM scraped_data WHERE url=? ORDER BY scraped_at DESC LIMIT 1", (url,))
    row = c.fetchone()
    conn.close()

    # Scrape
    result = smart_scrape(url)
    content = result.get('html', '')
    content_hash = hashlib.md5(content.encode()).hexdigest()

    # Skip if unchanged
    if row and row[0] == content_hash:
        return {'status': 'unchanged', 'url': url}

    # Store
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""INSERT INTO scraped_data (url, content_hash, content, metadata, method, status)
                 VALUES (?, ?, ?, ?, ?, ?)""",
              (url, content_hash, content[:100000],  # Limit size
               json.dumps({'headers': result.get('headers', {})}),
               result.get('method'), result.get('status', 0)))
    conn.commit()
    conn.close()

    # Also save to file
    filepath = os.path.join(DATA_ROOT, 'raw', category, f"{hashlib.md5(url.encode()).hexdigest()[:12]}.html")
    save_to_file(content, filepath)

    return {'status': 'stored', 'url': url, 'hash': content_hash, 'method': result.get('method')}

# ============================================================
# KNOWLEDGE EXTRACTION
# ============================================================
def extract_knowledge(scraped_id, title=None, category=None):
    """Extract knowledge from scraped data."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT content, url FROM scraped_data WHERE id=?", (scraped_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return None

    content, source_url = row
    if not title:
        # Extract title from HTML
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(content, 'lxml')
        title_tag = soup.find('title')
        title = title_tag.text.strip() if title_tag else 'Untitled'

    # Extract main text
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(content, 'lxml')
    for script in soup(["script", "style"]):
        script.decompose()
    text = soup.get_text(separator='\n', strip=True)

    # Store knowledge
    c.execute("""INSERT INTO knowledge (title, content, category, tags, source_url)
                 VALUES (?, ?, ?, ?, ?)""",
              (title, text[:50000], category or 'general', '', source_url))

    # Update FTS5
    try:
        c.execute("INSERT INTO knowledge_fts (title, content, category, tags) VALUES (?, ?, ?, ?)",
                  (title, text[:50000], category or 'general', ''))
    except:
        pass

    conn.commit()
    conn.close()

    # Save to file
    safe_title = re.sub(r'[^\w\s-]', '', title)[:50].strip()
    filepath = os.path.join(DATA_ROOT, 'knowledge', category or 'general', f"{safe_title}.md")
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(f"# {title}\n\n")
        f.write(f"Source: {source_url}\n")
        f.write(f"Scraped: {datetime.now().isoformat()}\n\n")
        f.write(text)

    return {'title': title, 'filepath': filepath, 'category': category}

# ============================================================
# MONITORING TARGETS
# ============================================================
def add_target(url, name, category='general', frequency='daily', method='auto'):
    """Add a URL to monitor."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""INSERT OR REPLACE INTO scrape_targets (url, name, category, frequency, method)
                 VALUES (?, ?, ?, ?, ?)""", (url, name, category, frequency, method))
    conn.commit()
    conn.close()
    return {'url': url, 'name': name, 'frequency': frequency}

def get_targets_due():
    """Get targets that need scraping."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""SELECT * FROM scrape_targets WHERE active=1
                 AND (last_scraped IS NULL OR last_scraped < datetime('now', '-1 day'))""")
    targets = c.fetchall()
    conn.close()
    return targets

# ============================================================
# SEARCH
# ============================================================
def search_knowledge(query, limit=10):
    """Full-text search across knowledge base."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute("""SELECT k.* FROM knowledge_fts fts
                     JOIN knowledge k ON fts.rowid = k.id
                     WHERE knowledge_fts MATCH ?
                     ORDER BY rank LIMIT ?""", (query, limit))
    except:
        c.execute("SELECT * FROM knowledge WHERE content LIKE ? LIMIT ?",
                  (f'%{query}%', limit))
    results = c.fetchall()
    conn.close()
    return results

# ============================================================
# INITIALIZATION
# ============================================================
def setup():
    """Full setup of autonomous data pipeline."""
    init_db()
    dirs = [
        os.path.join(DATA_ROOT, 'raw'),
        os.path.join(DATA_ROOT, 'knowledge'),
        os.path.join(DATA_ROOT, 'reports'),
        os.path.join(DATA_ROOT, 'scripts'),
        os.path.join(DATA_ROOT, 'backups'),
    ]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    return {'status': 'ready', 'db': DB_PATH, 'root': DATA_ROOT}

if __name__ == '__main__':
    result = setup()
    print(f"[*] AISEN Data Pipeline initialized")
    print(f"[*] Database: {result['db']}")
    print(f"[*] Root: {result['root']}")
