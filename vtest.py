import re, json, fetch
p = fetch.get('https://www.youtube.com/channel/UC_7aK9PpYTqt08ERh1MewlQ/videos')
d = json.loads(re.search(r'var ytInitialData = (\{.*?\});</script>', p, re.S).group(1))
found=[]
def walk(o):
    if isinstance(o, dict):
        if 'lockupViewModel' in o: found.append(o['lockupViewModel'])
        for x in o.values(): walk(x)
    elif isinstance(o, list):
        for x in o: walk(x)
walk(d)
print('N', len(found))
s=json.dumps(found[0])
print('KEYS', list(found[0].keys()))
print('CID', found[0].get('contentId'), found[0].get('contentType'))
print('TXT', re.findall(r'"content": "([^"]{2,120})"', s)[:12])
