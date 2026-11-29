import os, json, time, urllib.request, urllib.parse
UA = {'User-Agent': 'Mozilla/5.0 (compatible; football-records-probe)', 'Accept-Language': 'ko', 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'}
B = 'https://www.kleague.com'
def post(ep, **kw):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(B + ep, data=urllib.parse.urlencode(kw).encode(), headers=UA), timeout=30) as r: return json.loads(r.read().decode('utf-8', 'replace'))
        except Exception as e: err = repr(e); time.sleep(1)
    return {'error': err}
os.makedirs('out', exist_ok=True); res = []
for y in range(2013, 2027):
    for ms in range(1, 10):
        rl = post('/api/ddf/match/getRoundList.do', year=str(y), meetSeq=str(ms))
        rounds = ((rl.get('data') or {}).get('roundList')) if isinstance(rl, dict) else None
        if not rounds: res.append({'year': y, 'meet': ms, 'rounds': 0, 'err': str(rl)[:80]}); continue
        gs = []
        for r in rounds:
            g = post('/api/ddf/match/getRoundGameList.do', year=str(y), meetSeq=str(ms), roundId=str(r))
            for x in ((g.get('data') or {}).get('roundGameList') or []): x['_round'] = r; gs.append(x)
            time.sleep(0.1)
        res.append({'year': y, 'meet': ms, 'rounds': len(rounds), 'games': gs}); print(y, ms, len(rounds), len(gs), flush=True)
json.dump(res, open('out/po_probe.json', 'w', encoding='utf-8'), ensure_ascii=False)
