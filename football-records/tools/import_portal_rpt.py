#!/usr/bin/env python3
"""K리그 데이터포털 기록부(result0051RptData.do) → data/*.csv (2012년 이전 경기).

사용: python3 tools/import_portal_rpt.py RAW.json [RAW2.json ...] [--dry-run]
- RAW: collector 브랜치 'kleague-portal-rpt-fetch' 가 만든 {"matches": [...]} (암호화본을 푼 것)
- 연맹 이용 안내(포털 하단)상 사전 허가 없이 저장·배포할 수 없는 자료이므로, 이 도구로 만든 데이터는 허가 전까지 공개 저장소에 올리지 않는다.
- 옛 구단 이름은 data/team_lineage.csv 로 현재 구단과 연결하고, 당시 이름은 경기 note 에 남긴다.
- 선수는 포털 선수 상세(data/pre2013_players.csv, pre2013_seasons.csv)와 (이름·팀·시즌)으로 대조해 kleague_id 를 붙인다.
"""
import csv, json, os, re, sys
from collections import Counter, defaultdict

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
SRC = 'K리그 데이터포털 기록부 (공식기록 > 경기일정 및 결과 > 해당 연도 경기)'   # 기록부는 POST 로만 열려 주소 링크가 안 되므로 글로 적는다
ALIAS = {'성남일화': '성남', '천안일화': '천안', '광주 FC': '광주', '광주상무': '광주상무'}
POS = {'GK': 'GK', 'DF': 'DF', 'MF': 'MF', 'FW': 'FW'}
REG_ROUNDS = {1998: 18, 1999: 27, 2000: 27, 2004: 26, 2005: 26, 2006: 26, 2007: 26, 2008: 26, 2009: 30, 2010: 30, 2011: 30}   # 2012는 스플릿 44라운드 모두 정규리그
ORD = {'START': 0, 'SUB_OUT': 1, 'SUB_IN': 2}


def rd(n):
    with open(os.path.join(D, n + '.csv'), encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f); return r.fieldnames, list(r)


def nl(n):
    with open(os.path.join(D, n + '.csv'), 'rb') as f: return '\r\n' if b'\r\n' in f.read(4000) else '\n'


