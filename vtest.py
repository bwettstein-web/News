import re, json, fetch
p = fetch.get('https://www.youtube.com/channel/UC_7aK9PpYTqt08ERh1MewlQ/videos')
m = re.search(r'var ytInitialData = (\{.*?\});</script>', p, re.S)
print('found', bool(m), len(p))
if m:
    d = json.loads(m.group(1))
    out=[]
    def walk(o):
        if isinstance(o, dict):
            if 'videoRenderer' in o and isinstance(o['videoRenderer'], dict):
                v=o['videoRenderer']; out.append((v.get('videoId'), (v.get('title',{}).get('runs') or [{}])[0].get('text'), v.get('publishedTimeText',{}).get('simpleText')))
            for x in o.values(): walk(x)
        elif isinstance(o, list):
            for x in o: walk(x)
    walk(d)
    print(len(out), out[:5])
    print(re.findall(r'"lockupViewModel"', p)[:1], p.count('"videoRenderer"'))
