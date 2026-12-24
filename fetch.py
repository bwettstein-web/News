#!/usr/bin/env python3
"""Fetches every source in sources.txt and writes feeds.json for the app.
Runs on GitHub Actions (see .github/workflows/update.yml). Standard library only."""
import json, re, time, hashlib, html, os
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
KEEP_DAYS = 30
PER_SOURCE = 60
CACHE_FILE = 'resolved.json'


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9',
                                               'Cookie': 'CONSENT=YES+1; SOCS=CAI'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode(r.headers.get_content_charset() or 'utf-8', 'replace')


def local(tag):
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''


def child(el, *names):
    for c in el:
        if local(c.tag) in names:
            return c
    return None


def text(el, *names):
    c = child(el, *names)
    return (c.text or '').strip() if c is not None and c.text else ''


def parse_date(s):
    if not s:
        return 0
    try:
        return int(parsedate_to_datetime(s).timestamp() * 1000)
    except Exception:
        pass
    try:
        return int(datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp() * 1000)
    except Exception:
        return 0


def parse_feed(body):
    body = body.lstrip('\ufeff \r\n\t')
    if not body.startswith('<'):
        return None
    try:
        root = ET.fromstring(body.encode('utf-8'))
    except ET.ParseError:
        return None
    kind = local(root.tag)
    if kind not in ('rss', 'feed', 'RDF'):
        return None
    ch = child(root, 'channel')
    chan = root if kind == 'feed' or ch is None else ch
    title = html.unescape(text(chan, 'title'))
    au = child(chan, 'author')
    author = html.unescape(text(au, 'name')) if au is not None else ''
    entries = [e for e in root if local(e.tag) == 'entry'] if kind == 'feed' else [e for e in root.iter() if local(e.tag) == 'item']
    out = []
    for e in entries:
        if kind == 'feed':
            links = [c for c in e if local(c.tag) == 'link']
            pick = next((l for l in links if l.get('rel') in (None, 'alternate')), links[0] if links else None)
            link = pick.get('href', '') if pick is not None else ''
        else:
            link = text(e, 'link')
            if not link:
                g = text(e, 'guid')
                link = g if g.startswith('http') else ''
        if not link:
            enc = child(e, 'enclosure')
            if enc is not None and (enc.get('url') or '').startswith('http'):
                link = enc.get('url')
        thumb = ''
        img = child(e, 'image')
        if img is not None and (img.get('href') or '').startswith('http'):
            thumb = img.get('href')
        vid = text(e, 'videoId')
        if vid:
            thumb = f'https://i.ytimg.com/vi/{vid}/mqdefault.jpg'
        if not thumb:
            for c in e.iter():
                n = local(c.tag)
                if n == 'thumbnail' and c.get('url'):
                    thumb = c.get('url'); break
                if n in ('content', 'enclosure') and c.get('url') and re.search(r'image|\.(jpe?g|png|webp)', (c.get('type') or '') + c.get('url'), re.I):
                    thumb = c.get('url'); break
        if not thumb:
            desc = text(e, 'encoded') or text(e, 'description') or text(e, 'content', 'summary')
            m = re.search(r'<img[^>]+src=["\']([^"\']+)', desc or '', re.I)
            if m:
                thumb = html.unescape(m.group(1))
        t = html.unescape(re.sub(r'\s+', ' ', text(e, 'title'))) or '(untitled)'
        guid = text(e, 'guid', 'id') or link or t
        out.append({'title': t, 'link': link if link.startswith('http') else '',
                    'date': parse_date(text(e, 'published', 'pubDate', 'updated', 'date', 'issued')),
                    'thumb': thumb if thumb.startswith('http') else '', 'guid': guid,
                    'short': '/shorts/' in link})
    return {'title': title, 'author': author, 'items': out}


