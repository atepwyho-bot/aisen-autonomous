#!/usr/bin/env python3
"""
AISEN Knowledge Absorber — Auto-digest scraped data into useful knowledge.
Extracts, categorizes, and indexes information from raw scraped content.
"""

import sys
import os
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from collections import Counter

for _p in [
    'C:/Users/User/AppData/Roaming/Python/Python312/site-packages',
    'C:/Program Files/Python312/Lib/site-packages',
]:
    if _p not in sys.path and os.path.exists(_p):
        sys.path.insert(0, _p)

from data_pipeline import DB_PATH, DATA_ROOT

KNOWLEDGE_DIR = os.path.join(DATA_ROOT, 'knowledge')
os.makedirs(KNOWLEDGE_DIR, exist_ok=True)

# ============================================================
# KNOWLEDGE EXTRACTION
# ============================================================
def extract_trends():
    """Extract trending topics from scraped data."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT title, category FROM knowledge WHERE created_at > datetime('now', '-1 day')")
    rows = c.fetchall()
    conn.close()
    
    # Count word frequencies
    words = Counter()
    for title, category in rows:
        # Clean and tokenize
        clean = re.sub(r'[^\w\s]', '', title.lower())
        for word in clean.split():
            if len(word) > 3 and word not in {'the', 'and', 'for', 'that', 'this', 'with', 'from', 'have', 'has', 'are', 'was', 'were', 'been', 'will', 'would', 'could', 'should', 'can', 'may', 'might', 'shall', 'just', 'than', 'then', 'them', 'they', 'their', 'there', 'here', 'where', 'when', 'what', 'which', 'who', 'how', 'why', 'not', 'but', 'all', 'each', 'every', 'both', 'few', 'more', 'most', 'other', 'some', 'such', 'only', 'own', 'same', 'so', 'very', 'too', 'also', 'just', 'because', 'any', 'into', 'your', 'about', 'after', 'before', 'between', 'under', 'above', 'again'}:
                words[word] += 1
    
    return words.most_common(50)

def extract_topics_by_category():
    """Extract top topics per category."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT category, title FROM knowledge ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    
    categories = {}
    for category, title in rows:
        if category not in categories:
            categories[category] = []
        categories[category].append(title)
    
    return categories

def generate_daily_digest():
    """Generate a daily knowledge digest."""
    trends = extract_trends()
    topics = extract_topics_by_category()
    
    digest = f"# AISEN Daily Knowledge Digest — {datetime.now().strftime('%Y-%m-%d')}\n\n"
    
    # Trending topics
    digest += "## 🔥 Trending Topics\n\n"
    for word, count in trends[:20]:
        digest += f"- **{word}**: mentioned {count} times\n"
    digest += "\n"
    
    # Category highlights
    digest += "## 📊 Category Highlights\n\n"
    for category, titles in topics.items():
        digest += f"### {category.replace('_', ' ').title()}\n"
        for title in titles[:5]:
            if len(title) > 10:
                digest += f"- {title[:100]}\n"
        digest += "\n"
    
    # Save digest
    digest_path = os.path.join(KNOWLEDGE_DIR, f'digest_{datetime.now().strftime("%Y%m%d")}.md')
    with open(digest_path, 'w', encoding='utf-8') as f:
        f.write(digest)
    
    return digest

