#!/usr/bin/env python3
"""Refait manga/catalogue.json : titres et adresses des œuvres sur WEBTOON et WebComics (pages publiques).
Usage : python3 manga/faire-catalogue.py"""
import json, re, time, urllib.request, datetime, pathlib

def lire(u):
    r = urllib.request.Request(u, headers={'User-Agent': 'mangatheque-perso/1.0'})
    with urllib.request.urlopen(r, timeout=60) as f:
        return f.read().decode('utf-8', 'replace')

W = 'https://www.webtoons.com/en/'
jours = 'monday tuesday wednesday thursday friday saturday sunday complete'.split()
genres = ('action comedy drama fantasy graphic_novel heartwarming historical horror mystery romance sf '
          'slice_of_life sports super_hero supernatural thriller tiptoon').split()
wt = {}
for p in [f'originals/{j}' for j in jours] + [f'genres/{g}' for g in genres]:
    for g, s, no in re.findall(r'webtoons\.com/en/([a-z0-9-]+)/([^/"]+)/list\?title_no=(\d+)', lire(W + p)):
        if g != 'canvas':
            wt[int(no)] = (s, g)
    time.sleep(.5)

wc, libres = {}, {}
for k in (1, 2):
    x = lire(f'https://www.webcomicsapp.com/sitemap_data/book_detail{k}.xml')
    for g, s, i in re.findall(r'<loc>https://www\.webcomicsapp\.com/en/([a-z0-9-]+)/([^/<]+)/([0-9a-f]{24})<', x):
        if re.search(r'[a-z0-9]{2}', s) and re.fullmatch(r"[\w+.%'!,-]+", s):
            wc.setdefault(i, (s, g))
    for n, i in re.findall(r'/(\d+)/([0-9a-f]{24})<', x):  # chapitres listés = lisibles sans compte
        libres[i] = max(libres.get(i, 0), int(n))

if len(wt) < 1000 or len(wc) < 1000:
    raise SystemExit(f'Catalogue suspect (WEBTOON {len(wt)}, WebComics {len(wc)}) : fichier inchangé')
d = {'maj': datetime.date.today().isoformat(),
     'wt': sorted([s, g, n] for n, (s, g) in wt.items()),
     'wc': sorted([s, g, i, libres.get(i, 0)] for i, (s, g) in wc.items())}
pathlib.Path(__file__).with_name('catalogue.json').write_text(json.dumps(d, separators=(',', ':'), ensure_ascii=False), 'utf-8')
print('WEBTOON', len(wt), '· WebComics', len(wc))
