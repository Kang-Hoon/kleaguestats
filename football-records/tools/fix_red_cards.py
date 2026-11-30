#!/usr/bin/env python3
"""연맹 사이트의 '경고누적'(같은 경기 두 번째 경고로 인한 퇴장) 이벤트를 RED 이벤트로 추가.

사이트는 이 퇴장을 '퇴장'이 아니라 '경고누적' 하나로만 적어 둔다(첫 경고는 '경고'로 따로 있음).
규칙: 같은 선수가 같은 경기에서 먼저 '경고'를 받은 뒤 '경고누적'이 나오면 그 시각의 RED 로 본다.
(첫 경고 없이 나오는 '경고누적'은 사이트가 끼워 넣은 잡음이라 무시.)  이미 같은 선수·분의 RED 가 있으면 건너뜀.
사용: python3 tools/fix_red_cards.py [--apply] LEAGUE:SEASON=RAW_DIR ...   (LEAGUE: K리그1 | K리그2 | 승강 플레이오프 — 원본 종류 이름. 데이터의 플레이오프 경기는 모두 league '플레이오프')
"""
import csv, json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from import_kleague import SHORT, minute

D = os.path.join(os.path.dirname(__file__), '..', 'data')
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n + '.csv'), encoding='utf-8')))
apply_ = '--apply' in sys.argv
M, R, E = rd('matches'), rd('roster'), rd('events')
tname = {r['team_code']: r['name'] for r in rd('teams')}
mkey = {(m['season'], m['date'], m['home_team'], m['away_team']): m for m in M}
by3 = defaultdict(list)
for r in R:
    if r['kleague_id']: by3[(r['kleague_id'], r['team'], re.search(r'-(\d{2})-', r['player_id']).group(1))].append(r)
evm = defaultdict(list)
for e in E: evm[e['match_id']].append(e)
n0 = max(int(re.sub(r'\D', '', e['event_id']) or 0) for e in E)
new, skipped, already = [], [], 0
for spec in [a for a in sys.argv[1:] if not a.startswith('--')]:
    left, raw = spec.split('='); lg, yr = left.split(':'); YY = yr[2:]
    games = json.load(open(os.path.join(raw, 'games_index.json'), encoding='utf-8'))
    for g in games:
        p = os.path.join(raw, 'games', str(g['gameId']), 'matchInfo.json')
        if not os.path.exists(p): continue
        info = json.load(open(p, encoding='utf-8'))['data']
        if info.get('gameStatus') != 'FE': continue
        hn, an = tname.get(SHORT.get(g['homeTeamName'])), tname.get(SHORT.get(g['awayTeamName']))
        m = mkey.get((yr, g['gameDate'].replace('/', '-'), hn, an))
        if not m or (lg != '*' and m['league'] != lg and not (lg in ('K리그2', '승강 플레이오프') and m['league'] == '플레이오프')): continue
        tl = [(h, k, e) for h, k in enumerate(('firstHalf', 'secondHalf', 'EfirstHalf', 'EsecondHalf'), 1) for e in info.get(k) or []]
        seen = set()
        for h, k, e in tl:
            if e['eventName'] != '경고누적' or not e.get('playerId'): continue
            key = (h, e['timeMin'], e['timeSec'], e['playerId'])
            if key in seen: continue
            seen.add(key)
            prior = [1 for hh, kk, x in tl if x['playerId'] == e['playerId'] and x['eventName'] == '경고' and (hh, x['timeMin'], x['timeSec']) < (h, e['timeMin'], e['timeSec'])]
            if not prior: continue
            team = e['teamName']; tn = tname.get(SHORT.get(team))
            cand = by3.get((e['playerId'], tn, YY), [])
            ids = {x['player_id'] for x in evm[m['match_id']] if x['type'] in ('START', 'SUB_IN')}
            c2 = [r for r in cand if r['player_id'] in ids]
            if len(c2) != 1: skipped.append(f"{m['match_id']} {e['playerName']} {e['timeMin']}분: 출전 선수 행을 확정 못 함 ({len(c2)}개)"); continue
            pid = c2[0]['player_id']
            mi, ex = minute({1: 1, 2: 2, 3: 3, 4: 4}[h], e['timeMin'])
            if any(x['type'] == 'RED' and x['player_id'] == pid for x in evm[m['match_id']]): already += 1; continue
            n0 += 1
            src = next((x['source'] for x in evm[m['match_id']] if x['source']), '')
            new.append(dict(event_id=f'E{n0:05d}', match_id=m['match_id'], minute=str(mi), extra_minute=str(ex) if ex else '', type='RED', player_id=pid,
                            team=c2[0]['team'], related_player_id='', source=src, note='경고 누적 퇴장'))
print(f'추가할 퇴장 {len(new)}건 · 이미 있음 {already} · 확정 못 한 {len(skipped)}')
for s in skipped[:20]: print('  건너뜀:', s)
if apply_ and new:
    fn = list(E[0].keys())
    w = csv.DictWriter(open(os.path.join(D, 'events.csv'), 'w', encoding='utf-8', newline=''), fieldnames=fn); w.writeheader(); w.writerows(E + new)
    print('저장')
