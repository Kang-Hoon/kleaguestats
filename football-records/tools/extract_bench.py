#!/usr/bin/env python3
"""K리그 raw(lineup.json) → data/bench.csv : 경기 엔트리에는 있었지만 출전하지 않은 선수(벤치 미출전).

사용: python3 tools/extract_bench.py RAW_DIR [RAW_DIR ...] [--since 2026-01-01]
- 출전 = events.csv 의 START/SUB_IN. 엔트리(lineup.json rows) − 출전 = 미출전 벤치.
- 이 파일은 출전 기록이 아니다(roster.csv 에 행을 만들지 않음). 홈의 '기록 도전' 후보 선정에만 쓴다.
- 같은 match_id 행은 다시 쓰므로 여러 번 실행해도 된다.
"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_kleague import SHORT
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n + '.csv'), encoding='utf-8')))
args = [a for a in sys.argv[1:] if not a.startswith('--')]; since = '2026-01-01'
if '--since' in sys.argv: since = sys.argv[sys.argv.index('--since') + 1]; args.remove(since)
tname = {t['team_code']: t['name'] for t in rd('teams')}
mkey = {(m['date'], m['home_team'], m['away_team']): m['match_id'] for m in rd('matches')}
kid = {r['player_id']: r['kleague_id'] for r in rd('roster')}
played = {}
for e in rd('events'):
    if e['type'] in ('START', 'SUB_IN') and kid.get(e['player_id']): played.setdefault(e['match_id'], set()).add(kid[e['player_id']])
out, miss = {}, 0
for raw in args:
    for g in json.load(open(os.path.join(raw, 'games_index.json'), encoding='utf-8')):
        date = g['gameDate'].replace('/', '-')
        if date < since: continue
        try: h, a = tname[SHORT[g['homeTeamName']]], tname[SHORT[g['awayTeamName']]]
        except KeyError: continue
        mid = mkey.get((date, h, a)); lp = os.path.join(raw, 'games', str(g['gameId']), 'lineup.json')
        if not mid or not os.path.exists(lp): miss += 1; continue
        names = {g['homeTeam']: h, g['awayTeam']: a}
        for q, v in json.load(open(lp, encoding='utf-8'))['rows'].items():
            if v[0] in names and q not in played.get(mid, set()): out[(mid, q)] = dict(match_id=mid, team=names[v[0]], kleague_id=q, name=v[3])
path = os.path.join(D, 'bench.csv'); old = {}
if os.path.exists(path):
    for r in csv.DictReader(open(path, encoding='utf-8')): old[(r['match_id'], r['kleague_id'])] = r
mids = {k[0] for k in out}
old = {k: r for k, r in old.items() if k[0] not in mids}; old.update(out)
with open(path, 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['match_id', 'team', 'kleague_id', 'name']); w.writeheader()
    w.writerows(sorted(old.values(), key=lambda r: (r['match_id'], r['team'], r['kleague_id'])))
print(f'벤치 미출전 {len(old)}행 (이번 {len(out)}행 / 경기 {len(mids)}건), 매칭 실패 {miss}경기')
