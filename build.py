#!/usr/bin/env python3
"""Builds the static "B2B Ads Radar" site: recent LinkedIn ads of well-known software brands, read from
LinkedIn's public Ad Library with the LinkedIn Ad Library Monitor Actor on Apify.

Usage: APIFY_TOKEN=... python3 build.py   -> writes docs/ (published to GitHub Pages)
"""
from __future__ import annotations

import html
import json
import os
import re
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE = 'https://eladlydev.github.io/b2b-ads-radar'
ACTOR = 'https://apify.com/eladlydev/linkedin-ad-library-monitor'
INDEXNOW_KEY = '8c9cb479ec573a4fa1245e710a67db64'  # public by design: IndexNow verifies it from the site
BRANDS = ['HubSpot', 'Salesforce', 'Notion', 'Stripe', 'Slack', 'Asana', 'monday.com', 'ClickUp', 'Airtable', 'Zapier', 'Shopify', 'Canva',
          'Figma', 'Miro', 'Atlassian', 'Zoom', 'Dropbox', 'Intercom', 'Zendesk', 'Mailchimp', 'Klaviyo', 'Semrush', 'Ahrefs', 'Webflow',
          'Datadog', 'Snowflake', 'Databricks', 'MongoDB', 'Cloudflare', 'Okta', 'Gong', 'Apollo.io', 'ZoomInfo', 'Rippling', 'Deel', 'Gusto',
          'Ramp', 'Brex', 'Adyen', 'Wiz', 'CrowdStrike', 'ServiceNow', 'Workday', 'Adobe', 'Grammarly', 'Loom', 'Calendly', 'DocuSign',
          'OpenAI', 'Anthropic']
PER_BRAND = 20
OUT = Path(__file__).parent / 'docs'
CSS = """
:root{--bg:#f7f9fc;--card:#fff;--ink:#141c2b;--mut:#5d6779;--line:#e0e6ef;--acc:#0a66c2;--tag:#e8f1fb}
@media(prefers-color-scheme:dark){:root{--bg:#0f131a;--card:#171d27;--ink:#e8edf5;--mut:#98a3b5;--line:#262f3d;--acc:#6db3f5;--tag:#16283c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:860px;margin:0 auto;padding:28px 18px 60px}a{color:var(--acc)}h1{font-size:1.9rem;line-height:1.2;margin:.2em 0 .3em}
h2{font-size:1.1rem;margin:2em 0 .6em;color:var(--mut);font-weight:600;border-bottom:1px solid var(--line);padding-bottom:.3em}
.lead{color:var(--mut);margin:0 0 1em}.nav{font-size:.9rem;margin-bottom:1.2em}.nav a{text-decoration:none}
.ad{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:13px 15px;margin:10px 0}
.ad h3{margin:0 0 .3em;font-size:1.02rem;font-weight:600}.ad p{margin:.3em 0;white-space:pre-line}
.m{color:var(--mut);font-size:.88rem;margin-top:6px}.tag{display:inline-block;background:var(--tag);color:var(--acc);border-radius:99px;padding:0 8px;font-size:.78rem;margin-right:6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px;padding:0;list-style:none}
.grid a{display:block;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;text-decoration:none;color:var(--ink);font-weight:600}
.grid span{display:block;color:var(--mut);font-weight:400;font-size:.88rem}
.cta{background:var(--tag);border-radius:12px;padding:14px 16px;margin:2em 0 1em}.cta p{margin:.2em 0}
footer{color:var(--mut);font-size:.85rem;margin-top:2.5em;border-top:1px solid var(--line);padding-top:1em}
"""


def fetch() -> list[dict]:
    body = {'advertisers': BRANDS, 'exactAdvertiserName': True, 'dateRange': 'last-30-days', 'maxResultsPerSearch': PER_BRAND,
            'monitorName': 'b2b-ads-radar-site', 'maxConcurrency': 6}
    hdr = {'Content-Type': 'application/json', 'Authorization': f"Bearer {os.environ['APIFY_TOKEN']}"}
    api = 'https://api.apify.com/v2'

    def call(url: str, data: bytes | None = None) -> dict | list:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdr), timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as err:
            if err.code != 401 or data is not None:
                raise
            # The Apify CLI login is an hourly token: let the CLI renew it, then retry this read once.
            import subprocess
            subprocess.run(['/home/ubuntu/.local/bin/apify', 'api', 'users/me'], capture_output=True)
            auth = json.loads(Path('/home/ubuntu/.apify/auth.json').read_text())
            hdr['Authorization'] = f"Bearer {auth['profiles'][auth['activeProfile']]['token']}"
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as r:
                return json.load(r)
    run = call(f'{api}/acts/eladlydev~linkedin-ad-library-monitor/runs?waitForFinish=60', json.dumps(body).encode())['data']
    for _ in range(60):
        if run['status'] not in ('READY', 'RUNNING'):
            break
        run = call(f"{api}/actor-runs/{run['id']}?waitForFinish=60")['data']
    if run['status'] != 'SUCCEEDED':
        raise SystemExit(f"run {run['id']} ended {run['status']}")
    return call(f"{api}/datasets/{run['defaultDatasetId']}/items?clean=1&limit=20000")


def e(s) -> str:
    return html.escape(str(s or ''), quote=True)


