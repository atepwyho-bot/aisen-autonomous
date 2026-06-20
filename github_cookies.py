#!/usr/bin/env python3
"""
GitHub Cookie Extractor — Ambil full cookies dari GitHub.
Supports: manual browser, Playwright automation, existing browser cookies.
"""

import sys
import os
import json
import sqlite3
import shutil
from pathlib import Path

for _p in [
    'C:/Users/User/AppData/Roaming/Python/Python312/site-packages',
    'C:/Program Files/Python312/Lib/site-packages',
]:
    if _p not in sys.path and os.path.exists(_p):
        sys.path.insert(0, _p)

# ============================================================
# METHOD 1: Extract from Chrome cookies database
# ============================================================
def get_chrome_cookies_db():
    """Find Chrome cookies database."""
    possible_paths = [
        os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\User Data\Default\Cookies'),
        os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\User Data\Default\Network\Cookies'),
        os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\User Data\Profile 1\Cookies'),
        os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\User Data\Profile 1\Network\Cookies'),
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return path
    return None

def extract_chrome_github_cookies():
    """Extract GitHub cookies from Chrome's database."""
    db_path = get_chrome_cookies_db()
    if not db_path:
        return {'error': 'Chrome cookies database not found'}
    
    # Copy database (Chrome locks it)
    temp_db = os.path.join(os.environ.get('TEMP', '/tmp'), 'chrome_cookies_copy.db')
    shutil.copy2(db_path, temp_db)
    
    try:
        conn = sqlite3.connect(temp_db)
        c = conn.cursor()
        
        # Get GitHub cookies
        c.execute("""
            SELECT name, value, encrypted_value, host_key, path, expires_utc, is_secure, is_httponly
            FROM cookies 
            WHERE host_key LIKE '%github.com%'
        """)
        
        cookies = []
        for row in c.fetchall():
            name, value, encrypted_value, host, path, expires, secure, httponly = row
            # Note: encrypted_value needs decryption on Windows (DPAPI)
            # For now, we can only get non-encrypted values
            if value:
                cookies.append({
                    'name': name,
                    'value': value,
                    'domain': host,
                    'path': path,
                    'expires': expires,
                    'secure': bool(secure),
                    'httponly': bool(httponly),
                })
        
        conn.close()
        os.remove(temp_db)
        
        return {
            'source': 'Chrome database',
            'count': len(cookies),
            'cookies': cookies,
            'note': 'Encrypted cookies need DPAPI decryption (Windows only)'
        }
        
    except Exception as e:
        os.remove(temp_db)
        return {'error': str(e)}

# ============================================================
# METHOD 2: Playwright automation (opens browser)
# ============================================================
def extract_playwright_cookies():
    """Open browser, let user login, extract cookies."""
    from playwright.sync_api import sync_playwright
    from playwright_stealth import stealth_sync
    
    with sync_playwright() as p:
        # Launch visible browser
        browser = p.chromium.launch(
            headless=False,
            args=['--start-maximized']
        )
        context = browser.new_context(
            viewport={'width': 1920, 'height': 1080}
        )
        page = context.new_page()
        stealth_sync(page)
        
        # Go to GitHub login
        page.goto('https://github.com/login')
        
        print('[*] Browser terbuka — silakan login ke GitHub')
        print('[*] Setelah login selesai, tekan ENTER di sini...')
        input()
        
        # Wait a bit for any redirects
        page.wait_for_timeout(2000)
        
        # Get all cookies
        cookies = context.cookies()
        
        # Filter GitHub cookies
        github_cookies = [c for c in cookies if 'github.com' in c.get('domain', '')]
        
        # Save to file
        output_path = os.path.expanduser('~/pengalaman/aisen-autonomous/github_cookies.json')
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(github_cookies, f, indent=2)
        
        # Also save as curl-compatible format
        curl_cookies = []
        for c in github_cookies:
            curl_cookies.append(f"{c['name']}={c['value']}")
        
        curl_path = os.path.expanduser('~/pengalaman/aisen-autonomous/github_cookies.txt')
        with open(curl_path, 'w') as f:
            f.write('\n'.join(curl_cookies))
        
        browser.close()
        
        return {
            'method': 'playwright',
            'total_cookies': len(cookies),
            'github_cookies': len(github_cookies),
            'json_path': output_path,
            'curl_path': curl_path,
            'important': {
                'user_session': next((c['value'] for c in github_cookies if c['name'] == 'user_session'), 'N/A'),
                'logged_in': next((c['value'] for c in github_cookies if c['name'] == 'logged_in'), 'N/A'),
                'dotcom_user': next((c['value'] for c in github_cookies if c['name'] == 'dotcom_user'), 'N/A'),
            }
        }

# ============================================================
# METHOD 3: From curl command (manual paste)
# ============================================================
def parse_cookie_string(cookie_string):
    """Parse cookie string from browser DevTools."""
    cookies = []
    for pair in cookie_string.split(';'):
        pair = pair.strip()
        if '=' in pair:
            name, value = pair.split('=', 1)
            cookies.append({
                'name': name.strip(),
                'value': value.strip(),
                'domain': '.github.com',
            })
    return cookies

# ============================================================
# METHOD 4: Generate curl command
# ============================================================
def generate_curl_command(cookies, url='https://api.github.com/user'):
    """Generate curl command with cookies."""
    cookie_str = '; '.join([f"{c['name']}={c['value']}" for c in cookies])
    return f'''curl -s -H "Cookie: {cookie_str}" {url}'''

# ============================================================
# METHOD 5: Generate requests session
# ============================================================
def generate_requests_code(cookies):
    """Generate Python requests code with cookies."""
    cookie_dict = {c['name']: c['value'] for c in cookies}
    return f'''
import requests

cookies = {json.dumps(cookie_dict, indent=2)}

session = requests.Session()
session.cookies.update(cookies)
session.headers.update({{
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
}})

# Test
r = session.get('https://api.github.com/user')
print(r.json())
'''

# ============================================================
# MAIN
# ============================================================
if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        method = sys.argv[1]
        
        if method == 'chrome':
            print('[*] Extracting from Chrome...')
            result = extract_chrome_github_cookies()
            print(json.dumps(result, indent=2))
        
        elif method == 'playwright':
            print('[*] Opening browser for login...')
            result = extract_playwright_cookies()
            print(f'[+] {result["github_cookies"]} GitHub cookies extracted')
            print(f'[+] Saved to: {result["json_path"]}')
            print(f'[+] Curl format: {result["curl_path"]}')
            print(f'[*] Important cookies:')
            for k, v in result['important'].items():
                print(f'    {k}: {v[:50]}...')
        
        elif method == 'parse':
            print('[*] Paste cookie string from browser (F12 → Console → document.cookie):')
            cookie_str = input()
            cookies = parse_cookie_string(cookie_str)
            print(f'[+] {len(cookies)} cookies parsed')
            print('\n[*] Curl command:')
            print(generate_curl_command(cookies))
            print('\n[*] Python requests code:')
            print(generate_requests_code(cookies))
        
        else:
            print(f'Unknown method: {method}')
            print('Available: chrome, playwright, parse')
    
    else:
        print('GitHub Cookie Extractor')
        print('=' * 40)
        print()
        print('Methods:')
        print('  chrome    — Extract from Chrome database (read-only, encrypted values need DPAPI)')
        print('  playwright — Open browser, login manually, extract all cookies (RECOMMENDED)')
        print('  parse     — Parse cookie string from browser console')
        print()
        print('Usage:')
        print('  python github_cookies.py playwright')
        print('  python github_cookies.py chrome')
        print('  python github_cookies.py parse')
        print()
        print('Quick manual method:')
        print('  1. Buka Chrome → login github.com')
        print('  2. F12 → Console → document.cookie')
        print('  3. Copy hasilnya')
        print('  4. Jalankan: python github_cookies.py parse')
        print('  5. Paste cookie string')
