"""K리그 경기 페이지(match.do)의 라인업 표에서 팀별 감독(감독/감독대행 행)만 뽑아 저장.
사용: python3 kleague_coach.py YEAR OUTDIR  (meetSeq 1,2,3 모두 시도)
저장: OUTDIR/coach_<meet>.json = [{gameId, date, home, away, hn, an, round, coaches:[{tid,pos,name,coach_id}]}]
"""
import os, re, sys, json, time, urllib.request, urllib.parse
from bs4 import BeautifulSoup
YEAR, OUT = sys.argv[1], sys.argv[2]
UA = {'User-Agent': 'Mozilla/5.0 (compatible; football-records)', 'Accept-Language': 'ko', 'X-Requested-With': 'XMLHttpRequest',
      'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'}
B = 'https://www.kleague.com'
def call(req, tries=4):
    err = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=40) as r: return r.read().decode('utf-8', 'replace')
        except Exception as e:
            err = repr(e); time.sleep(2 * (i + 1))
    raise RuntimeError(err)
def post(ep, **kw): return json.loads(call(urllib.request.Request(B + ep, data=urllib.parse.urlencode(kw).encode(), headers=UA)))
def page(meet, gid): return call(urllib.request.Request(f'{B}/match.do?year={YEAR}&meetSeq={meet}&gameId={gid}&leagueId={meet}&startTabNum=1', headers={'User-Agent': UA['User-Agent']}))
def coaches(h):
    out = []
    for tb in BeautifulSoup(h, 'html.parser').select('div.box table'):
        tid = None
        m = re.search(r"playerDetailPop\('(K\d+)'", str(tb))
        if m: tid = m.group(1)
        for tr in tb.find_all('tr'):
            td = [x.get_text(' ', strip=True) for x in tr.find_all('td')]
            if len(td) >= 3 and '감독' in td[1]:
                cid = re.search(r'playerId=(\d+)', tr.get('onclick') or '')
                out.append({'tid': tid, 'pos': td[1], 'name': td[2], 'coach_id': cid.group(1) if cid else None})
    return out
os.makedirs(OUT, exist_ok=True)
for meet in (1, 2, 3):
    try: rounds = post('/api/ddf/match/getRoundList.do', year=YEAR, meetSeq=meet)['data']['roundList']
    except Exception as e: print(YEAR, meet, 'no rounds', repr(e)[:80]); continue
    res = []
    for r in rounds:
        try: gl = post('/api/ddf/match/getRoundGameList.do', year=YEAR, meetSeq=meet, roundId=str(r))['data']['roundGameList']
        except Exception as e: print('round fail', r); continue
        for g in gl:
            if not g.get('homeTeam'): continue
            try: c = coaches(page(meet, g['gameId']))
            except Exception as e: c = None
            res.append({'gameId': g['gameId'], 'date': g['gameDate'], 'home': g['homeTeam'], 'away': g['awayTeam'], 'hn': g.get('homeTeamName'), 'an': g.get('awayTeamName'), 'round': r, 'coaches': c})
            time.sleep(0.15)
        time.sleep(0.2)
    json.dump(res, open(f'{OUT}/coach_{meet}.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print(YEAR, meet, 'games', len(res), 'with coaches', sum(1 for x in res if x['coaches']), flush=True)
