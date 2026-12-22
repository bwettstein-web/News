import re, fetch
for vid in ['NMvJ25rnIzk','l6FYeFumuJs','5TT-8dsBxfc','dQw4w9WgXcQ']:
    p = fetch.get('https://www.youtube.com/watch?v=' + vid)
    print(vid, [m for m in ['liveBroadcastDetails','isLiveNow','isLiveContent','wasLive','"isLive"','startTimestamp','LIVE_STREAM','isLiveBroadcast','"live"'] if m in p], re.findall(r'.{30}isLiveContent.{20}', p)[:2], re.findall(r'.{20}liveBroadcastDetails.{60}', p)[:1])
