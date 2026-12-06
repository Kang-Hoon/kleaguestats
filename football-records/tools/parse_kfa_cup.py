#!/usr/bin/env python3
"""JoinKFA 코리아컵(구 FA컵) 경기 상세 원본(kfa_cup_raw.json, 글자+화면좌표)을 구조화한다.

사용: python3 tools/parse_kfa_cup.py kfa_cup_raw.json cup_parsed.json
각 경기: 메타(경기번호·일시·장소·관중·추가시간), 홈/원정, 점수, 감독, 선발·후보, 교체, 득점·도움·경고·퇴장, 자책골.
심판·의무진·코치 이름은 읽지 않는다(감독 1명만).
"""
import json, re, sys, collections

NOISE = re.compile(r'^[hHwW]\s?\d+$')
SIDE_X = 640            # 이 값보다 왼쪽이 홈, 오른쪽이 원정


def num_list(s):
    """'29,45\'1,90(+2)' -> [(29,0),(45,1),(90,2)]  (분, 추가시간)"""
    out = []
    for tok in re.split(r'[,\s]+', s.strip()):
        m = re.match(r"^(\d+)(?:['’](\d+)|\(\+(\d+)\))?$", tok)
        if m:
            out.append((int(m.group(1)), int(m.group(2) or m.group(3) or 0)))
    return out


def nearest(items, label, dx_max=400, dy=10):
    """label 오른쪽에서 같은 줄에 있는 가장 가까운 값."""
    cands = [i for i in items if i[0] == label]
    out = []
    for lt, lx, ly in cands:
        vs = [(x, t) for t, x, y in items if abs(y - ly) <= dy and lx < x <= lx + dx_max and t != label]
        if vs:
            out.append(min(vs)[1])
    return out


def side_items(items, side):
    return [i for i in items if (i[1] < SIDE_X) == (side == 'home') and not NOISE.match(i[0])]


def rows_by_y(its, y0, y1, tol=4):
    rows = collections.defaultdict(list)
    for t, x, y in its:
        if y0 <= y < y1:
            rows[y].append((x, t))
    merged = []
    for y in sorted(rows):
        if merged and abs(y - merged[-1][0]) <= tol:
            merged[-1][1].extend(rows[y])
        else:
            merged.append([y, list(rows[y])])
    return [(y, sorted(r)) for y, r in merged]


def parse_side(its):
    titles = {t: y for t, x, y in its if t.startswith('선발출전선수') or t in ('후보선수', '교체선수', '자책골', '지도자/임원 경고/퇴장')}
    ys = sorted(set(titles.values()))
    def end_of(y):
        nxt = [v for v in ys if v > y]
        return nxt[0] if nxt else 10 ** 9
    st_y = next((y for t, y in titles.items() if t.startswith('선발출전선수')), None)
    bn_y = titles.get('후보선수'); sb_y = titles.get('교체선수'); og_y = titles.get('자책골')
    res = {'starters': [], 'bench': [], 'subs': [], 'own_goals': []}
    m = re.search(r'총경기시간:(\d+)분', next((t for t in titles if t.startswith('선발출전선수')), ''))
    res['total_min'] = int(m.group(1)) if m else None

    def player_table(y0, y1):
        rows = rows_by_y(its, y0, y1)
        hdr = None; out = []
        for y, r in rows:
            texts = [t for x, t in r]
            if hdr is None:
                if '배번' in texts and '선수이름' in texts:
                    hdr = {t: x for x, t in r}
                continue
            col = {}
            for x, t in r:
                best = min(hdr.items(), key=lambda kv: abs(kv[1] - x))
                if abs(best[1] - x) <= 14:
                    col.setdefault(best[0], t)
            if '배번' not in col or '선수이름' not in col:
                continue
            nm = col['선수이름']; cap = '(주장)' in nm
            nm = nm.replace('(주장)', '').strip()
            out.append({'shirt': col['배번'], 'pos': col.get('포지션', ''), 'name': nm, 'captain': cap,
                        'goals': num_list(col.get('득점', '')), 'assists': num_list(col.get('도움', '')),
                        'yellows': num_list(col.get('경고', '')), 'reds': num_list(col.get('퇴장', '')),
                        'pso': col.get('PSO', '')})
        return out

    if st_y is not None:
        res['starters'] = player_table(st_y, bn_y if bn_y else end_of(st_y))
    if bn_y is not None:
        res['bench'] = player_table(bn_y, sb_y if sb_y else end_of(bn_y))
    if sb_y is not None:
        rows = rows_by_y(its, sb_y, end_of(sb_y))
        hdr_seen = False
        for y, r in rows:
            texts = [t for x, t in r]
            if not hdr_seen:
                if '시간' in texts: hdr_seen = True
                continue
            if 'IN' in texts or 'OUT' in texts:
                continue
            xs = [x for x, t in r]
            if len(r) >= 5:
                r = sorted(r)
                res['subs'].append({'minute': int(re.sub(r'\D', '', r[0][1]) or 0), 'in_shirt': r[1][1], 'in_name': r[2][1].replace('(주장)', '').strip(),
                                    'out_shirt': r[3][1], 'out_name': r[4][1].replace('(주장)', '').strip()})
    if og_y is not None:
        rows = rows_by_y(its, og_y, end_of(og_y))
        hdr_seen = False
        for y, r in rows:
            texts = [t for x, t in r]
            if not hdr_seen:
                if '시간' in texts: hdr_seen = True
                continue
            if len(r) >= 3:
                r = sorted(r)
                res['own_goals'].append({'minute': int(re.sub(r'\D', '', r[0][1]) or 0), 'shirt': r[1][1], 'name': r[2][1].replace('(주장)', '').strip()})
    return res


