#!/usr/bin/env python3
"""parse_kfa_cup.py 결과(JSON)를 data/*.csv 에 반영한다 (league = 코리아컵, match_id 접두 KC-).
다시 실행하면 이전에 넣은 코리아컵 행(KC- 경기·그 이벤트·이 도구가 만든 선수·팀)을 지우고 새로 넣는다.
사용: python3 tools/import_kfa_cup.py cup_parsed.json [--dry]
"""
import csv, json, os, re, sys, collections

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
SRC = 'https://www.joinkfa.com (코리아컵 경기결과)'
LEAGUE = '코리아컵'
NEWTEAM_STATUS = '코리아컵 임시(JoinKFA 팀명)'

# JoinKFA 팀명 → teams.csv 기존 팀명 (같은 구단이 확실한 것만)
ALIAS = {
    'FC서울': 'FC 서울', 'FC안양': 'FC 안양', '강원FC': '강원 FC', '경남FC': '경남 FC', '광주FC': '광주 FC',
    '김천상무프로축구단': '김천 상무 FC', '김포FC': '김포 FC', '김해FC2008': '김해 FC 2008', '대구FC': '대구 FC',
    '대전코레일FC': '대전 코레일 FC', '대전한국철도축구단': '대전 코레일 FC', '대전하나시티즌': '대전 하나 시티즌',
    '부산아이파크': '부산 아이파크', '부천FC1995': '부천 FC 1995', '서울이랜드FC': '서울 이랜드 FC', '성남FC': '성남 FC',
    '수원FC': '수원 FC', '수원삼성블루윙즈': '수원 삼성 블루윙즈', '안산그리너스FC': '안산 그리너스 FC',
    '울산HDFC': '울산 HD FC', '울산현대': '울산 HD FC', '인천유나이티드': '인천 유나이티드 FC', '전남드래곤즈': '전남 드래곤즈',
    '전북현대모터스': '전북 현대 모터스', '제주SKFC': '제주 SK FC', '제주유나이티드': '제주 SK FC', '포항스틸러스': '포항 스틸러스',
    '충남아산프로축구단': '충남 아산 FC', '충북청주FC': '충북 청주 FC', '천안시티FC': '천안 시티 FC', '화성FC': '화성 FC',
    '경주한수원축구단': '경주한수원FC', '평창유나이티드축구클럽': '평창유나이티드', '평택시티즌FC': '평택시티즌', '세종SA축구단': '세종SA',
}
# teams.csv 에 없는 팀: JoinKFA 팀명 → 새 팀 코드 (임시)
NEW = {
    'FC세종': 'SEF', 'FC충주': 'CJF', '강릉시민축구단': 'GNC', '경기수원시수원시티FC': 'SWC', '경기양주시덕계축구회': 'YDG',
    '경기이천시마장FC': 'ICM', '경남김해시재믹스축구클럽': 'GJM', '경남양산시양산유나이티드': 'YSU', '경남양산시어곡fc': 'YSE',
    '고양시민축구단': 'GYC', '광주서구화정FC': 'GHJ', '광주서구효창FC': 'GHC', '김해시청축구단': 'KHS', '대구달서구청솔FC': 'DCS',
    '대전유성구서부FC': 'DYS', '대전중구독수리FC': 'DJD', '서울관악구벽산플레이어스FC': 'SGB', '서울노원유나이티드': 'SNU',
    '서울성동구FC투게더': 'SST', '서울양천구TNTFC': 'SYT', '서울용산구건융FC': 'SYG', '세종욱일FC': 'SJW', '양주시민축구단': 'YJC',
    '연천FC': 'YCN', '울산북구523FC': 'UBG', '인천남동구민축구단': 'INN', '인천남동구인천간석FC': 'ING', '인천서구인천서곶SM': 'ISS',
    '인천중구인천송월FC': 'IJS', '전남목포시갓당대': 'MGD', '전남신안군신안FC': 'SAN', '전북전주OFC': 'JOF', '전북정읍시피닉스FC': 'JPX',
    '전주시민축구단': 'JJC', '창원시청축구단': 'CWC', '천안시축구단': 'CAC', '청주FC': 'CJC', '충북청주시SMC엔지니어링': 'CSM',
    '충북청주시쇼킹': 'CSK', '충주시민축구단': 'CJS', '파주시민축구단': 'PJC',
}
# 날짜 → 라운드 (연도별). 결승·4강 2경기제는 1차전/2차전
ROUNDS = {
    '2021': {'03-06': '1라운드', '03-07': '1라운드', '03-27': '2라운드', '03-28': '2라운드', '04-14': '3라운드', '05-26': '16강', '08-11': '8강', '10-27': '4강', '11-24': '결승 1차전', '12-11': '결승 2차전'},
    '2022': {'02-19': '1라운드', '02-20': '1라운드', '03-09': '2라운드', '04-27': '3라운드', '05-25': '16강', '06-29': '8강', '10-05': '4강', '10-27': '결승 1차전', '10-30': '결승 2차전'},
    '2023': {'03-04': '1라운드', '03-05': '1라운드', '03-29': '2라운드', '03-30': '2라운드', '04-12': '3라운드', '05-02': '3라운드', '05-24': '16강', '06-28': '8강', '11-01': '4강', '11-04': '결승'},
    '2024': {'03-09': '1라운드', '03-10': '1라운드', '03-23': '2라운드', '03-24': '2라운드', '04-17': '3라운드', '06-19': '16강', '07-17': '8강', '08-21': '4강 1차전', '08-28': '4강 2차전', '11-30': '결승'},
    '2025': {'03-08': '1라운드', '03-09': '1라운드', '03-19': '2라운드', '03-22': '2라운드', '03-23': '2라운드', '04-16': '3라운드', '05-14': '16강', '07-02': '8강', '08-20': '4강 1차전', '08-27': '4강 2차전', '12-06': '결승'},
}


