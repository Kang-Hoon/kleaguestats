"""2013년 이전 데이터 존재 확인: 연도 x meetSeq 별 라운드·경기 수, 첫 경기의 matchInfo/상세 응답 크기."""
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
for y in [2013, 2012, 2011, 2010, 2005, 2000, 1995, 1990, 1985, 1983]:
    for ms in range(1, 13):
        time.sleep(0.2)
        rl = post('/api/ddf/match/getRoundList.do', year=str(y), meetSeq=str(ms))
        rounds = ((rl.get('data') or {}).get('roundList')) if isinstance(rl, dict) else None
        if y in (2013, 2012) and ms <= 3: res.append({'year': y, 'meet': ms, 'raw': str(rl)[:200]})
        if not rounds: continue
        gs = []
        for r in rounds:
            g = post('/api/ddf/match/getRoundGameList.do', year=str(y), meetSeq=str(ms), roundId=str(r))
            for x in ((g.get('data') or {}).get('roundGameList') or []): x['_round'] = r; gs.append(x)
            time.sleep(0.1)
        e = {'year': y, 'meet': ms, 'rounds': len(rounds), 'games': len(gs), 'sample': gs[:1]}
        if gs:
            g0 = gs[0]; gid = str(g0['gameId'])
            mi = post('/api/ddf/match/matchInfo.do', year=str(y), meetSeq=str(ms), gameId=gid)
            d = mi.get('data') or {}
            e['mi_keys'] = sorted(d.keys())[:40]; e['mi_status'] = d.get('gameStatus')
            e['mi_events'] = {k: len(d.get(k) or []) for k in ('firstHalf', 'secondHalf') if isinstance(d.get(k), list)}
            det = post('/api/ddf/match/getMatchRecordAllDetail.do', year=str(y), yearTst=str(y), meetSeq=str(ms), gameId=gid, gameIdTst=gid, homeTeam=g0['homeTeam'], awayTeam=g0['awayTeam'], roundId=str(g0['_round']))
            dd = det.get('data') or {}
            e['det_H'] = len(dd.get('listH') or []); e['det_A'] = len(dd.get('listA') or [])
        res.append(e); print(y, ms, e['rounds'], e['games'], e.get('mi_events'), e.get('det_H'), flush=True)
json.dump(res, open('out/pre_probe.json', 'w', encoding='utf-8'), ensure_ascii=False)