def parse_match(rec):
    items = [tuple(i) for i in rec['lines']]
    meta = {}
    meta['match_no'] = (nearest(items, '경기번호') or [None])[0]
    meta['title'] = (nearest(items, '대회명') or [None])[0]
    meta['datetime'] = (nearest(items, '일시') or [None])[0]
    meta['venue'] = (nearest(items, '장소') or [None])[0]
    att = (nearest(items, '관중수') or [''])[0]
    meta['attendance'] = int(re.sub(r'\D', '', att)) if re.search(r'\d', att or '') else None
    tt = (nearest(items, '총경기시간') or [''])[0]
    mm = re.search(r'추가\s*\((\d+)분\+(\d+)분\)', tt or '')
    meta['first_half_extra'] = int(mm.group(1)) if mm else None
    meta['second_half_extra'] = int(mm.group(2)) if mm else None
    meta['has_et'] = bool(re.search(r'연장', tt or ''))
    meta['time_text'] = tt
    dm = re.match(r'(\d{4}-\d{2}-\d{2}) \(.\) (\d{2}:\d{2})', meta['datetime'] or '')
    meta['date'] = dm.group(1) if dm else None; meta['time'] = dm.group(2) if dm else None
    # 점수줄: 팀이름·합계
    row = [i for i in items if 440 <= i[2] <= 490 and 'FA' != i[0]]
    left = sorted([i for i in row if i[1] < 330], key=lambda i: i[1])
    right = sorted([i for i in row if i[1] > 700 or (i[1] > 600 and not i[0].isdigit())], key=lambda i: i[1])
    hs = [i for i in row if i[0].isdigit() and 480 <= i[1] <= 560]
    as_ = [i for i in row if i[0].isdigit() and 680 <= i[1] <= 740]
    home = next((i[0] for i in row if i[1] < 330 and not i[0].isdigit()), None)
    away = next((i[0] for i in row if i[1] > 740 and not i[0].isdigit()), None)
    meta['home'] = home; meta['away'] = away
    meta['home_score'] = int(hs[0][0]) if hs else None
    meta['away_score'] = int(as_[0][0]) if as_ else None
    # 구간별 점수(전반·후반·연장전반·연장후반·승부차기)
    lab = {t: y for t, x, y in items if t in ('전반전', '후반전', '연장전반', '연장후반', '승부차기') and 400 < y < 600}
    per = {}
    for k, y in lab.items():
        h = [i for i in items if i[0].isdigit() and abs(i[2] - y) <= 4 and 540 <= i[1] <= 600]
        a = [i for i in items if i[0].isdigit() and abs(i[2] - y) <= 4 and 640 <= i[1] <= 700]
        per[k] = (int(h[0][0]) if h else None, int(a[0][0]) if a else None)
    meta['periods'] = per
    coaches = sorted([i for i in items if i[0].endswith('(감독)')], key=lambda i: i[1])
    ch = [i[0][:-4] for i in coaches if i[1] < SIDE_X]; ca = [i[0][:-4] for i in coaches if i[1] >= SIDE_X]
    meta['home_coach'] = ch[0] if ch else None; meta['away_coach'] = ca[0] if ca else None
    out = {'tag': rec['tag'], 'k': rec['k'], 'meta': meta,
           'home_side': parse_side(side_items(items, 'home')), 'away_side': parse_side(side_items(items, 'away'))}
    # 감독 라인(표 안의 '감독' 직급)도 보조로 사용
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    raw = json.load(open(src, encoding='utf-8'))
    parsed = [parse_match(r) for r in raw]
    json.dump(parsed, open(dst, 'w', encoding='utf-8'), ensure_ascii=False)
    print('parsed', len(parsed))


if __name__ == '__main__':
    main()
