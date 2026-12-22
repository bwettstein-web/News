import re, fetch
for vid in ['NMvJ25rnIzk','l6FYeFumuJs']:
    p = fetch.get('https://www.youtube.com/watch?v=' + vid)
    print(vid, re.findall(r'<title>.{0,80}', p)[:1], re.findall(r'"playabilityStatus":\{.{0,150}', p)[:1], 'ytInitialPlayerResponse' in p, re.findall(r'"status":"[A-Z_]+"', p)[:3])