def scrape(url, old_dates):
    """For sites with no working feed: read article links straight off a page."""
    body = get(url)
    host = urllib.parse.urlparse(url).hostname
    title = re.search(r'<title[^>]*>(.*?)</title>', body, re.S | re.I)
    seen, out = set(), []
    now = int(time.time() * 1000)
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', body, re.S | re.I):
        href = urllib.parse.urljoin(url, html.unescape(m.group(1)))
        u = urllib.parse.urlparse(href)
        if u.hostname != host or href.rstrip('/') == url.rstrip('/'):
            continue
        if re.search(r'/(page|tag|category|author|about|contact|privacy|terms|search|login|feed|newsletter)(/|$)', u.path):
            continue
        t = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', m.group(2)))).strip()
        if len(t) < 25 or len(t) > 200 or href in seen:
            continue
        seen.add(href)
        out.append({'title': t, 'link': href, 'date': old_dates.get(href, now), 'thumb': '', 'guid': href, 'short': False})
        if len(out) >= 40:
            break
    if not out:
        raise ValueError('no articles found on that page')
    name = html.unescape(title.group(1)).strip() if title else host
    return {'title': re.split(r'\s[|\-\u2013]\s', name)[-1].strip() or host, 'author': '', 'items': out}


UNITS = {'s': 1, 'sec': 1, 'second': 1, 'm': 60, 'min': 60, 'minute': 60, 'h': 3600, 'hr': 3600, 'hour': 3600,
         'd': 86400, 'day': 86400, 'w': 604800, 'wk': 604800, 'week': 604800, 'mo': 2592000, 'month': 2592000,
         'y': 31536000, 'yr': 31536000, 'year': 31536000}


HELD_NOW = set()   # members-only videos seen this run


def videos_tab(channel_id, old_dates, held_before=()):
    """The channel's Videos tab: regular uploads only (no Shorts, no live streams)."""
    page = get(f'https://www.youtube.com/channel/{channel_id}/videos')
    m = re.search(r'var ytInitialData = (\{.*?\});</script>', page, re.S)
    if not m:
        raise ValueError('YouTube page did not load')
    data = json.loads(m.group(1))
    found = []

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get('lockupViewModel'), dict):
                found.append(o['lockupViewModel'])
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(data)
    name = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    now = int(time.time() * 1000)
    out = []
    for lv in found:
        vid = lv.get('contentId')
        if not vid or lv.get('contentType') != 'LOCKUP_CONTENT_TYPE_VIDEO':
            continue
        texts = re.findall(r'"content": "((?:[^"\\]|\\.){1,300})"', json.dumps(lv, ensure_ascii=False))
        texts = [json.loads('"' + t + '"') for t in texts]
        if not texts:
            continue
        when = next((t for t in texts if re.search(r'\bago\b', t)), '')
        if re.search(r'stream|premier|live', when, re.I):
            continue
        guid = 'yt:video:' + vid
        if 'BADGE_MEMBERS_ONLY' in json.dumps(lv) or any(t in ('Members only', 'Members first') for t in texts):
            HELD_NOW.add(vid)   # members-only or members-first: wait until it's free for everyone
            continue
        date = old_dates.get(guid)
        if not date and vid in held_before:
            date = now          # just became public: show it as new
        if not date:
            tm = re.search(r'(\d+)\s*(mo|[a-z]+?)s?\s+ago', when.lower())
            secs = int(tm.group(1)) * UNITS.get(tm.group(2), 86400) if tm else 0
            date = now - secs * 1000
        out.append({'title': texts[0], 'link': 'https://www.youtube.com/watch?v=' + vid, 'date': date,
                    'thumb': f'https://i.ytimg.com/vi/{vid}/mqdefault.jpg', 'guid': guid, 'short': False, 'v': 1})
    if not out:
        raise ValueError('no videos found on the Videos tab')
    return {'title': html.unescape(name.group(1)) if name else '', 'author': '', 'items': out}


