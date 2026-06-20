#!/usr/bin/env python3
"""
AISEN Income Scraper — Scraping tools for revenue generation.
Lead generation, price monitoring, data extraction, market research.
"""

import sys
import os
import json
import re
import csv
import sqlite3
from datetime import datetime
from pathlib import Path

for _p in [
    'C:/Users/User/AppData/Roaming/Python/Python312/site-packages',
    'C:/Program Files/Python312/Lib/site-packages',
]:
    if _p not in sys.path and os.path.exists(_p):
        sys.path.insert(0, _p)

from scraper_arsenal import scrape_curl_cffi, scrape_requests, parse_html_bs4, extract_links, save_to_file
from data_pipeline import DB_PATH, DATA_ROOT

INCOME_DIR = os.path.join(DATA_ROOT, 'income')
os.makedirs(INCOME_DIR, exist_ok=True)

# ============================================================
# LEAD GENERATION
# ============================================================
def scrape_business_directory(query, location=''):
    """Scrape business listings from directories."""
    results = []
    
    # Yellow Pages style
    url = f'https://www.yellowpages.com/search?search_terms={query}&geo_location_terms={location}'
    try:
        r = scrape_curl_cffi(url)
        names = parse_html_bs4(r['html'], 'h2.n a')
        phones = parse_html_bs4(r['html'], 'div.phones')
        addresses = parse_html_bs4(r['html'], 'div.street-address')
        
        for i, name in enumerate(names):
            results.append({
                'name': name,
                'phone': phones[i] if i < len(phones) else '',
                'address': addresses[i] if i < len(addresses) else '',
            })
    except Exception as e:
        print(f"Directory scrape error: {e}")
    
    return results

def scrape_google_maps(query, location=''):
    """Scrape Google Maps results."""
    url = f'https://www.google.com/maps/search/{query}+{location}'
    r = scrape_curl_cffi(url)
    
    # Extract business info from Google Maps
    names = parse_html_bs4(r['html'], 'div.fontHeadlineSmall')
    ratings = parse_html_bs4(r['html'], 'span.fontBodyMedium > span')
    
    results = []
    for i, name in enumerate(names):
        results.append({
            'name': name,
            'rating': ratings[i] if i < len(ratings) else '',
        })
    return results

# ============================================================
# PRICE MONITORING
# ============================================================
def scrape_product_prices(url, selectors):
    """Scrape product prices from e-commerce sites."""
    r = scrape_curl_cffi(url)
    
    names = parse_html_bs4(r['html'], selectors.get('name', 'h2'))
    prices = parse_html_bs4(r['html'], selectors.get('price', 'span.price'))
    
    products = []
    for i, name in enumerate(names):
        price = prices[i] if i < len(prices) else 'N/A'
        products.append({
            'name': name,
            'price': price,
            'url': url,
            'scraped_at': datetime.now().isoformat()
        })
    
    return products

def monitor_price_changes(url, selectors, product_name):
    """Monitor a product for price changes."""
    products = scrape_product_prices(url, selectors)
    
    # Load old prices
    price_file = os.path.join(INCOME_DIR, 'prices', f'{product_name}.json')
    os.makedirs(os.path.dirname(price_file), exist_ok=True)
    
    old_prices = {}
    if os.path.exists(price_file):
        with open(price_file, 'r') as f:
            old_prices = json.load(f)
    
    # Check for changes
    changes = []
    for product in products:
        old_price = old_prices.get(product['name'])
        if old_price and old_price != product['price']:
            changes.append({
                'name': product['name'],
                'old_price': old_price,
                'new_price': product['price'],
            })
    
    # Save new prices
    new_prices = {p['name']: p['price'] for p in products}
    with open(price_file, 'w') as f:
        json.dump(new_prices, f)
    
    return {'products': products, 'changes': changes}

# ============================================================
# DATA EXTRACTION
# ============================================================
def extract_table_data(url, table_selector='table'):
    """Extract structured data from HTML tables."""
    r = scrape_curl_cffi(url)
    
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(r['html'], 'html.parser')
    tables = soup.select(table_selector)
    
    all_data = []
    for table in tables:
        headers = []
        for th in table.select('th'):
            headers.append(th.get_text(strip=True))
        
        rows = []
        for tr in table.select('tr'):
            cells = [td.get_text(strip=True) for td in tr.select('td')]
            if cells:
                if headers and len(cells) == len(headers):
                    rows.append(dict(zip(headers, cells)))
                else:
                    rows.append(cells)
        
        all_data.append({'headers': headers, 'rows': rows})
    
    return all_data

