import sys, os, urllib.request
os.makedirs('out', exist_ok=True)
for spec in sys.argv[1:]:
    y, gid, *mt = spec.split(':'); ms = mt[0] if mt else '1'; lg = mt[1] if len(mt) > 1 else ms
    h = urllib.request.urlopen(urllib.request.Request(f'https://www.kleague.com/match.do?year={y}&meetSeq={ms}&gameId={gid}&leagueId={lg}&startTabNum=1', headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read().decode('utf-8', 'replace')
    open(f'out/{y}_{gid}_{ms}_{lg}.html', 'w', encoding='utf-8').write(h); print(spec, len(h))