def resolve(line):
    """Turn what the user typed into (kind, feed_url, site)."""
    s = line.strip()
    if re.fullmatch(r'@[\w.\-]+', s):
        s = 'https://www.youtube.com/' + s
    if not re.match(r'https?://', s, re.I):
        s = 'https://' + s
    u = urllib.parse.urlparse(s)
    host = u.hostname or ''
    if re.search(r'(^|\.)youtube\.com$|^youtu\.be$', host):
        q = urllib.parse.parse_qs(u.query)
        if u.path.startswith('/feeds/'):
            return 'yt', s, s
        if 'list' in q and ('v' not in q or u.path == '/playlist'):
            return 'yt', 'https://www.youtube.com/feeds/videos.xml?playlist_id=' + q['list'][0], s
        m = re.search(r'/channel/(UC[\w-]{22})', u.path)
        if m:
            return 'yt', 'https://www.youtube.com/feeds/videos.xml?channel_id=' + m.group(1), s
        page = get(s)
        m = (re.search(r'feeds/videos\.xml\?channel_id=(UC[\w-]{22})', page) or
             re.search(r'"externalId":"(UC[\w-]{22})"', page) or
             re.search(r'"channelId":"(UC[\w-]{22})"', page))
        if not m:
            raise ValueError("couldn't find that YouTube channel")
        return 'yt', 'https://www.youtube.com/feeds/videos.xml?channel_id=' + m.group(1), s
    if host == 'podcasts.apple.com':
        m = re.search(r'id(\d+)', u.path)
        if not m:
            raise ValueError('no podcast id in that link')
        info = json.loads(get('https://itunes.apple.com/lookup?id=' + m.group(1)))
        feed = next((r.get('feedUrl') for r in info.get('results', []) if r.get('feedUrl')), '')
        if not feed:
            raise ValueError('Apple did not list a feed for that podcast')
        return 'web', feed, s
    body = get(s)
    if parse_feed(body):
        return 'web', s, f'{u.scheme}://{host}'
    cands = []
    for m in re.finditer(r'<link[^>]+>', body, re.I):
        tag = m.group(0)
        if re.search(r'rel=["\'][^"\']*alternate', tag, re.I) and re.search(r'type=["\'][^"\']*(rss|atom|xml)', tag, re.I):
            h = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if h:
                cands.append(urllib.parse.urljoin(s, html.unescape(h.group(1))))
    origin = f'{u.scheme}://{host}'
    cands += [origin + p for p in ('/feed', '/rss', '/feed.xml', '/rss.xml', '/atom.xml', '/index.xml', '/feeds/posts/default')]
    for c in dict.fromkeys(cands):
        try:
            if parse_feed(get(c)):
                return 'web', c, origin
        except Exception:
            pass
    raise ValueError('no news feed found on that site')


