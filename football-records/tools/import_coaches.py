#!/usr/bin/env python3
"""kleague_coach.py 가 받은 경기별 감독 → data/match_coaches.csv, data/managers.csv

사용: python3 tools/import_coaches.py RAW_ROOT      (RAW_ROOT/<연도>/coach_<meet>.json)
- match_coaches.csv : match_id, team, coach_id, name  (연맹 경기 페이지 '감독' 행 그대로. 행이 없는 경기는 비워 둠)
- 징계·부재 대행 처리: 같은 구단에서 감독 A 구간 사이에 다른 이름이 3경기 이하로 끼어 있고 앞뒤가 모두 A면,
                      그 경기는 A가 지휘한 것으로 본다(eff_*). 원래 표기는 coach_id/name 에 남기고 data/ref/coach_substitutions.csv 에 목록을 둔다.
- managers.csv      : 구단별 재임 구간(같은 감독이 연속으로 지휘한 경기들). 시작·종료일은 '수집 경기 기준 첫·마지막 경기'이며
                      공식 취임·사임일이 아니다. 중간에 감독 정보가 빈 경기가 있어도 앞뒤가 같은 감독이면 한 구간으로 묶는다.
"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_kleague import SHORT
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n + '.csv'), encoding='utf-8')))
root = sys.argv[1]
tname = {t['team_code']: t['name'] for t in rd('teams')}
matches = rd('matches'); mkey = {(m['date'], m['home_team'], m['away_team']): m for m in matches}
rows, miss = {}, 0
for y in sorted(os.listdir(root)):
    for meet in (1, 2, 3):
        p = os.path.join(root, y, f'coach_{meet}.json')
        if not os.path.exists(p): continue
        for g in json.load(open(p, encoding='utf-8')):
            try: names = {g['home']: tname[SHORT[g['hn']]], g['away']: tname[SHORT[g['an']]]}
            except KeyError: miss += 1; continue
            m = mkey.get((g['date'].replace('/', '-'), names[g['home']], names[g['away']]))
            if not m: miss += 1; continue
            for c in g['coaches'] or []:
                if c['tid'] in names and c['coach_id']:
                    rows[(m['match_id'], names[c['tid']])] = dict(match_id=m['match_id'], team=names[c['tid']], coach_id=c['coach_id'], name=c['name'])
# 재임 구간
byteam = {}
for m in matches:
    for t in (m['home_team'], m['away_team']):
        c = rows.get((m['match_id'], t))
        if c: byteam.setdefault(t, []).append((m['date'], m['match_id'], c))
def runs(L, key):
    out = []
    for item in L:
        if out and out[-1][0] == item[key]: out[-1][1].append(item)
        else: out.append([item[key], [item]])
    return out
subs = []
for t, L in byteam.items():
    L.sort(key=lambda x: (x[0], x[1]))
    items = [dict(date=d, mid=mid, **c) for d, mid, c in L]
    for it in items: it['eff_id'], it['eff_name'] = it['coach_id'], it['name']
    R = runs(items, 'coach_id')
    for i in range(1, len(R) - 1):
        if R[i - 1][0] == R[i + 1][0] and len(R[i][1]) <= 3 and R[i][0] != R[i - 1][0]:
            for it in R[i][1]:
                it['eff_id'], it['eff_name'] = R[i - 1][1][0]['eff_id'], R[i - 1][1][0]['eff_name']
                subs.append(dict(match_id=it['mid'], team=t, date=it['date'], listed=it['name'], counted_as=it['eff_name']))
    for it in items:
        rows[(it['mid'], t)]['eff_id'], rows[(it['mid'], t)]['eff_name'] = it['eff_id'], it['eff_name']
    byteam[t] = [(it['date'], it['mid'], dict(coach_id=it['eff_id'], name=it['eff_name'])) for it in items]
os.makedirs(os.path.join(D, 'ref'), exist_ok=True)
with open(os.path.join(D, 'ref', 'coach_substitutions.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['match_id', 'team', 'date', 'listed', 'counted_as']); w.writeheader(); w.writerows(sorted(subs, key=lambda r: (r['team'], r['date'])))
with open(os.path.join(D, 'match_coaches.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['match_id', 'team', 'coach_id', 'name', 'eff_id', 'eff_name']); w.writeheader()
    w.writerows(sorted(rows.values(), key=lambda r: (r['match_id'], r['team'])))
spans = []
for t, L in byteam.items():
    L.sort(key=lambda x: (x[0], x[1])); cur = None
    for d, mid, c in L:
        if cur and cur['coach_id'] == c['coach_id']: cur['end'] = d; cur['n'] += 1
        else:
            if cur: spans.append(cur)
            cur = dict(team=t, coach_id=c['coach_id'], name=c['name'], start=d, end=d, n=1)
    spans.append(cur)
with open(os.path.join(D, 'managers.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['team', 'coach_id', 'name', 'first_match', 'last_match', 'matches']); w.writeheader()
    for s in sorted(spans, key=lambda s: (s['team'], s['start'])): w.writerow(dict(team=s['team'], coach_id=s['coach_id'], name=s['name'], first_match=s['start'], last_match=s['end'], matches=s['n']))
tot = sum(1 for m in matches if m['league'] in ('K리그1', 'K리그2', '플레이오프'))
print(f'대행 병합 {len(subs)}경기 · match_coaches {len(rows)}행 · 재임 구간 {len(spans)}개 · 매칭 실패 경기 {miss} · K1/K2/PO 경기 {tot}건 중 양팀 감독 확보 {sum(1 for m in matches if m["league"] in ("K리그1","K리그2","플레이오프") and (m["match_id"], m["home_team"]) in rows and (m["match_id"], m["away_team"]) in rows)}')