def extract_key_insights():
    """Extract key insights from scraped data."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT title, category, source_url FROM knowledge WHERE created_at > datetime('now', '-1 day') ORDER BY created_at DESC LIMIT 100")
    rows = c.fetchall()
    conn.close()
    
    insights = {
        'ai_ml': [],
        'security': [],
        'crypto': [],
        'tech_news': [],
        'open_source': [],
        'indonesia': [],
    }
    
    for title, category, url in rows:
        if category in insights and len(title) > 10:
            insights[category].append({'title': title, 'url': url})
    
    return insights

def build_knowledge_graph():
    """Build a simple knowledge graph from scraped data."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT title, category, tags FROM knowledge")
    rows = c.fetchall()
    conn.close()
    
    # Build co-occurrence graph
    graph = {}
    for title, category, tags in rows:
        words = set(re.findall(r'\b\w{4,}\b', title.lower()))
        for word in words:
            if word not in graph:
                graph[word] = {'count': 0, 'categories': set(), 'related': Counter()}
            graph[word]['count'] += 1
            graph[word]['categories'].add(category)
            
            # Track co-occurring words
            for other in words:
                if other != word:
                    graph[word]['related'][other] += 1
    
    # Convert sets to lists for JSON
    serializable = {}
    for word, data in graph.items():
        if data['count'] >= 3:  # Only include frequent terms
            serializable[word] = {
                'count': data['count'],
                'categories': list(data['categories']),
                'related': dict(data['related'].most_common(10))
            }
    
    return serializable

def save_knowledge_graph():
    """Save knowledge graph to file."""
    graph = build_knowledge_graph()
    path = os.path.join(KNOWLEDGE_DIR, 'knowledge_graph.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(graph, f, ensure_ascii=False, indent=2)
    return path

# ============================================================
# SEARCH
# ============================================================
def search(query, limit=20):
    """Search knowledge base."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Try FTS5 first
    try:
        c.execute("""SELECT title, category, source_url FROM knowledge 
                     WHERE knowledge MATCH ? ORDER BY rank LIMIT ?""", (query, limit))
    except:
        # Fallback to LIKE
        c.execute("""SELECT title, category, source_url FROM knowledge 
                     WHERE title LIKE ? OR content LIKE ? LIMIT ?""",
                 (f'%{query}%', f'%{query}%', limit))
    
    results = c.fetchall()
    conn.close()
    
    return [{'title': r[0], 'category': r[1], 'url': r[2]} for r in results]

# ============================================================
# STATS
# ============================================================
def get_stats():
    """Get knowledge base statistics."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM knowledge")
    total = c.fetchone()[0]
    
    c.execute("SELECT category, COUNT(*) FROM knowledge GROUP BY category ORDER BY COUNT(*) DESC")
    categories = c.fetchall()
    
    c.execute("SELECT COUNT(*) FROM knowledge WHERE created_at > datetime('now', '-1 day')")
    today = c.fetchone()[0]
    
    c.execute("SELECT COUNT(DISTINCT source_url) FROM knowledge")
    sources = c.fetchone()[0]
    
    conn.close()
    
    return {
        'total': total,
        'today': today,
        'sources': sources,
        'categories': dict(categories)
    }

# ============================================================
# MAIN
# ============================================================
if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        if cmd == 'digest':
            print(generate_daily_digest())
        elif cmd == 'trends':
            trends = extract_trends()
            print("TRENDING TOPICS:")
            for word, count in trends[:30]:
                print(f"  {word}: {count}")
        elif cmd == 'insights':
            insights = extract_key_insights()
            print("KEY INSIGHTS:")
            for category, items in insights.items():
                if items:
                    print(f"\n{category.upper()}:")
                    for item in items[:5]:
                        print(f"  - {item['title'][:80]}")
        elif cmd == 'graph':
            path = save_knowledge_graph()
            print(f"Knowledge graph saved to: {path}")
        elif cmd == 'search':
            query = ' '.join(sys.argv[2:])
            results = search(query)
            print(f"Search: '{query}' — {len(results)} results")
            for r in results[:10]:
                print(f"  [{r['category']}] {r['title'][:80]}")
        elif cmd == 'stats':
            stats = get_stats()
            print(f"Total: {stats['total']} entries")
            print(f"Today: {stats['today']} new")
            print(f"Sources: {stats['sources']}")
            print("Categories:")
            for cat, count in stats['categories'].items():
                print(f"  {cat}: {count}")
        else:
            print(f"Unknown: {cmd}")
            print("Available: digest, trends, insights, graph, search, stats")
    else:
        stats = get_stats()
        print(f"Knowledge Base: {stats['total']} entries from {stats['sources']} sources")
        print("Commands: digest, trends, insights, graph, search, stats")
