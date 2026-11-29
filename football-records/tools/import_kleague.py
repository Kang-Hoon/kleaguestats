#!/usr/bin/env python3
"""K리그 공식 사이트 raw(JSON+HTML) → data/*.csv 반영.

사용:  python3 tools/import_kleague.py RAW_DIR --year 2025 --team all [--dry-run]
- RAW_DIR: games_index.json, games/<gameId>/{matchInfo.json, allDetail.json, match.html}
  (GitHub Actions 'kleague-probe'가 kleague-raw 브랜치에 만듦)
- --team: 팀 약칭(대전 등). 그 팀 경기만 반영 (상대 팀 선수도 출전 기록이 있으면 명단에 추가)
- 경기 시간: 전반 timeMin 그대로(45 초과는 추가시간), 후반은 45+timeMin(90 초과는 추가시간) = 사이트 득점자 표기와 같은 방식
- 선수 고유번호(playerId)는 roster.csv 의 kleague_id 열에 저장 (팀을 옮겨도 같은 사람이면 같은 번호)
"""
import argparse, csv, json, os, re, sys
from collections import Counter, defaultdict
from bs4 import BeautifulSoup

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
SHORT = {'강원': 'GAN', '광주': 'GWA', '김천': 'GIM', '대전': 'DAE', '부천': 'BUC', '서울': 'SEO',
         '안양': 'ANY', '대구': 'DAG', '수원FC': 'SFC', '수원': 'SSB', '성남': 'SNG', '부산': 'BUS', '상주': 'SJS',
         '서울E': 'SEL', '충남아산': 'ASA', '안산': 'ANS', '경남': 'GYE', '전남': 'JNM', '김포': 'GMP', '천안': 'CHE', '충북청주': 'CBC', '화성': 'HWA',
         '고양': 'GOY', '충주': 'CJU', '김해': 'GIH', '용인': 'YON', '파주': 'PAJ', '안산무': 'ANM', '아산': 'ASM',
         '울산': 'ULS', '인천': 'INC', '전북': 'JEO', '제주': 'JEJ', '포항': 'POH'}
POS = {'GK': 'GK', 'LB': 'DF', 'RB': 'DF', 'CB': 'DF', 'LWB': 'DF', 'RWB': 'DF', 'SW': 'DF', 'DF': 'DF',
       'DM': 'MF', 'CM': 'MF', 'CAM': 'MF', 'AM': 'MF', 'LM': 'MF', 'RM': 'MF', 'MF': 'MF',
       'CF': 'FW', 'ST': 'FW', 'SS': 'FW', 'LW': 'FW', 'RW': 'FW', 'FW': 'FW'}
URL = 'https://www.kleague.com/match.do?year=%s&meetSeq=%s&gameId=%s&leagueId=%s&startTabNum=1'
# 연맹이 경기 후 결과를 정정한 경기 {match_id: (공식 홈, 공식 원정, 실제 홈, 실제 원정, 설명)}: 공식 점수와 실제 득점 이벤트가 다름 (이벤트는 실제 경기대로 둠)
CORRECTED = {'K1-2021-0918-GWA-JEJ': (0, 3, 1, 1, '실제 경기 결과는 1-1이었으나 연맹이 광주의 교체 횟수 초과를 이유로 광주 0-3 패로 정정(2021-09-24). 득점 이벤트는 실제 경기 기준')}
ORD = {'START': 0, 'SUB_OUT': 1, 'SUB_IN': 2}


def rd(n):
    with open(os.path.join(D, n + '.csv'), encoding='utf-8', newline='') as f:
        r = csv.DictReader(f); return r.fieldnames, list(r)


def minute(half, t):
    m = {1: t, 2: 45 + t, 3: 90 + t, 4: 105 + t}[half]
    cap = {1: 45, 2: 90, 3: 105, 4: 120}[half]
    return (cap, m - cap) if m > cap else (m, 0)