def slug(name: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def page(path: str, title: str, desc: str, body: str) -> None:
    url = f'{BASE}/{path}'
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{url}">
<style>{CSS}</style></head><body><main>{body}
<footer>Independent listing for research and inspiration, not affiliated with LinkedIn or the advertisers shown. Ad texts are quoted from LinkedIn's public <a href="https://www.linkedin.com/ad-library/" rel="nofollow">Ad Library</a> and belong to their advertisers; each ad links to its official library page.
Updated daily with <a href="{ACTOR}">LinkedIn Ad Library Monitor</a> on Apify, by <a href="https://apify.com/eladlydev">EladlyDev</a>. See also: <a href="https://eladlydev.github.io/ai-jobs-radar/">AI Jobs Radar</a> and <a href="https://eladlydev.github.io/events-radar/">AI &amp; Tech Events Radar</a>. Also: <a href="https://eladlydev.github.io/shopify-app-radar/">Shopify App Radar</a>, ratings and complaints of popular Shopify apps.</footer></main></body></html>"""
    f = OUT / path / 'index.html'
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(doc, encoding='utf-8')


def cta(brand: str | None = None) -> str:
    who = f'{brand}, your competitors' if brand else 'your competitors'
    return f"""<div class="cta"><p><strong>Want every ad, not a sample, or an alert when a competitor launches a new one?</strong></p>
<p>This site is built with <a href="{ACTOR}">LinkedIn Ad Library Monitor</a>. Run it for {e(who)} or any keyword and get full ad texts, headlines, landing pages, media links and run dates as JSON, CSV or Excel. Schedule it and send only new ads to Slack, email or Google Sheets. No login needed.</p></div>"""


def ad_html(r: dict, show_brand: bool) -> str:
    text = (r.get('bodyText') or '').strip()
    if len(text) > 700:
        text = text[:700].rsplit(' ', 1)[0] + ' …'
    head = r.get('headline') or ''
    tags = ''.join(f'<span class="tag">{e(t)}</span>' for t in (r.get('adFormat'), f"Button: {r['ctaText']}" if r.get('ctaText') else '') if t)
    by = f"{e(r['advertiserName'])} · " if show_brand else ''
    return f"""<div class="ad">{f'<h3>{e(head)}</h3>' if head else ''}{f'<p>{e(text)}</p>' if text else ''}
<div class="m">{tags}</div><div class="m">{by}<a href="{e(r['url'])}" rel="nofollow noopener">View this ad in LinkedIn's Ad Library</a></div></div>"""


def main() -> None:
    rows = [r for r in fetch() if r.get('url') and (r.get('bodyText') or r.get('headline'))]
    today = datetime.now(timezone.utc)
    stamp = today.strftime('%B %-d, %Y')
    names = {b.lower(): b for b in BRANDS}
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        b = names.get((r.get('search') or '').lower())
        if b:
            by[b].append(r)
    OUT.mkdir(exist_ok=True)
    (OUT / '.nojekyll').write_text('')
    urls, cards = [f'{BASE}/'], []
    for b in BRANDS:
        ads = by.get(b) or []
        if len(ads) < 3:
            continue
        s = slug(b)
        formats = Counter(a.get('adFormat') or 'Other' for a in ads).most_common(3)
        ctas = Counter(a['ctaText'] for a in ads if a.get('ctaText')).most_common(3)
        facts = 'Most used formats: ' + ', '.join(f'{f} ({n})' for f, n in formats) + '.' + (' Most used buttons: ' + ', '.join(f'{c} ({n})' for c, n in ctas) + '.' if ctas else '')
        body = f"""<div class="nav"><a href="../">← All brands</a></div><h1>{e(b)} LinkedIn Ads: Recent Examples</h1>
<p class="lead">{len(ads)} recent LinkedIn ads from {e(b)} that ran in the last 30 days, with headline, ad copy, format and call to action. {e(facts)} Updated {stamp}.</p>""" + \
            ''.join(ad_html(a, False) for a in ads) + cta(b)
        page(f'{s}/', f'{b} LinkedIn Ads: {len(ads)} Recent Ad Examples, Copy and Headlines', f'See {len(ads)} recent LinkedIn ads from {b}: headlines, ad copy, formats and calls to action, each linked to LinkedIn\'s Ad Library. Updated daily.', body)
        cards.append(f'<li><a href="{s}/">{e(b)}<span>{len(ads)} recent ads</span></a></li>')
        urls.append(f'{BASE}/{s}/')
    total = sum(len(v) for k, v in by.items() if len(v) >= 3)
    latest = [by[b][0] for b in BRANDS if len(by.get(b) or []) >= 3][:12]
    body = f"""<h1>B2B Ads Radar</h1><p class="lead">{total} recent LinkedIn ads from {len(cards)} well-known software brands: the headlines, copy, formats and calls to action they are running right now. A free swipe file for B2B marketers, refreshed every day. Updated {stamp}.</p>
<ul class="grid">{''.join(cards)}</ul><h2>One recent ad from each of the first brands</h2>{''.join(ad_html(a, True) for a in latest)}{cta()}"""
    page('', f'B2B Ads Radar: LinkedIn Ad Examples from {len(cards)} Software Brands, Updated Daily', f'{total} recent LinkedIn ads from {len(cards)} software brands such as HubSpot, Salesforce, Notion and Stripe: headlines, ad copy, formats and calls to action. Updated daily.', body)
    (OUT / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                                     ''.join(f'<url><loc>{u}</loc><lastmod>{today:%Y-%m-%d}</lastmod><changefreq>daily</changefreq></url>' for u in urls) + '</urlset>')
    (OUT / f'{INDEXNOW_KEY}.txt').write_text(INDEXNOW_KEY)
    (OUT / 'urls.json').write_text(json.dumps(urls))
    (OUT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n')
    print(f'{total} ads, {len(cards)} brand pages; brands without enough ads: {[b for b in BRANDS if len(by.get(b) or []) < 3]}')


if __name__ == '__main__':
    main()
