# My feed

A compact all-in-one feed for YouTube channels and news sites, with alerts for new videos.

## Put it on GitHub Pages
1. Create a new public repository on github.com (for example `news`).
2. Tap **Add file > Upload files** and upload every file in this folder.
3. Go to **Settings > Pages**, set Source to **Deploy from a branch**, pick `main` and `/ (root)`, and save.
4. After a minute or two your app is at `https://YOUR-NAME.github.io/news/`.
5. Open that link in Chrome on your phone, tap the menu, then **Add to Home screen / Install app**.
6. In the app, open Settings and turn on **Alert me about new videos**, then allow notifications.

## Adding sources
Tap **+** and paste links, one per line: `@channelname`, YouTube channel or playlist links, website addresses, or RSS links.

## How feeds load
GitHub fetches everything in `sources.txt` about every 15 minutes (see `.github/workflows/update.yml`) and saves it as `feeds.json`, which the app reads. To add or remove sources, edit `sources.txt` on GitHub and commit.