def main():
    lines = []
    for l in open('sources.txt', encoding='utf-8'):
        l = l.strip()
        if l and not l.startswith('#'):
            lines.append(l)
    cache = {}
    if os.path.exists(CACHE_FILE):
        try:
            cache = json.load(open(CACHE_FILE))
        except Exception:
            cache = {}
    old = {}
    if os.path.exists('feeds.json'):
        try:
            old = json.load(open('feeds.json'))
        except Exception:
            old = {}
    old_names = {s['id']: s.get('name') for s in old.get('sources', [])}
    cutoff = (time.time() - KEEP_DAYS * 86400) * 1000

    def work(line):
        sid = 'g' + hashlib.md5(line.encode()).hexdigest()[:10]
        src = {'id': sid, 'input': line, 'name': old_names.get(sid) or line, 'kind': 'web', 'feed': '', 'site': '', 'error': ''}
        items = []
        try:
            if line.lower().startswith('scrape:'):
                page = line.split(':', 1)[1].strip()
                old_dates = {i['link']: i['date'] for i in old.get('items', []) if i.get('src') == sid}
                parsed = scrape(page, old_dates)
                src.update(kind='web', feed=page, site=page)
                src['name'] = parsed['title'][:60]
                items.extend(dict(it, src=sid) for it in parsed['items'])
                return src, items
            if line in cache:
                kind, feed, site = cache[line]
            else:
                kind, feed, site = resolve(line)
                cache[line] = [kind, feed, site]
            src.update(kind=kind, feed=feed, site=site)
            def load(url):
                for attempt in range(3):
                    try:
                        return parse_feed(get(url))
                    except Exception:
                        if attempt == 2:
                            raise
                        time.sleep(5 + attempt * 10)
            parsed = None
            ch = re.search(r'channel_id=UC([\w-]{22})', feed)
            if kind == 'yt' and ch:
                # Only the channel's regular videos (its Videos tab): no Shorts, live streams or podcasts tab
                old_dates = {i['guid']: i['date'] for i in old.get('items', []) if i.get('src') == sid and i.get('v')}
                for attempt in range(3):
                    try:
                        parsed = videos_tab('UC' + ch.group(1), old_dates, set(old.get('held', [])))
                        break
                    except Exception:
                        if attempt == 2:
                            raise
                        time.sleep(5 + attempt * 10)
            else:
                parsed = load(feed)
            if not parsed:
                raise ValueError('not a feed')
            nm = parsed.get('author') if kind == 'yt' else ''
            nm = nm or parsed['title']
            if nm and not (kind == 'yt' and nm in ('Videos', 'Uploads')):
                src['name'] = re.sub(r'^(Uploads from|Videos from) ', '', nm)[:60]
            m = re.search(r'podcasts\.apple\.com/.*?id(\d+)', site)
            if m:
                try:
                    eps = json.loads(get(f'https://itunes.apple.com/lookup?id={m.group(1)}&entity=podcastEpisode&limit=200'))
                    pages = {r.get('episodeGuid'): r.get('trackViewUrl') for r in eps.get('results', []) if r.get('episodeGuid') and r.get('trackViewUrl')}
                    for it in parsed['items']:
                        it['link'] = pages.get(it['guid']) or it['link'] or site
                except Exception:
                    for it in parsed['items']:
                        it['link'] = it['link'] or site
            for it in parsed['items'][:PER_SOURCE]:
                if it['date'] and it['date'] < cutoff:
                    continue
                it['src'] = sid
                items.append(it)
        except Exception as e:
            src['error'] = str(e)[:120] or 'failed'
        return src, items

    with ThreadPoolExecutor(3) as ex:
        results = list(ex.map(work, lines))

    sources = [r[0] for r in results]
    items = [i for r in results for i in r[1]]
    # keep previously fetched items for sources that failed this time, so the feed doesn't empty out
    failed = {s['id'] for s in sources if s['error']}
    yt_ids = {s['id'] for s in sources if s['kind'] == 'yt'}
    items += [i for i in old.get('items', []) if i.get('src') in failed and (i.get('date') or 0) >= cutoff
              and (i.get('src') not in yt_ids or i.get('v'))]  # never keep old Shorts/live items
    items.sort(key=lambda i: i.get('date') or 0, reverse=True)

    held = HELD_NOW | {v for v in old.get('held', []) if any(s['error'] and s['kind'] == 'yt' for s in sources)}
    payload = {'sources': sources, 'items': items, 'held': sorted(held)}
    digest = hashlib.md5(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    if digest == old.get('digest'):
        print('no changes')
        return
    payload['digest'] = digest
    payload['updated'] = int(time.time() * 1000)
    json.dump(payload, open('feeds.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump({k: v for k, v in cache.items() if k in lines}, open(CACHE_FILE, 'w'), indent=1)
    print(f'{len(sources)} sources, {len(items)} items, {len(failed)} failed')
    for s in sources:
        if s['error']:
            print('  failed:', s['input'], '-', s['error'])


if __name__ == '__main__':
    main()