def wr(n, h, rows, newline):
    with open(os.path.join(D, n + '.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=h, extrasaction='ignore', lineterminator=newline); w.writeheader(); w.writerows(rows)


def tmin(half, t):
    """half 1 전반 2 후반 3 연장전반 4 연장후반, t 분 → (minute, extra)"""
    m = {1: t, 2: 45 + t, 3: 90 + t, 4: 105 + t}[half]; cap = {1: 45, 2: 90, 3: 105, 4: 120}[half]
    return (cap, m - cap) if m > cap else (m, 0)


def halfcode(s):
    return {'전반': 1, '후반': 2, '연장전반': 3, '연장후반': 4}[s]


def tok(s):
    """교체 칸 '전반14/후반29(9)' → [(half, minute, 교체상대 배번 또는 None)]"""
    out = []
    for p in s.split('/'):
        m = re.match(r'^(시작|전반|후반|연장전반|연장후반)(\d+|H)?(?:\((\d+)\))?$', p.strip())
        if not m: raise ValueError('교체 표기 해석 불가: ' + s)
        h, t, o = m.groups()
        if h == '시작': out.append((1, 0, int(o) if o else None))
        elif t == 'H': out.append((1, 45, int(o) if o else None))   # 하프타임 교체: 전반 45분 끝으로 기록
        else: out.append((halfcode(h), int(t), int(o) if o else None))
    return out


def main():
    dry = '--dry-run' in sys.argv; files = [x for x in sys.argv[1:] if not x.startswith('--')]
    M = []
    for f in files: M += json.load(open(f, encoding='utf-8'))['matches']
    mh, mrows = rd('matches'); rh, rrows = rd('roster'); eh, erows = rd('events'); th, trows = rd('teams')
    nm_m, nm_r, nm_e = nl('matches'), nl('roster'), nl('events')
    code2name = {t['team_code']: t['name'] for t in trows}; name2code = {t['name']: t['team_code'] for t in trows}
    lin = list(csv.DictReader(open(os.path.join(D, 'team_lineage.csv'), encoding='utf-8-sig')))
    # 상주는 2013~2020 데이터가 별도 팀(상주 상무)으로 들어 있어 그 팀을 그대로 씀 (김천 상무와의 병합은 따로 결정)
    def team_of(pname, season):
        pname = ALIAS.get(pname, pname)
        if pname == '상주': return 'SJS'
        for r in lin:
            if r['portal_name'] == pname and not (r['season_from'] and season < int(r['season_from'])) and not (r['season_to'] and season > int(r['season_to'])): return r['team_code']
        return None
    pp = {r['portal_id']: r for r in csv.DictReader(open(os.path.join(D, 'pre2013_players.csv'), encoding='utf-8-sig'))}
    cand = defaultdict(set)   # (team_code, season, name) -> portal ids
    for r in csv.DictReader(open(os.path.join(D, 'pre2013_seasons.csv'), encoding='utf-8-sig')):
        if r['team_code']: cand[(r['team_code'], int(r['season']), pp[r['portal_id']]['name'])].add(r['portal_id'])
        if r['team_code'] == 'GIM' and int(r['season']) <= 2012: cand[('SJS', int(r['season']), pp[r['portal_id']]['name'])].add(r['portal_id'])   # 2011~2012 상주 상무
    have = {m['match_id'] for m in mrows}; used = {r['player_id'] for r in rrows}
    byk = {}   # (kleague_id 또는 이름, team, yy, shirt) -> 행
    for r in rrows:
        yy = re.search(r'-(\d{2})(?:-|$)', r['player_id']); yy = yy.group(1) if yy else ''
        byk[(r['kleague_id'] or r['name'], r['team'], yy, r['shirt_no'])] = r
    n0 = max(int(e['event_id'][1:]) for e in erows)
    log, errs, newm, newe, newr = [], [], [], [], []
    posvote = defaultdict(Counter); unpaired = set(); nolist = []
    for m in sorted(M, key=lambda x: (x['data']['matchInfo']['Game_Date'], x['gameId'])):
        d = m['data']; mi = d['matchInfo']; yr = int(m['year']); yy = f'{yr % 100:02d}'
        hi, ai = d['homeInfo'], d['awayInfo']
        nolineup = len([r for r in d['playerList'] if r.get('H_Player_Name')]) < 11
        hc, ac = team_of(hi['Team_Name'], yr), team_of(ai['Team_Name'], yr)
        if not hc or not ac or hc not in code2name or ac not in code2name: errs.append(f"{m['label']}: 팀 연결 실패 {hi['Team_Name']}/{ai['Team_Name']}"); continue
        hn, an = code2name[hc], code2name[ac]
        mn = m['meetName']
        mn = m['meetName']
        champ = '챔피언' in mn                       # 1984~1996 챔피언 결정전 = 플레이오프
        cup = m['meetSeq'] != '1' and not champ        # 포털은 각 해의 첫 대회(meetSeq 1)가 정규리그, 나머지는 리그컵류
        po = champ or ((not cup) and int(m['roundId']) > REG_ROUNDS.get(yr, 999))   # 정규리그 라운드 수를 넘는 경기 = 플레이오프
        tier, league = ('LC', '리그컵') if cup else (('PO', '플레이오프') if po else ('K1', 'K리그1'))
        date = mi['Game_Date'].replace('/', '-')
        mid = f"{tier}-{yr}-{date[5:7]}{date[8:10]}-{hc}-{ac}"
        if mid in have: log.append(mid + ' 이미 있음'); continue
        if nolineup:   # 선수 명단이 없는 경기(포털에 점수만 있음): 경기 결과만 넣고 선수·이벤트는 비운다
            sc = lambda i: sum(int(i[k] or 0) for k in ('Half_b_Point', 'Half_a_Point', 'extend_b_Point', 'extend_a_Point'))
            newm.append(dict(match_id=mid, season=yr, league=league, round=m['roundId'], date=date, venue=mi['Field_Name'], home_team=hn, away_team=an,
                             home_score=sc(hi), away_score=sc(ai), attendance='', source=SRC, first_half_extra='', second_half_extra='', note='선수 명단·득점 기록 없음 (포털에 점수만 있음)'))
            have.add(mid); nolist.append(mid); continue
        # --- 선수 ---
        sides = {}
        for side, info, tc in (('H', hi, hc), ('A', ai, ac)):
            rows = []
            for r in d['playerList']:
                pos = r.get(side + '_Position_Name') or ''; name = r.get(side + '_Player_Name')
                if not name or pos == '계': continue
                ch = r.get('Home_Change' if side == 'H' else 'Away_Change') or ''
                rows.append(dict(no=int(r[side + '_Back_No'] or 0), name=name.strip(), pos=pos, ch=ch))
            st, sb = rows[:11], rows[11:]     # 기록부는 선발 11명 → 대기 순서. 포털의 '대기' 표기가 틀린 경기가 있어 위치로 가른다
            sides[side] = dict(st=st, sb=sb, team=code2name[tc], code=tc)
            if len(st) != 11: errs.append(f"{mid}: {sides[side]['team']} 선발 {len(st)}명")
        scored = {}  # 이름 -> 포털번호 (득점 기록에서)
        for s in d['scoreInfoList']:
            if s.get('Player_id'): scored[(s['Team_S_Name'], s.get('G_Name'))] = s['Player_id']
            if s.get('Ast_Player_id'): scored[(s['Team_S_Name'], s.get('A_Name'))] = s['Ast_Player_id']
        pidmap = {}   # (side, 배번) -> player_id
        def resolve(side, row):
            S = sides[side]; code = S['code']; nm = row['name']
            ids = cand.get((code, yr, nm), set())
            base = re.sub(r'\(.*\)$', '', re.sub(r'(?<=[가-힣])[0-9C]+$', '', nm)).strip()   # 동명이인 표기·괄호 표기(신의손(샤리체프))   # 기록부의 동명이인 구분 표기(최현1, 에벨톤C)는 포털 이름에 없음
            if not ids and base != nm:
                ids = cand.get((code, yr, base), set())
                if len(ids) == 1: nm = base
            if len(ids) > 1:
                hit = {i for (tn, gn), i in scored.items() if gn == nm and i in ids}
                ids = hit if len(hit) == 1 else ids
            kid = next(iter(ids)) if len(ids) == 1 else ''
            if not kid: log.append(f"{mid}: {S['team']} {row['no']}번 {nm} 포털 선수 번호 못 찾음({len(ids)}건) → 번호 없이 등록")
            key = (kid or nm, S['team'], yy, str(row['no'])); r = byk.get(key)
            if not r:
                base = f"{code}-{yy}-{row['no']:02d}"; i = base; suf = iter(list('bcdefghijklmnopqrstuvwxyz') + [a + b for a in 'abcdefghijklmnopqrstuvwxyz' for b in 'abcdefghijklmnopqrstuvwxyz'])
                while i in used: i = base + next(suf)
                used.add(i)
                r = dict(player_id=i, name=nm, birth_date=(pp[kid]['birth_date'] if kid else ''), position='', team=S['team'], shirt_no=str(row['no']), source=SRC, kleague_id=kid)
                rrows.append(r); newr.append(r); byk[key] = r
            return r['player_id']
        for side in ('H', 'A'):
            S = sides[side]
            for row in S['st']: pidmap[(side, row['no'], 'S', row['name'])] = resolve(side, row)
            for row in S['sb']:
                if row['ch']: pidmap[(side, row['no'], 'B', row['name'])] = resolve(side, row)
        def pid_of(side, no):   # 같은 팀에 같은 배번이 겹치는 구기록이 있어, 하나로 정해질 때만 돌려준다
            for kind in ('S', 'B'):
                c = [p for (sd, n_, k, _), p in pidmap.items() if sd == side and n_ == no and k == kind]
                if len(c) == 1: return c[0]
            return None
        byname = {}
        for (sd, n_, k, nmx), p in pidmap.items(): byname.setdefault((sd, nmx), p)
        for side in ('H', 'A'):
            for row in sides[side]['st']:
                if row['pos'] in POS: posvote[pidmap[(side, row['no'], 'S', row['name'])]][POS[row['pos']]] += 1
        ev = []
        def add(minute_, typ, pid, rel=None, team=None, note=''):
            ev.append(dict(minute=minute_[0], extra_minute=minute_[1] or '', type=typ, player_id=pid, team=team, related_player_id=rel or '', note=note))
        for side in ('H', 'A'):
            S = sides[side]
            for row in S['st']: add((0, 0), 'START', pidmap[(side, row['no'], 'S', row['name'])], team=S['team'])
            # 교체: 선발의 '나감' 칸 + 대기 선수의 '들어옴' 칸
            for row in S['st']:
                if not row['ch']: continue
                for h_, t_, o_ in tok(row['ch']):
                    if o_ is None: unpaired.add(mid); continue
                    if not pid_of(side, o_): unpaired.add(mid); log.append(f"{mid}: {S['team']} {row['name']} 교체 상대 배번 {o_} 이 없거나 겹쳐서 짝을 못 지음"); continue
                    add(tmin(h_, t_), 'SUB_OUT', pidmap[(side, row['no'], 'S', row['name'])], pid_of(side, o_), S['team'])
            for row in S['sb']:
                if not row['ch']: continue
                for h_, t_, o_ in tok(row['ch']):
                    if o_ is None: add(tmin(h_, t_), 'SUB_IN', pidmap[(side, row['no'], 'B', row['name'])], None, S['team'])   # 투입 기록(상대는 나감 칸에서 짝지음)
                    else: add(tmin(h_, t_), 'SUB_OUT', pidmap[(side, row['no'], 'B', row['name'])], pid_of(side, o_), S['team'])
        # SUB_IN 의 상대(related)는 같은 시각·같은 팀의 SUB_OUT 으로 채운다
        outs = [e for e in ev if e['type'] == 'SUB_OUT']
        for e in ev:
            if e['type'] != 'SUB_IN': continue
            c = [o for o in outs if o['team'] == e['team'] and (o['minute'], o['extra_minute']) == (e['minute'], e['extra_minute']) and o['related_player_id'] == e['player_id']]
            if len(c) == 1: e['related_player_id'] = c[0]['player_id']
            elif not any(o['team'] == e['team'] for o in outs) or not c: unpaired.add(mid)   # 구기록: 교체 투입만 있고 나간 선수 표기가 없음
            else: errs.append(f"{mid}: {e['team']} 교체 투입 {e['player_id']} 의 나간 선수를 못 짝지음({len(c)}건)")
        # 득점
        for s in sorted(d['scoreInfoList'], key=lambda x: (halfcode(x['Code_Name']) if x.get('Code_Name') else 9)):
            if not s.get('Team_S_Name'): continue
            h_ = halfcode(s['Code_Name']); mm = re.match(r'\s*(?:전반|후반)\s*(\d+)분', s['Remark']); t_ = int(mm.group(1)); mt = tmin(h_, t_)
            side = 'H' if team_of(s['Team_S_Name'], yr) == hc else 'A'; other = 'A' if side == 'H' else 'H'
            if s['Self_Goal_YN'] == 'Y':
                p = byname.get((other, (s['G_Name'] or '').strip()))
                if not p: errs.append(f"{mid}: 자책골 {s['G_Name']} 명단에 없음"); continue
                add(mt, 'OWN_GOAL', p, None, sides[side]['team'])
            else:
                p = byname.get((side, (s['G_Name'] or '').strip())); a_ = byname.get((side, (s.get('A_Name') or '').strip())) if s.get('Ast_Player_id') else None
                if not p or (s.get('Ast_Player_id') and not a_): errs.append(f"{mid}: 득점 {s['G_Name']}/{s.get('A_Name')} 명단에 없음"); continue
                add(mt, 'GOAL', p, a_, sides[side]['team'])
        # 경고·퇴장 (두 번째 경고로 인한 퇴장은 '[경고]' 두 개 뒤 '[퇴장]' 으로 나올 수 있어 퇴장만 기록하고 앞의 경고는 그대로 둠)
        for ci in d['cardInfoList']:
            if not ci.get('Team_S_Name'): continue
            side = 'H' if team_of(ci['Team_S_Name'], yr) == hc else 'A'
            for kind, half, t_, nm in re.findall(r'\[(경고|퇴장)\]\s+(전반|후반|연장전반|연장후반)(\d+)\s+(.+?)(?:,\s*\[|$)', ci['Warn_desc']):
                p = byname.get((side, nm.strip()))
                if not p: log.append(f"{mid}: 카드 {kind} {half}{t_} {nm.strip()} — 출전 명단에 없어 반영 안 함"); continue
                add(tmin(halfcode(half), int(t_)), 'YELLOW' if kind == '경고' else 'RED', p, None, sides[side]['team'])
        ev.sort(key=lambda x: (x['minute'], x['extra_minute'] or 0, ORD.get(x['type'], 3)))
        hs = sum(int(hi[k] or 0) for k in ('Half_b_Point', 'Half_a_Point', 'extend_b_Point', 'extend_a_Point'))
        as_ = sum(int(ai[k] or 0) for k in ('Half_b_Point', 'Half_a_Point', 'extend_b_Point', 'extend_a_Point'))
        short = []
        for tn, sc in ((sides['H']['team'], hs), (sides['A']['team'], as_)):
            n = sum(1 for x in ev if x['team'] == tn and x['type'] in ('GOAL', 'OWN_GOAL'))
            if n > sc: errs.append(f'{mid}: {tn} 득점 이벤트 {n} > 점수 {sc}')
            elif n < sc: short.append(f'{tn} 득점 기록 {n}/{sc}')   # 포털 원자료에 득점 기록이 모자란 경기: 지어내지 않고 메모만 남긴다
        note = []
        old = [n_ for n_, t_ in ((hi['Team_Name'], sides['H']['team']), (ai['Team_Name'], sides['A']['team'])) if n_ not in t_]
        if old: note.append('당시 팀 이름 ' + ' / '.join(old))
        if short: note.append('득점 기록이 점수보다 적음(포털 원자료 기준): ' + ', '.join(short))
        if any(e['minute'] > 90 for e in ev) or d['homeInfo'].get('extend_b_Point') or d['homeInfo'].get('extend_a_Point') or d['awayInfo'].get('extend_b_Point') or d['awayInfo'].get('extend_a_Point'): note.append('연장전 포함')
        if d['psoYn'] == 'Y': note.append(f"승부차기 {hi.get('tk_point')}-{ai.get('tk_point')} (승부차기 득점은 이벤트로 기록하지 않음)")
        if mn and cup: note.append(mn)
        newm.append(dict(match_id=mid, season=yr, league=league, round=m['roundId'], date=date, venue=mi['Field_Name'], home_team=sides['H']['team'], away_team=sides['A']['team'],
                         home_score=hs, away_score=as_, attendance=mi['Audiance_qty'] if mi['Audiance_qty'] not in ('', '0') else '', source=SRC, first_half_extra='', second_half_extra='', note='; '.join(note)))
        for x in ev:
            n0 += 1; x.update(event_id=f'E{n0:05d}', match_id=mid, source=SRC); newe.append(x)
        have.add(mid)
    for r in rrows:
        v = posvote.get(r['player_id'])
        if v and not r['position']: r['position'] = v.most_common(1)[0][0]
    print(f'선수 명단 없이 점수만 넣은 경기 {len(nolist)}건')
    print(f'교체 나간 선수 표기가 없는 구기록 경기 {len(unpaired)}건')
    print(f'신규 경기 {len(newm)} · 이벤트 {len(newe)} · 새 선수 행 {len(newr)} (포털 번호 있음 {sum(1 for r in newr if r["kleague_id"])})')
    print('리그별', dict(Counter(x['league'] for x in newm)))
    for l in log[:25]: print('  참고:', l)
    if len(log) > 25: print(f'  … 참고 {len(log) - 25}건 더')
    if errs: sys.exit('✗ 문제:\n  - ' + '\n  - '.join(errs[:40]) + (f'\n  … {len(errs)} 건' if len(errs) > 40 else ''))
    if dry: print('(dry-run)'); return
    mrows += newm; erows += newe
    wr('matches', mh, mrows, nm_m); wr('roster', rh, rrows, nm_r); wr('events', eh, erows, nm_e)
    print('✓ 저장')


if __name__ == '__main__':
    main()
