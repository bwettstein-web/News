import sys; sys.argv=['x']
import fetch
for vid in ['NMvJ25rnIzk','l6FYeFumuJs','5TT-8dsBxfc','dQw4w9WgXcQ']:
    try:
        p = fetch.get('https://www.youtube.com/watch?v=' + vid)
        print(vid, len(p), '"isLiveContent":true' in p, '"isLiveContent":false' in p, 'consent' in p[:5000].lower(), fetch.video_type(vid))
    except Exception as e:
        print(vid, 'ERR', e)
for u in ['https://www.youtube.com/feeds/videos.xml?channel_id=UCX6OQ3DkcsbYNE6H8uQQuVA','https://www.youtube.com/@MrBeast/videos']:
    try: print(u[-40:], len(fetch.get(u)))
    except Exception as e: print(u[-40:], 'ERR', e)