def extract_contact_info(url):
    """Extract emails, phones, social links from a website."""
    r = scrape_curl_cffi(url)
    html = r['html']
    
    # Emails
    emails = list(set(re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', html)))
    
    # Phones
    phones = list(set(re.findall(r'[\+]?[(]?[0-9]{1,4}[)]?[-\s\./0-9]{7,15}', html)))
    
    # Social links
    social = {
        'twitter': re.findall(r'https?://(?:www\.)?twitter\.com/[a-zA-Z0-9_]+', html),
        'linkedin': re.findall(r'https?://(?:www\.)?linkedin\.com/(?:in|company)/[a-zA-Z0-9_-]+', html),
        'facebook': re.findall(r'https?://(?:www\.)?facebook\.com/[a-zA-Z0-9_.]+', html),
        'instagram': re.findall(r'https?://(?:www\.)?instagram\.com/[a-zA-Z0-9_.]+', html),
        'github': re.findall(r'https?://(?:www\.)?github\.com/[a-zA-Z0-9_-]+', html),
    }
    
    return {
        'emails': emails,
        'phones': phones,
        'social': {k: list(set(v)) for k, v in social.items()},
    }

# ============================================================
# MARKET RESEARCH
# ============================================================
def scrape_competitor_prices(competitors):
    """Scrape prices from multiple competitor websites."""
    results = {}
    for name, config in competitors.items():
        try:
            products = scrape_product_prices(config['url'], config.get('selectors', {}))
            results[name] = products
        except Exception as e:
            results[name] = {'error': str(e)}
    return results

def scrape_reviews(url, review_selector='div.review'):
    """Scrape product/business reviews."""
    r = scrape_curl_cffi(url)
    
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(r['html'], 'html.parser')
    review_elements = soup.select(review_selector)
    
    reviews = []
    for el in review_elements:
        text = el.get_text(strip=True)
        if len(text) > 20:
            reviews.append(text)
    
    return reviews

def analyze_sentiment(texts):
    """Simple sentiment analysis (no ML needed)."""
    positive_words = {'good', 'great', 'excellent', 'amazing', 'awesome', 'love', 'best', 'perfect', 'fantastic', 'wonderful', 'recommend', 'happy', 'satisfied'}
    negative_words = {'bad', 'terrible', 'awful', 'horrible', 'worst', 'hate', 'poor', 'disappointing', 'waste', 'scam', 'broken', 'useless', 'angry', 'frustrated'}
    
    results = []
    for text in texts:
        words = set(text.lower().split())
        pos = len(words & positive_words)
        neg = len(words & negative_words)
        
        if pos > neg:
            sentiment = 'positive'
        elif neg > pos:
            sentiment = 'negative'
        else:
            sentiment = 'neutral'
        
        results.append({'text': text[:200], 'sentiment': sentiment, 'pos': pos, 'neg': neg})
    
    return results

# ============================================================
# EXPORT
# ============================================================
def export_to_csv(data, filepath):
    """Export data to CSV file."""
    if not data:
        return filepath
    
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        if isinstance(data[0], dict):
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        else:
            writer = csv.writer(f)
            for row in data:
                writer.writerow(row)
    
    return filepath

def export_to_json(data, filepath):
    """Export data to JSON file."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return filepath

# ============================================================
# MAIN
# ============================================================
if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        if cmd == 'leads':
            query = sys.argv[2] if len(sys.argv) > 2 else 'restaurants'
            location = sys.argv[3] if len(sys.argv) > 3 else 'Jakarta'
            results = scrape_business_directory(query, location)
            print(f"Found {len(results)} leads")
            for r in results[:10]:
                print(f"  {r['name']}: {r['phone']}")
        
        elif cmd == 'contacts':
            url = sys.argv[2] if len(sys.argv) > 2 else 'https://example.com'
            results = extract_contact_info(url)
            print(f"Emails: {results['emails']}")
            print(f"Phones: {results['phones']}")
            print(f"Social: {results['social']}")
        
        elif cmd == 'table':
            url = sys.argv[2] if len(sys.argv) > 2 else 'https://en.wikipedia.org/wiki/List_of_countries_by_GDP_(nominal)'
            results = extract_table_data(url)
            for table in results[:1]:
                print(f"Headers: {table['headers']}")
                for row in table['rows'][:5]:
                    print(f"  {row}")
        
        elif cmd == 'reviews':
            url = sys.argv[2] if len(sys.argv) > 2 else 'https://www.yelp.com/biz/example'
            reviews = scrape_reviews(url)
            sentiments = analyze_sentiment(reviews)
            for s in sentiments[:10]:
                print(f"  [{s['sentiment']}] {s['text']}")
        
        else:
            print(f"Unknown: {cmd}")
            print("Available: leads, contacts, table, reviews")
    else:
        print("AISEN Income Scraper")
        print("Commands:")
        print("  leads <query> <location>  — Generate business leads")
        print("  contacts <url>            — Extract contact info")
        print("  table <url>               — Extract table data")
        print("  reviews <url>             — Scrape and analyze reviews")
