"""포털 선수 상세 원본 → data/pre2013_players.csv, data/pre2013_seasons.csv (필드 선수는 2012년까지, 골키퍼는 전 시즌의 시즌·대회별 합계).
사용: python3 tools/import_pre2013.py <portal_players.json> [...]   (같은 선수 ID는 나중 파일이 덮어씀)
경기별 기록이 없는 '시즌 합계 층'입니다. 골키퍼는 포털 표가 출장·실점·클린시트라 따로 담습니다."""
import sys, json, csv, re, collections
LIN = list(csv.DictReader(open('data/team_lineage.csv', encoding='utf-8-sig')))
def code(name, season):
    for r in LIN:
        if r['portal_name'] != name: continue
        if r['season_from'] and season < int(r['season_from']): continue
        if r['season_to'] and season > int(r['season_to']): continue
        return r['team_code']
    return ''
d = {}
for f in sys.argv[1:]:
    for k, v in json.load(open(f, encoding='utf-8')).items():
        if v and 'info' in v: d[k] = v
COMP = ['K리그1', 'K리그2', '플레이오프', '리그컵', '슈퍼컵']
players, rows, unm = [], [], collections.Counter()
for pid in sorted(d):
    v = d[pid]; i = v['info']; gk = i.get('포지션') == 'GK'
    nm = i.get('이름', ''); m = re.match(r'^([가-힣]+)(.*)$', nm)
    name, hanja = (m.group(1), m.group(2)) if m else (nm, '')
    h = len(name) // 2
    if len(name) % 2 == 0 and h >= 2 and name[:h] == name[h:]: name = name[:h]   # 외국인 선수는 포털 이름이 한글 표기가 두 번 붙어 있음(세징야세징야)
    b = i.get('생년월일', '').replace('/', '-')
    seas = [s for s in v['seasons'] if gk or s['season'] <= 2012]   # 골키퍼는 2013년 이후도 포털 값(출장·실점·클린시트)을 그대로 씀
    players.append([pid, name, hanja, i.get('영문명', ''), b, i.get('포지션', ''), i.get('국적', ''), min([s['season'] for s in v['seasons']] or [''])])
    for s in seas:
        for c in COMP:
            a = s[c]
            if all(x is None for x in a): continue
            t = code(s['team'], s['season'])
            if not t: unm[s['team']] += 1
            x = [x if x is not None else '' for x in a]
            rows.append([pid, s['season'], s['team'], t, c, x[0], '' if gk else x[1], '' if gk else x[2], x[1] if gk else '', x[2] if gk else ''])
with open('data/pre2013_players.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\r\n'); w.writerow(['portal_id', 'name', 'hanja', 'english', 'birth_date', 'position', 'nationality', 'first_season']); w.writerows(players)
with open('data/pre2013_seasons.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\r\n'); w.writerow(['portal_id', 'season', 'portal_team', 'team_code', 'competition', 'apps', 'goals', 'assists', 'conceded', 'clean_sheets']); w.writerows(rows)
print('선수', len(players), '행', len(rows), '팀 미연결', dict(unm))
