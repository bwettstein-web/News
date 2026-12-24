import re, json, fetch
ids = {v[1].split('channel_id=')[1] for v in json.load(open('resolved.json')).values() if v[0] == 'yt' and 'channel_id=' in v[1]}
for cid in ids:
    try:
        p = fetch.get(f'https://www.youtube.com/channel/{cid}/videos')
        d = json.loads(re.search(r'var ytInitialData = (\{.*?\});</script>', p, re.S).group(1))
        found = []
        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get('lockupViewModel'), dict): found.append(o['lockupViewModel'])
                for x in o.values(): walk(x)
            elif isinstance(o, list):
                for x in o: walk(x)
        walk(d)
        for lv in found:
            s = json.dumps(lv)
            if re.search(r'member', s, re.I):
                print('HIT', cid, lv.get('contentId'), [m for m in set(re.findall(r'"[A-Za-z_]*MEMBER[A-Za-z_]*"|"[^"]{0,30}[Mm]ember[^"]{0,30}"', s))][:8])
    except Exception as e:
        print('ERR', cid, e)
print('DONE')