def rd(n): return list(csv.DictReader(open(os.path.join(D, n + '.csv'), encoding='utf-8')))


def wr(n, rows, fields):
    path = os.path.join(D, n + '.csv')
    nl = '\r\n' if b'\r\n' in open(path, 'rb').read(4096) else '\n'     # 기존 파일의 줄바꿈 유지
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator=nl); w.writeheader(); w.writerows(rows)


def main():
    parsed = json.load(open(sys.argv[1], encoding='utf-8'))
    dry = '--dry' in sys.argv
    T, M, P, E = rd('teams'), rd('matches'), rd('roster'), rd('events')
    tf, mf, pf, ef = list(T[0].keys()), list(M[0].keys()), list(P[0].keys()), list(E[0].keys())
    # 이전에 넣은 코리아컵 행 제거
    M = [m for m in M if not m['match_id'].startswith('KC-')]
    kc_ids = {m['match_id'] for m in rd('matches') if m['match_id'].startswith('KC-')}
    E = [e for e in E if e['match_id'] not in kc_ids]
    P = [p for p in P if p['source'] != SRC]
    T = [t for t in T if t['code_status'] != NEWTEAM_STATUS]
    codes = {t['team_code'] for t in T}
    byname = {t['name']: t['team_code'] for t in T}
    for nm, c in NEW.items():
        assert c not in codes, c
        T.append({'team_code': c, 'name': nm, 'league': LEAGUE, 'code_status': NEWTEAM_STATUS, 'emblem': ''}); codes.add(c); byname[nm] = c
    assert len(set(NEW.values())) == len(NEW)
    canon = lambda n: ALIAS.get(n, n)
    for p in parsed:
        for k in ('home', 'away'):
            assert canon(p['meta'][k]) in byname, p['meta'][k]

    ids = {p['player_id'] for p in P}
    ros = {}                      # (팀, 시즌2자리, 이름) → player_id  (기존 K리그 선수 포함)
    kshirt = collections.defaultdict(list)   # (팀, 시즌2자리, 등번호) → K리그 선수 id (kleague_id 있는 행)
    for p in P:
        m = re.match(r'^[A-Z]{3}-(\d{2})-', p['player_id'])
        ros.setdefault((p['team'], m[1], p['name']), p['player_id'])
        if p['kleague_id']: kshirt[(p['team'], m[1], str(int(p['shirt_no'])))].append(p['player_id'])
    newp = []
    used_k = set()
    def pid_for(team, yy, name, shirt, pos):
        k = (team, yy, name)
        if k in ros: return ros[k]
        if re.search(r'[A-Za-z]', name):      # 외국인 선수: 사이트는 영문, 연맹은 한글 표기 → 같은 팀·시즌·등번호 K리그 선수로 연결
            c = [x for x in kshirt.get((team, yy, str(int(shirt))), []) if x not in used_k]
            if len(c) == 1:
                used_k.add(c[0]); ros[k] = c[0]; return c[0]
        base = '%s-%s-%02d' % (byname[team], yy, int(shirt))
        pid, suf = base, ''
        for s in 'bcdefghij':
            if pid not in ids: break
            pid = base + s
        assert pid not in ids, pid
        ids.add(pid); ros[k] = pid
        newp.append({'player_id': pid, 'name': name, 'birth_date': '', 'position': pos, 'team': team, 'shirt_no': str(int(shirt)), 'source': SRC, 'kleague_id': ''})
        return pid

    evn = max([int(e['event_id'][1:]) for e in E] + [0])
    newm, newe = [], []
    seen = set()
    def ev(mid, minute, extra, typ, pid, team, rel='', note=''):
        nonlocal evn
        evn += 1
        newe.append({'event_id': 'E%05d' % evn, 'match_id': mid, 'minute': minute, 'extra_minute': extra or '', 'type': typ, 'player_id': pid, 'team': team, 'related_player_id': rel, 'source': SRC, 'note': note})

    warn = []
    for p in sorted(parsed, key=lambda p: (p['meta']['date'], int(p['meta']['match_no']))):
        m = p['meta']; yr = m['date'][:4]; yy = yr[2:]
        H, A = canon(m['home']), canon(m['away'])
        mid = 'KC-%s-%s-%s-%s' % (yr, m['date'][5:].replace('-', ''), byname[H], byname[A])
        assert mid not in seen, mid; seen.add(mid)
        per = m['periods']; pso = per.get('승부차기') or [None, None]
        et = any(per.get(k, [0, 0])[0] or per.get(k, [0, 0])[1] for k in ('연장전반', '연장후반'))
        rnd = ROUNDS[yr].get(m['date'][5:])
        if not rnd: warn.append((mid, 'round?'))
        notes = []
        if et or pso[0] is not None or '연장' in (m['time_text'] or ''): notes.append('연장전 포함')
        if pso[0] is not None and (pso[0] or pso[1]):
            w = H if pso[0] > pso[1] else A
            notes.append('승부차기 %d-%d로 %s 승리 (승부차기 기록은 넣지 않음)' % (pso[0], pso[1], w))
        newm.append({'match_id': mid, 'season': yr, 'league': LEAGUE, 'round': rnd or '', 'date': m['date'], 'venue': m['venue'] or '',
                     'home_team': H, 'away_team': A, 'home_score': m['home_score'], 'away_score': m['away_score'],
                     'attendance': m['attendance'] or '', 'source': SRC,
                     'first_half_extra': m['first_half_extra'] if m['first_half_extra'] is not None else '',
                     'second_half_extra': m['second_half_extra'] if m['second_half_extra'] is not None else '', 'note': ' · '.join(notes), '_no': m['match_no']})
        sides = {}
        for key, team in (('home_side', H), ('away_side', A)):
            s = p[key]; byshirt = {}
            for x in s['starters'] + s['bench']:
                x['pid'] = pid_for(team, yy, x['name'], x['shirt'], x['pos']); byshirt[x['shirt']] = x
            sides[key] = (team, s, byshirt)
        pending_red = []
        for key, (team, s, byshirt) in sides.items():
            opp = sides['away_side' if key == 'home_side' else 'home_side']
            for x in s['starters']: ev(mid, 0, '', 'START', x['pid'], team)
            for sb in s['subs']:
                i, o = byshirt.get(sb['in_shirt']), byshirt.get(sb['out_shirt'])
                if not i or not o: warn.append((mid, 'sub?', sb)); continue
                ev(mid, sb['minute'], '', 'SUB_OUT', o['pid'], team, i['pid']); ev(mid, sb['minute'], '', 'SUB_IN', i['pid'], team, o['pid'])
            # 득점 + 도움 짝짓기
            asst = [(a, x['pid']) for x in s['starters'] + s['bench'] for a in x['assists']]
            for x in s['starters'] + s['bench']:
                for g in x['goals']:
                    rel = ''
                    for j, (a, apid) in enumerate(asst):
                        if tuple(a) == tuple(g) and apid != x['pid']: rel = apid; asst.pop(j); break
                    ev(mid, g[0], g[1] or '', 'GOAL', x['pid'], team, rel)
                ys = [tuple(g) for g in x['yellows']]
                for g in x['reds']:
                    g = tuple(g); note = ''
                    if len(ys) >= 2 and g in ys:      # 같은 시각의 두 번째 경고 → 경고 누적 퇴장
                        ys.remove(g); note = '경고 누적 퇴장'
                    pending_red.append((g, note))
                for g in ys: ev(mid, g[0], g[1] or '', 'YELLOW', x['pid'], team)
                for g, note in pending_red: ev(mid, g[0], g[1] or '', 'RED', x['pid'], team, '', note)
                pending_red = []
            for og in s['own_goals']:
                x = byshirt.get(og['shirt'])
                if not x: warn.append((mid, 'og?', og)); continue
                ev(mid, og['minute'], '', 'OWN_GOAL', x['pid'], opp[0])
    # 경기별 득점 일치 점검
    cnt = collections.Counter((e['match_id'], e['team']) for e in newe if e['type'] in ('GOAL', 'OWN_GOAL'))
    for m in newm:
        for side in ('home', 'away'):
            if cnt[(m['match_id'], m[side + '_team'])] != int(m[side + '_score']):
                warn.append((m['match_id'], '득점 이벤트 ≠ 점수', side, cnt[(m['match_id'], m[side + '_team'])], m[side + '_score']))
                tag = '득점 이벤트 일부 누락(원본 득점 칸이 일부만 표시됨)'
                if tag not in m['note']: m['note'] = (m['note'] + ' · ' if m['note'] else '') + tag
    for m in newm: m.pop('_no')
    print('경기 %d · 새 선수 %d · 이벤트 %d · 새 팀 %d' % (len(newm), len(newp), len(newe), len(NEW)))
    for w in warn: print('  경고', w)
    if dry: return
    wr('teams', T, tf); wr('matches', M + newm, mf); wr('roster', P + newp, pf); wr('events', E + newe, ef)


if __name__ == '__main__':
    main()