def parse_html(h):
    rows = {}   # playerId -> (teamId, backNo, pos, name)
    for tid, pid, no, pos, name in re.findall(r"playerDetailPop\('(K\d+)', '(\d+)'\)\"[^>]*>\s*<td>(\d+)</td>\s*<td>(\w+)</td>\s*<td>\s*([^<]+?)</td>", h):
        rows[pid] = (tid, int(no), pos, re.sub(r'\s*\([^)]*\)\s*$', '', name.strip()))
    s = BeautifulSoup(h, 'html.parser')
    starters = []   # [(backNo, name)] 표별
    for p in s.find_all('p'):
        if p.get_text(strip=True) == '선발 명단':
            tb = p.find_next('table'); cur = []
            for tr in tb.find('tbody').find_all('tr'):
                td = [x.get_text(' ', strip=True) for x in tr.find_all('td')]
                cur.append((int(td[0]), re.match(r'^(.+?)\(\d{2}\)', td[2]).group(1).strip(), re.search(r'\((\d{2})\)', td[2]).group(1)))
            starters.append(cur)
    return rows, starters


def load_lineup(d):
    """lineup.json(축소 raw) 또는 match.html(전체 raw) → parse_html 과 같은 형태"""
    lp = os.path.join(d, 'lineup.json')
    if not os.path.exists(lp): return (*parse_html(open(f'{d}/match.html', encoding='utf-8').read()), [])
    j = json.load(open(lp, encoding='utf-8'))
    rows = {pid: (t, n, p, re.sub(r'\s*\([^)]*\)\s*$', '', nm.strip())) for pid, (t, n, p, nm) in j['rows'].items()}
    starters = [[(no, re.match(r'^(.+?)\(\d{2}\)', nm).group(1).strip(), re.search(r'\((\d{2})\)', nm).group(1)) for no, nm in tbl] for tbl in j['starters']]
    pitch = j.get('pitch') or []
    for t, q, n, nm in pitch:   # 선수 목록 표에 빠진 선발 선수 보충 (포지션은 사이트 통계에서)
        rows.setdefault(q, (t, n, '', re.sub(r'\s*\([^)]*\)\s*$', '', nm.strip())))
    return rows, starters, [q for t, q, n, nm in pitch]


def fix_ids(info, det, rows, mid, log):
    """같은 사람인데 경기 페이지의 선수 번호(playerId)와 이벤트·통계의 번호가 다른 경우를 같은 팀·배번(또는 이름)으로 이어 붙임.
    경기 페이지 쪽 번호를 기준으로 삼고, 페이지에 이름이 비어 있으면 이벤트·통계의 이름을 채움."""
    evs = [e for k in ('firstHalf', 'secondHalf', 'EfirstHalf', 'EsecondHalf') for e in info.get(k) or []]
    alias, names = {}, {}
    for e in evs:
        q = e.get('playerId')
        if q and q not in rows and q not in alias:
            # 사이트 이벤트·표의 배번은 경기 당시 번호가 아니라 최근 등록 번호라 배번만으로 사람을 잇지 않는다: 같은 팀·같은 이름으로만 잇고,
            # 목록에 이름이 비어 있는 같은 팀·같은 배번 선수가 하나뿐이면 그 선수로(이름 빈 칸 보충), 아니면 이벤트의 정보로 새 선수 항목을 만든다.
            en = (e.get('playerName') or '').strip()
            c = [p for p, (t, n, ps, nm) in rows.items() if t == e.get('teamId') and nm == en and en]
            if len(c) != 1 and not c:
                c = [p for p, (t, n, ps, nm) in rows.items() if t == e.get('teamId') and n == e.get('backNo') and not nm]
            if len(c) == 1: alias[q] = c[0]; names[c[0]] = e.get('playerName')
            elif not c and en and e.get('teamId'):
                rows[q] = (e['teamId'], e.get('backNo') or 0, '', en); log.append(f"{mid}: 선수 목록에 없던 {en}({q})를 이벤트 정보로 추가 (배번 {e.get('backNo')})")
    for e in evs:
        q = e.get('playerId2')
        if q and q not in rows and q not in alias:
            n2 = (e.get('playerName2') or '').strip()
            c = [p for p, (t, n, ps, nm) in rows.items() if t == e.get('teamId') and nm == n2]
            if len(c) == 1: alias[q] = c[0]; names[c[0]] = n2
    stats = det['listH'] + det['listA']
    for st in stats:
        q = st['playerId']
        if q not in rows and q not in alias:
            c = [p for p, (t, n, ps, nm) in rows.items() if nm == st.get('playerName') and p not in {x['playerId'] for x in stats}]
            if len(c) == 1: alias[q] = c[0]
    if not alias: return
    for e in evs:
        for k in ('playerId', 'playerId2'):
            if e.get(k) in alias: e[k] = alias[e[k]]
    for st in stats:
        if st['playerId'] in alias: st['playerId'] = alias[st['playerId']]
    for p, nm in names.items():
        if nm and not rows[p][3]: rows[p] = (rows[p][0], rows[p][1], rows[p][2], nm)
    log.append(f"{mid}: 경기 페이지와 이벤트·통계의 선수 번호가 다른 선수 {len(alias)}명을 같은 팀·배번으로 연결 ({', '.join(f'{k}→{v}' for k, v in alias.items())})")


def main():
    global D
    ap = argparse.ArgumentParser(); ap.add_argument('raw'); ap.add_argument('--team', default='all'); ap.add_argument('--year', default='2026'); ap.add_argument('--meet', default='1', help='1=K리그1, 2=K리그2, 3=승강 플레이오프'); ap.add_argument('--exclude', default='', help='반영하지 않을 match_id (쉼표 구분). 원본에서 선수를 확정할 수 없는 경기')
    ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--data', default=D); a = ap.parse_args()
    D = a.data
    th, trows = rd('teams'); tname = {t['team_code']: t['name'] for t in trows}
    mh, mrows = rd('matches'); rh, rrows = rd('roster'); eh, erows = rd('events')
    if 'kleague_id' not in rh: rh = rh + ['kleague_id']
    if 'note' not in mh: mh = mh + ['note']
    for r in rrows: r.setdefault('kleague_id', '')
    games = json.load(open(os.path.join(a.raw, 'games_index.json'), encoding='utf-8'))
    mine = games if a.team == 'all' else [g for g in games if a.team in (g['homeTeamName'], g['awayTeamName'])]
    YR = a.year; YY = YR[2:]; TIER = 'PO' if a.meet == '3' else 'K' + a.meet; LEAGUE = '승강 플레이오프' if a.meet == '3' else 'K리그' + a.meet
    # K리그2: 정규 라운드(경기 3개 이상) 뒤에 붙는 1~2경기짜리 라운드는 승격 플레이오프(준PO/PO) → 별도 리그로 분리
    po_rounds = set()
    if a.meet == '2':
        cnt = Counter(g['_round'] for g in games); last_full = max((r for r, c in cnt.items() if c >= 3), default=None)
        po_rounds = {r for r in cnt if last_full is not None and r > last_full}
    allrows_all = {}   # (선수번호, 팀) 별 목록: 시즌 중 이적한 선수 대응
    allrows = {}   # 같은 시즌 다른 경기 선수 목록 (그 경기 목록에 빠진 선수의 팀·배번 보충용)
    for gg in games:
        lp = os.path.join(a.raw, 'games', str(gg['gameId']), 'lineup.json')
        if os.path.exists(lp):
            for q, v in json.load(open(lp, encoding='utf-8'))['rows'].items(): allrows[q] = allrows_all[(q, v[0])] = (v[0], v[1], v[2], re.sub(r'\s*\([^)]*\)\s*$', '', v[3].strip()))
    pcount = defaultdict(Counter)   # (선수번호, 팀) -> 경기장 그림 배번 (선발로 나온 경기 기준)
    for gg in games:
        lp = os.path.join(a.raw, 'games', str(gg['gameId']), 'lineup.json')
        if os.path.exists(lp):
            for t, q, n, nm in json.load(open(lp, encoding='utf-8')).get('pitch') or []: pcount[(q, t)][int(n)] += 1
    pshirt = {k: c.most_common(1)[0][0] for k, c in pcount.items()}
    ebn = {}   # (선수번호, 팀) -> 시즌 중 이벤트에 적힌 배번 (경기 당시 번호가 아닐 수 있어 pitch 배번이 없을 때만 씀)
    for gg in games:
        ip = os.path.join(a.raw, 'games', str(gg['gameId']), 'matchInfo.json')
        if os.path.exists(ip):
            for k3 in ('firstHalf', 'secondHalf', 'EfirstHalf', 'EsecondHalf'):
                for e3 in (json.load(open(ip, encoding='utf-8'))['data'].get(k3) or []):
                    if e3.get('playerId') and e3.get('backNo') and e3.get('teamId'): ebn.setdefault((e3['playerId'], e3['teamId']), e3['backNo'])
    have = {m['match_id'] for m in mrows}; n0 = max(int(re.sub(r'\D', '', e['event_id']) or 0) for e in erows)
    byk = {(r['kleague_id'], r['team'], re.search(r'-(\d{2})-', r['player_id']).group(1), int(r['shirt_no'])): r for r in rrows if r['kleague_id']}
    used = {r['player_id'] for r in rrows}
    by3 = defaultdict(list)   # (선수번호, 팀, 시즌) -> 기존 행들: 배번이 달라도 같은 시즌·팀의 같은 사람이면 그 행을 씀
    for r_ in rrows:
        if r_['kleague_id']: by3[(r_['kleague_id'], r_['team'], re.search(r'-(\d{2})-', r_['player_id']).group(1))].append(r_)
    posvote = defaultdict(Counter); log = []; errs = []; newm = []; newe = []; mindiff = []; skipped = []
    for g in sorted(mine, key=lambda x: (x['gameDate'], x['gameId'])):
        gid = str(g['gameId']); d = os.path.join(a.raw, 'games', gid)
        info = json.load(open(f'{d}/matchInfo.json', encoding='utf-8'))['data']
        if a.meet == '3':   # 승강 플레이오프 응답은 모든 이벤트가 두 번씩 들어 있음 (같은 시각·같은 선수·같은 종류) → 중복 제거
            for k_ in ('firstHalf', 'secondHalf', 'EfirstHalf', 'EsecondHalf'):
                seen_, out_ = set(), []
                for e_ in info.get(k_) or []:
                    kk = (e_.get('timeMin'), e_.get('timeSec'), e_.get('eventName'), e_.get('teamName'), e_.get('playerId'), e_.get('playerId2'))
                    if kk not in seen_: seen_.add(kk); out_.append(e_)
                info[k_] = out_
        if info.get('gameStatus') != 'FE': skipped.append(f"{g['gameDate']} {g['homeTeamName']}-{g['awayTeamName']} (경기 전/미종료)"); continue
        det = json.load(open(f'{d}/allDetail.json', encoding='utf-8'))['data']
        if a.meet == '3':
            for k_ in ('listH', 'listA'):
                seen_, out_ = set(), []
                for p_ in det.get(k_) or []:
                    if p_.get('playerId') not in seen_: seen_.add(p_.get('playerId')); out_.append(p_)
                det[k_] = out_
        rows, starters, pitch = load_lineup(d)
        hc, ac = SHORT[g['homeTeamName']], SHORT[g['awayTeamName']]
        hid, aid = g['homeTeam'], g['awayTeam']; tid2code = {hid: hc, aid: ac}; tid2name = {hid: tname[hc], aid: tname[ac]}
        is_po = g['_round'] in po_rounds; TIER = 'PO' if (a.meet == '3' or is_po) else 'K' + a.meet; LEAGUE = '승강 플레이오프' if a.meet == '3' else ('승격 플레이오프' if is_po else 'K리그' + a.meet)
        mid = f"{TIER}-{YR}-{g['gameDate'][5:7]}{g['gameDate'][8:10]}-{hc}-{ac}"
        if mid in have: skipped.append(mid + ' (이미 있음)'); continue
        if mid in a.exclude.split(','): skipped.append(mid + ' (원본에서 출전 선수를 확정할 수 없어 제외)'); continue
        fix_ids(info, det, rows, mid, log)
        # 선수 목록이 부족한 경기(예: 개막전은 목록이 비어 있음): 이벤트에 나오는 선수 중 목록에 없는 선수를 같은 시즌 다른 경기의 팀·배번으로 보충
        for e in [e for k in ('firstHalf', 'secondHalf', 'EfirstHalf', 'EsecondHalf') for e in info.get(k) or []]:
            for k2 in ('playerId', 'playerId2'):
                q = e.get(k2)
                tt2 = [t for t in (hid, aid) if (q, t) in allrows_all]
                if q and q not in rows and len(tt2) == 1:
                    rows[q] = allrows_all[(q, tt2[0])]; log.append(f'{mid}: 선수 목록에 없던 {rows[q][3]}({q})를 같은 시즌 다른 경기의 팀·배번({rows[q][1]}번)으로 보충')
                elif q and q not in rows and e.get('teamId') in (hid, aid) and ((e.get('playerName2') if k2 == 'playerId2' else e.get('playerName')) or '').strip():
                    nm0 = ((e.get('playerName2') if k2 == 'playerId2' else e.get('playerName')) or '').strip(); t0 = e['teamId']
                    n0 = pshirt.get((q, t0)) or ebn.get((q, t0)) or 0
                    rows[q] = (t0, n0, '', nm0)
                    log.append(f"{mid}: 선수 목록에 없던 {nm0}({q})를 이벤트 정보로 추가 (배번 {n0 if n0 else '모름→0'})")
        # 출전 선수 = 선발 명단 + 교체 투입 (사이트 상세 통계가 비어 있는 경기도 있어 이 방식이 기본, 통계가 있으면 대조)
        start = set()
        for tbl in starters:
            tteams = Counter(rows[c[0]][0] for c in ([pid for pid, (t, n, p, nm) in rows.items() if t in (hid, aid) and n == no and nm == name] for no, name, yy in tbl) if len(c) == 1)
            tt = tteams.most_common(1)[0][0] if tteams else None
            for no, name, yy in tbl:
                c = [pid for pid, (t, n, p, nm) in rows.items() if t in (hid, aid) and n == no and nm == name]
                if len(c) != 1 and tt:   # 이름 표기가 다르면(예: 표에는 별칭) 같은 팀·같은 배번의 선수로 매칭
                    c2 = [pid for pid, (t, n, p, nm) in rows.items() if t == tt and n == no]
                    if len(c2) == 1:
                        log.append(f'{mid}: 선발표 {no}.{name} = 선수 목록 {rows[c2[0]][3]} (같은 팀·배번, 이름 표기 다름 → 선수 목록의 이름 사용)'); c = c2
                if len(c) != 1: errs.append(f'{mid}: 선발 {no}.{name} 선수 매칭 {len(c)}건'); continue
                start.add(c[0])
        name2id = {(t, nm): pid for pid, (t, n, p, nm) in rows.items()}
        subin = set()
        dstat = {p['playerId']: p for p in det['listH'] + det['listA'] if p.get('minutePlay')}
        for half, k in ((1, 'firstHalf'), (2, 'secondHalf'), (3, 'EfirstHalf'), (4, 'EsecondHalf')):
            for e in info.get(k) or []:
                if e['eventName'] == '교체':
                    pin = (e.get('playerId2') if e.get('playerId2') in rows else name2id.get((e['teamId'], e['playerName2'].strip())))
                    if not pin: errs.append(f"{mid}: 교체 IN {e['playerName2']} 못 찾음")
                    else: subin.add(pin)
        if not starters and len(pitch) == 22:   # 오래된 경기: 선발 명단 표 대신 경기장 그림의 선발 11명씩 사용
            start = set(pitch); log.append(f'{mid}: 선발 명단 표가 없어 경기장 그림의 선발 22명 사용')
        elif not starters:   # 오래된 경기는 선발 명단 표가 없음 → 출전 기록(출전 분>0) 중 교체 투입이 아닌 선수를 선발로 봄
            if not dstat: errs.append(f'{mid}: 선발 명단도 출전 통계도 없어 선발을 알 수 없음'); continue
            for q in [q for q in dstat if q not in rows]:
                if q in allrows and allrows[q][0] in (hid, aid) and dstat[q].get('playerName') in (None, allrows[q][3]):
                    rows[q] = allrows[q]; log.append(f'{mid}: 선수 목록에 없던 {allrows[q][3]}({q})를 같은 시즌 다른 경기의 팀·배번({allrows[q][1]}번)으로 보충')
            bad = [q for q in dstat if q not in rows]
            if bad: errs.append(f'{mid}: 출전 통계 선수 {bad} 가 선수 목록에 없음'); continue
            start = set(dstat) - subin; log.append(f'{mid}: 선발 명단 표가 없어 출전 통계에서 선발을 판단')
        det_by = {p['playerId']: p for p in det['listH'] + det['listA']}
        if det_by and not any(p.get('minutePlay') for p in det_by.values()): det_by = {}   # 통계가 0으로만 채워진 경기
        applist = {pid: det_by.get(pid, {'playerName': rows[pid][3], 'playerPos': rows[pid][2], 'minutePlay': None}) for pid in start | subin}
        if det_by and set(det_by) != set(applist):
            log.append(f"{mid}: 출전 선수가 사이트 통계와 다름 (통계에만 {sorted(set(det_by)-set(applist))}, 명단에만 {sorted(set(applist)-set(det_by))})")
        if not det_by: log.append(f"{mid}: 사이트 선수 통계가 비어 있어 출전시간 대조는 생략")
        # 배번: 선발로 나온 적 있으면 경기장 그림(경기 당시 번호), 아니면 표·이벤트의 번호(최근 등록 번호일 수 있음)
        info_p = {pid: (rows[pid][0], pshirt.get((pid, rows[pid][0]), rows[pid][1]), rows[pid][2], rows[pid][3]) for pid in applist}
        for t in (hid, aid):
            if len([p for p in start if rows[p][0] == t]) != 11: errs.append(f'{mid}: {tid2name[t]} 선발 {len([p for p in start if rows[p][0]==t])}명')
        sides = defaultdict(list)
        for pid, (t, n, p, nm) in info_p.items(): sides[t].append(pid)
        for t in (hid, aid):
            if len([p for p in start if rows[p][0] == t]) != 11: errs.append(f'{mid}: {tid2name[t]} 선발 {len([p for p in start if rows[p][0]==t])}명')
        # 선수 → player_id
        pidmap = {}
        for pid, (t, n, p, nm) in info_p.items():
            key = (pid, tid2name[t], YY, n); r = byk.get(key)
            if not r and len(by3.get((pid, tid2name[t], YY), [])) == 1: r = by3[(pid, tid2name[t], YY)][0]; byk[key] = r
            if not r:
                code = tid2code[t]; base = f'{code}-{YY}-{n:02d}'; i = base; suf = iter('bcdefghij')
                while i in used: i = base + next(suf)
                used.add(i)
                r = dict(player_id=i, name=nm, birth_date='', position='', team=tid2name[t], shirt_no=str(n),
                         source='https://www.kleague.com/match.do', kleague_id=pid)
                rrows.append(r); byk[key] = r; log.append(f'새 선수 {r["team"]} {n}번 {nm} ({pid})')
            pidmap[pid] = r['player_id']; posvote[r['player_id']][POS.get(applist[pid]['playerPos'], applist[pid]['playerPos'])] += 1
        ev = []
        def add(m, typ, pid, rel=None, team=None, half=1, note=''):
            for q in (pid, rel):
                if q and q not in pidmap:
                    errs.append(f"{mid}: 이벤트 선수 {q} ({rows.get(q)}) 가 출전 명단에 없음 (선발 {len(start)}, 교체투입 {len(subin)})"); return
            ev.append(dict(_h=half, minute=m[0], extra_minute=m[1] or '', type=typ, player_id=pidmap[pid], team=team or tid2name[rows[pid][0]],
                           related_player_id=pidmap[rel] if rel else '', note=note))
        for pid in applist:
            if pid in start: add((0, 0), 'START', pid)
        tl = []
        for half, k in ((1, 'firstHalf'), (2, 'secondHalf'), (3, 'EfirstHalf'), (4, 'EsecondHalf')):
            for e in info.get(k) or []:
                if e['eventName'] in ('득점', '도움', '자책골', '경고', '퇴장', '교체', '경고누적'): tl.append((half, e))
        used_assist = set()
        for half, e in tl:
            m = minute(half, e['timeMin'])
            if e['eventName'] == '경고누적':   # 같은 경기 두 번째 경고로 인한 퇴장: 앞서 '경고'가 있을 때만 퇴장으로 봄 (없으면 사이트가 끼워 넣은 잡음)
                t_ = lambda x_: (x_[0], x_[1]['timeMin'], x_[1]['timeSec'])
                if e['playerId'] in pidmap and any(x[1]['playerId'] == e['playerId'] and x[1]['eventName'] == '경고' and t_(x) < t_((half, e)) for x in tl):
                    if not any(y['type'] == 'RED' and y['player_id'] == pidmap[e['playerId']] for y in ev): add(m, 'RED', e['playerId'], half=half, note='경고 누적 퇴장')
                continue
            if e['eventName'] in ('경고', '퇴장') and e['playerId'] not in pidmap:
                log.append(f"{mid}: 출전하지 않은 벤치 선수 {e['eventName']} {e['timeMin']}분 {e['playerName']}({e['backNo']}) — 출전 기록이 없어 반영 안 함"); continue
            if e['eventName'] in ('경고', '퇴장'):
                add(m, 'YELLOW' if e['eventName'] == '경고' else 'RED', e['playerId'], half=half)
            elif e['eventName'] == '교체':
                pin = (e.get('playerId2') if e.get('playerId2') in rows else name2id.get((e['teamId'], e['playerName2'].strip())))
                if not pin: errs.append(f"{mid}: 교체 IN {e['playerName2']} 못 찾음"); continue
                add(m, 'SUB_OUT', e['playerId'], pin, half=half); add(m, 'SUB_IN', pin, e['playerId'], half=half)
            elif e['eventName'] == '득점':
                cand = [x for x in tl if x[1]['eventName'] == '도움' and x[0] == half and x[1]['timeMin'] == e['timeMin'] and x[1]['teamId'] == e['teamId'] and id(x[1]) not in used_assist]
                rel = None
                if cand: used_assist.add(id(cand[0][1])); rel = cand[0][1]['playerId']
                add(m, 'GOAL', e['playerId'], rel, half=half)
            elif e['eventName'] == '자책골':
                other = aid if rows[e['playerId']][0] == hid else hid
                add(m, 'OWN_GOAL', e['playerId'], team=tid2name[other], half=half)
        if len(used_assist) != sum(1 for h_, e in tl if e['eventName'] == '도움'): errs.append(f'{mid}: 짝 없는 도움')
        ev.sort(key=lambda x: (x['minute'], x['extra_minute'] or 0, ORD.get(x['type'], 3)))
        cor = CORRECTED.get(mid)
        for t, sc in ((hid, info['homeGoal']), (aid, info['awayGoal'])):
            if cor: sc = cor[2] if t == hid else cor[3]   # 실제 경기 기준 득점과 대조
            n = sum(1 for x in ev if x['team'] == tid2name[t] and x['type'] in ('GOAL', 'OWN_GOAL'))
            if n != sc: errs.append(f'{mid}: {tid2name[t]} 득점 이벤트 {n} ≠ 점수 {sc}')
        fh = max((e['timeMin'] for e in info.get('firstHalf') or [] if e['eventName'] == '전반종료'), default=None)
        sh = max((e['timeMin'] for e in info.get('secondHalf') or [] if e['eventName'] in ('경기종료', '후반종료')), default=None)
        has_et = bool(info.get('EfirstHalf') or info.get('EsecondHalf'))
        # 출전시간 대조 (이벤트로 계산 vs 사이트 minutePlay)
        fhl, total = fh or 45, (fh or 45) + (sh or 45) + (30 if has_et else 0)
        shx_ = (sh or 45) - 45
        el = lambda x: (x['minute'] + (x['extra_minute'] or 0)) if x['_h'] == 1 else (fhl + x['minute'] + (x['extra_minute'] or 0) - 45 if x['_h'] == 2 else x['minute'] + (x['extra_minute'] or 0) + (fhl - 45) + shx_)
        for pid, p in applist.items():
            me = [x for x in ev if x['player_id'] == pidmap[pid]]
            t_in = 0 if pid in start else next((el(x) for x in me if x['type'] == 'SUB_IN'), None)
            t_out = next((el(x) for x in me if x['type'] in ('SUB_OUT', 'RED')), total)
            if t_in is None: errs.append(f"{mid}: {p['playerName']} 선발도 교체투입도 아닌데 출전 기록 있음"); continue
            mp = p.get('minutePlay')
            if mp is not None and abs((t_out - t_in) - mp) > 1: mindiff.append(f"{mid} {p['playerName']}: 계산 {t_out - t_in} / 사이트 {mp}")
        newm.append(dict(match_id=mid, season=YR, league=LEAGUE, round=str(g['_round']), date=g['gameDate'].replace('/', '-'),
                         venue=g.get('fieldNameFull', ''), home_team=tid2name[hid], away_team=tid2name[aid],
                         home_score=str(cor[0] if cor else info['homeGoal']), away_score=str(cor[1] if cor else info['awayGoal']), note=cor[4] if cor else ('연장전 포함' if has_et else ''), attendance='', source=URL % (YR, a.meet, gid, a.meet),
                         first_half_extra=str(fh - 45) if fh and fh > 45 else '', second_half_extra=str(sh - 45) if sh and sh > 45 else ''))
        for x in ev:
            n0 += 1; x.update(event_id=f'E{n0:05d}', match_id=mid, source=URL % (YR, a.meet, gid, a.meet)); newe.append(x)
    for r in rrows:
        v = posvote.get(r['player_id'])
        if v and not r['position']: r['position'] = v.most_common(1)[0][0]
    print(f'신규 경기 {len(newm)} · 이벤트 {len(newe)} · 새 선수 {sum(1 for l in log if l.startswith("새 선수"))}')
    for s_ in skipped: print('  건너뜀:', s_)
    for l_ in log:
        if not l_.startswith('새 선수'): print('  참고:', l_)
    bym = Counter(x.split(' ')[0] for x in mindiff)
    print(f'출전시간 대조: 사이트 통계와 어긋난 선수 {len(mindiff)}명 / 경기 {len(bym)}건 (경기 전체가 같은 값만큼 어긋남)')
    for k_, n_ in sorted(bym.items()):
        diffs = Counter(int(m.group(2)) - int(m.group(1)) for m in (re.search(r'계산 (-?\d+) / 사이트 (-?\d+)', x) for x in mindiff if x.startswith(k_)) if m)
        print('   ', k_, '사이트-계산 차이(분):', dict(diffs))
    if errs: sys.exit('✗ 문제:\n  - ' + '\n  - '.join(errs[:40]))
    if a.dry_run: print('(dry-run)'); return
    mrows += newm; erows += newe
    for name, h, rows_ in (('matches', mh, mrows), ('roster', rh, rrows), ('events', eh, erows)):
        with open(os.path.join(D, name + '.csv'), 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=h, extrasaction='ignore'); w.writeheader(); w.writerows(rows_)
    print('✓ 저장')

if __name__ == '__main__':
    main()
