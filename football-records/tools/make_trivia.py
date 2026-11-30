#!/usr/bin/env python3
"""로딩 화면용 트리비아(trivia.js) 생성. 데이터에서 계산한 문구 + 출처 확인한 외부 문구.

사용: python3 tools/make_trivia.py [--print]
- 모든 데이터 문구는 data/*.csv 에서 계산한다(손으로 쓴 숫자 없음). 범위는 K리그1·K리그2·플레이오프(2013~).
- 외부 문구는 EXTERNAL 에 출처와 기준 시점을 같이 적는다. 출처를 확인한 것만 넣는다.
"""
import csv, json, os, re, sys, collections, datetime as dt

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = os.path.join(ROOT, 'data')
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n), encoding='utf-8')))
LG = ('K리그1', 'K리그2', '플레이오프')
nm = lambda s: re.sub(r'\d+$', '', s or '')           # 동명이인 구분용 숫자 제거
fmt = lambda d: f"{int(d[:4])}년 {int(d[5:7])}월 {int(d[8:10])}일"

ALL = {m['match_id']: m for m in rd('matches.csv') if m['league'] in LG}
# 2026 K리그1은 대전만 수집돼 있어 일반 통계에서는 제외(대전 문구는 ALL 사용)
M = {k: m for k, m in ALL.items() if not (m['season'] == '2026' and m['league'] == 'K리그1')}
roster = {r['player_id']: r for r in rd('roster.csv')}
EV_ALL = [e for e in rd('events.csv') if e['match_id'] in ALL]
EV = [e for e in EV_ALL if e['match_id'] in M]
seasons = sorted({int(m['season']) for m in M.values()})
SCOPE_SHORT = "승강제 이후(2013~) K리그1·K리그2·플레이오프 기록 기준(K리그1은 2025시즌까지)"
SCOPE = SCOPE_SHORT
pk = lambda pid: (roster[pid]['kleague_id'] or pid) if pid in roster else pid
pname = lambda pid: nm(roster[pid]['name']) if pid in roster else pid
sc = lambda m: (int(m['home_score']), int(m['away_score']))
T = []  # (문구, 기준)


def _jong(w):
    c = w.rstrip()[-1:]
    return (ord(c) - 0xAC00) % 28 if '가' <= c <= '힣' else 0
def i_ga(w): return w + ('이' if _jong(w) else '가')
def eun(w): return w + ('은' if _jong(w) else '는')
def euro(w): return w + ('으로' if _jong(w) and _jong(w) != 8 else '로')


def add(t, basis=SCOPE_SHORT): T.append({'t': t, 's': basis})


def age_text(b, d):
    """생일 b → 기준일 d의 만 나이(년·개월·일). 일수는 직전 달 길이로 빌림."""
    y1, m1, d1 = int(b[:4]), int(b[5:7]), int(b[8:10]); y2, m2, d2 = int(d[:4]), int(d[5:7]), int(d[8:10])
    days = d2 - d1; months = m2 - m1; years = y2 - y1
    if days < 0:
        months -= 1; pm = m2 - 1 or 12; py = y2 if m2 > 1 else y2 - 1
        days += (dt.date(py + (pm == 12), pm % 12 + 1, 1) - dt.date(py, pm, 1)).days
    if months < 0: years -= 1; months += 12
    return f"만 {years}세 {months}개월 {days}일", years * 372 + months * 31 + days


# ---------- 경기 단위 ----------
tot = lambda m: sum(sc(m))
mx = max(M.values(), key=tot)
top = [m for m in M.values() if tot(m) == tot(mx)]
if len(top) <= 3:
    add("한 경기 최다 득점은 양 팀 합계 " + f"{tot(mx)}골입니다: " + ", ".join(f"{fmt(m['date'])} {m['home_team']} {m['home_score']}-{m['away_score']} {m['away_team']}" for m in sorted(top, key=lambda x: x['date'])) + ".")
diff = lambda m: abs(sc(m)[0] - sc(m)[1])
md = max(M.values(), key=diff); topd = [m for m in M.values() if diff(m) == diff(md)]
if len(topd) <= 3:
    add("가장 큰 점수 차 경기는 " + ", ".join(f"{fmt(m['date'])} {m['home_team']} {m['home_score']}-{m['away_score']} {m['away_team']}" for m in topd) + f"로 {diff(md)}골 차입니다.")

# 경기장
vg = collections.Counter(); vn = collections.Counter()
for m in M.values():
    if m['venue']: vg[m['venue']] += tot(m); vn[m['venue']] += 1
(v, g), = vg.most_common(1)
add(f"가장 많은 골이 터진 경기장은 {v}입니다. {vn[v]}경기에서 {g}골이 나왔습니다.")
big = [(vg[x] / vn[x], x, vn[x]) for x in vn if vn[x] >= 50]
if big:
    a, x, n = max(big); add(f"경기당 평균 득점이 가장 높은 경기장은 {x}입니다(50경기 이상 중, 경기당 {a:.2f}골).")

# 시즌
byseason = collections.defaultdict(lambda: [0, 0])
for m in M.values():
    if m['league'] == 'K리그1' and m['season'] != str(seasons[-1]):
        byseason[m['season']][0] += tot(m); byseason[m['season']][1] += 1
if byseason:
    s, (g, n) = max(byseason.items(), key=lambda kv: kv[1][0] / kv[1][1])
    add(f"경기당 득점이 가장 많았던 K리그1 시즌은 {s}년으로 경기당 {g / n:.2f}골이었습니다.")
    s2, (g2, n2) = min(byseason.items(), key=lambda kv: kv[1][0] / kv[1][1])
    add(f"경기당 득점이 가장 적었던 K리그1 시즌은 {s2}년으로 경기당 {g2 / n2:.2f}골이었습니다.")

# 팀 시즌: 최다 득점/최소 실점/연승/무패 (K리그1, 완료된 시즌)
tstat = collections.defaultdict(lambda: [0, 0, 0])
seq = collections.defaultdict(list)
for m in sorted((x for x in M.values() if x['league'] == 'K리그1' and x['season'] != str(seasons[-1])), key=lambda x: (x['date'], x['match_id'])):
    h, a = sc(m)
    for team, f, c in ((m['home_team'], h, a), (m['away_team'], a, h)):
        k = (m['season'], team); tstat[k][0] += f; tstat[k][1] += c; tstat[k][2] += 1
        seq[k].append('W' if f > c else 'D' if f == c else 'L')
full = {k: v for k, v in tstat.items() if v[2] >= 33}
k, v = max(full.items(), key=lambda kv: kv[1][0]); add(f"K리그1 한 시즌 최다 득점 팀은 {k[0]}년 {k[1]}({v[0]}골, {v[2]}경기)입니다.")
k, v = min(full.items(), key=lambda kv: kv[1][1]); add(f"K리그1 한 시즌 최소 실점 팀은 {k[0]}년 {k[1]}({v[1]}골 실점, {v[2]}경기)입니다.")


def streak(seqs, ok):
    best = (0, None)
    for k, s in seqs.items():
        run = 0
        for r in s:
            run = run + 1 if ok(r) else 0
            if run > best[0]: best = (run, k)
    return best
n, k = streak(seq, lambda r: r == 'W'); add(f"K리그1 한 시즌 최다 연승은 {k[0]}년 {k[1]}의 {n}연승입니다.")
n, k = streak(seq, lambda r: r != 'L'); add(f"K리그1 한 시즌 최장 무패는 {k[0]}년 {k[1]}의 {n}경기입니다.")

# ---------- 선수 단위 ----------
goals = collections.defaultdict(collections.Counter)  # match -> player key -> goals
assists = collections.defaultdict(collections.Counter)
G = collections.Counter(); A = collections.Counter(); Y = collections.Counter(); R_ = collections.defaultdict(collections.Counter)
APP = collections.defaultdict(set); names = {}; first_half = collections.defaultdict(collections.Counter)
for e in EV:
    if e['player_id'] in roster: names[pk(e['player_id'])] = pname(e['player_id'])
    m = M[e['match_id']]
    if e['type'] in ('START', 'SUB_IN') and e['player_id'] in roster: APP[pk(e['player_id'])].add(e['match_id'])
    if e['type'] == 'GOAL' and e['player_id'] in roster:
        k = pk(e['player_id']); goals[e['match_id']][k] += 1; G[k] += 1
        if e['related_player_id'] in roster:
            k2 = pk(e['related_player_id']); names[k2] = pname(e['related_player_id']); assists[e['match_id']][k2] += 1; A[k2] += 1
    if e['type'] == 'YELLOW' and e['player_id'] in roster: Y[pk(e['player_id'])] += 1
    if e['type'] == 'RED' and e['player_id'] in roster: R_[m['season']][(pk(e['player_id']), m['match_id'])] += 1

for label, c, unit in (('득점', G, '골'), ('도움', A, '도움')):
    (k, n), = c.most_common(1)
    add(f"승강제 이후(2013~) 통산 최다 {label} 선수는 {names[k]}입니다({n}{unit}).")
ap = collections.Counter({k: len(v) for k, v in APP.items()})
(k, n), = ap.most_common(1); add(f"승강제 이후(2013~) 통산 최다 출장 선수는 {names[k]}입니다({n}경기).")
(k, n), = Y.most_common(1); add(f"승강제 이후 경고를 가장 많이 받은 선수는 {names.get(k, k)}입니다({n}회).")

# 해트트릭
hat = collections.Counter(); best4 = []
for mid, c in goals.items():
    for k, n in c.items():
        if n >= 3: hat[k] += 1
        if n >= 4: best4.append((n, k, mid))
(k, n), = hat.most_common(1); tie = [x for x, v in hat.items() if v == n]
if len(tie) == 1: add(f"해트트릭(한 경기 3골 이상)을 가장 많이 한 선수는 {names[k]}입니다({n}회).")
else: add("해트트릭(한 경기 3골 이상)을 가장 많이 한 선수는 " + ", ".join(names[x] for x in sorted(tie)) + f"로 각각 {n}회입니다.")
if best4:
    n4 = max(best4)[0]; bb = [x for x in best4 if x[0] == n4]
    if len(bb) <= 4: add(f"한 경기 개인 최다 득점은 {n4}골입니다: " + ", ".join(f"{names[k]}({fmt(M[mid]['date'])})" for n, k, mid in sorted(bb, key=lambda x: M[x[2]]['date'])) + ".")
bm = max((n, k, mid) for mid, c in assists.items() for k, n in c.items())
if bm[0] >= 3: add(f"한 경기 개인 최다 도움은 {bm[0]}개로, {i_ga(names[bm[1]])} {fmt(M[bm[2]]['date'])} 경기에서 기록했습니다.")

# 최고령/최연소 득점
ages = []
for e in EV:
    if e['type'] == 'GOAL' and e['player_id'] in roster and roster[e['player_id']]['birth_date']:
        m = M[e['match_id']]
        ok = 15 <= int(m['date'][:4]) - int(roster[e['player_id']]['birth_date'][:4]) <= 50
        if ok:
            t, key = age_text(roster[e['player_id']]['birth_date'], m['date']); ages.append((key, t, pname(e['player_id']), m['date']))
if ages:
    o = max(ages); y_ = min(ages)
    add(f"최고령 득점은 {o[2]}의 {o[1]} 골입니다({fmt(o[3])}).")
    add(f"최연소 득점은 {y_[2]}의 {y_[1]} 골입니다({fmt(y_[3])}).")

# 가장 많은 팀을 거친 선수 (K리그1·K리그2 로스터 기준)
teams = collections.defaultdict(set)
for r in roster.values():
    if r['kleague_id']:
        teams[r['kleague_id']].add(re.sub(r'\s*(FC|SK|HD)$', '', r['team']).strip())
tops = sorted(((len(v), k) for k, v in teams.items()), reverse=True)
if tops and tops[0][0] > tops[1][0]:
    k = tops[0][1]; add(f"승강제 이후 기록에서 가장 많은 구단을 거친 선수는 {names.get(k, k)}입니다({tops[0][0]}개 구단).")

# 흔한 성
fam = collections.Counter(nm(r['name'])[0] for r in {r['kleague_id']: r for r in roster.values() if r['kleague_id']}.values() if r['name'])
(f, n), = fam.most_common(1); tot_p = sum(fam.values())
add(f"기록에 있는 선수 {tot_p:,}명 중 가장 많은 성은 '{f}'입니다({n:,}명, {100 * n / tot_p:.0f}%).")

# 한 시즌 최다 퇴장 (선수)
rc = collections.Counter()
for s, c in R_.items():
    for (k, mid), n in c.items(): rc[(s, k)] += n
(sk, n), = rc.most_common(1); tie = [x for x, v in rc.items() if v == n]
if len(tie) == 1: add(f"한 시즌 가장 많이 퇴장당한 선수는 {sk[0]}년 {names.get(sk[1], sk[1])}입니다({n}회).")
cnt = collections.Counter()
for e in EV:
    if e['type'] == 'RED': cnt[e['match_id']] += 1
mid, n = cnt.most_common(1)[0]
if n >= 3 and list(cnt.values()).count(n) == 1:
    m = M[mid]; add(f"한 경기 최다 퇴장은 {n}명입니다({fmt(m['date'])}, {m['home_team']} 대 {m['away_team']}).", SCOPE_SHORT + " · 언론 보도와 일치(경향신문 등)")

# ---------- 대전 하나 시티즌 (2020 기업구단 전환 이후) ----------
DAE = '대전 하나 시티즌'; Y0 = 2020
dm = [m for m in ALL.values() if int(m['season']) >= Y0 and DAE in (m['home_team'], m['away_team'])]
w = d = l = gf = ga = 0
for m in dm:
    h = m['home_team'] == DAE; a, b = (sc(m) if h else sc(m)[::-1]); gf += a; ga += b; w += a > b; d += a == b; l += a < b
last = max(int(m['season']) for m in dm)
basis = f"{Y0}~{last}시즌 K리그1·K리그2·플레이오프 기록 기준(2026시즌은 진행 중이면 해당 시점까지)"
add(f"2020년 기업구단으로 재창단한 대전 하나 시티즌은 이후 {len(dm)}경기에서 {w}승 {d}무 {l}패, {gf}득점 {ga}실점을 기록했습니다.", basis)
dapps = collections.defaultdict(collections.Counter); dg = collections.defaultdict(collections.Counter); da = collections.defaultdict(collections.Counter)
dn = {}
for e in EV_ALL:
    m = ALL[e['match_id']]
    if int(m['season']) < Y0 or e['team'] != DAE or e['player_id'] not in roster: continue
    k = pk(e['player_id']); dn[k] = pname(e['player_id'])
    for lg in ('전체', m['league']):
        if e['type'] in ('START', 'SUB_IN'): dapps[lg][(k, e['match_id'])] = 1
        if e['type'] == 'GOAL':
            dg[lg][k] += 1
            if e['related_player_id'] in roster:
                k2 = pk(e['related_player_id']); dn[k2] = pname(e['related_player_id']); da[lg][k2] += 1
dap = {lg: collections.Counter(k for (k, _mid) in c) for lg, c in dapps.items()}
def top1(c):
    (k, n), = c.most_common(1); return dn[k], n
for lg, label in (('전체', '2020년 재창단 이후'), ('K리그1', '2020년 재창단 이후 K리그1에서'), ('K리그2', '2020년 재창단 이후 K리그2에서')):
    a, b, c = top1(dap[lg]), top1(dg[lg]), top1(da[lg])
    add(f"{label} 대전 하나 시티즌의 최다 출장은 {a[0]}({a[1]}경기), 최다 득점은 {b[0]}({b[1]}골), 최다 도움은 {c[0]}({c[1]}개)입니다.", basis)
rk = dg['전체'].most_common(3)
add("2020년 이후 대전 하나 시티즌 득점 순위는 " + ", ".join(f"{dn[k]} {n}골" for k, n in rk) + "입니다.", basis)

# ---------- 출처를 확인한 외부 문구 ----------
EXTERNAL = [
    ("안주완(서울 이랜드, 2009년생)은 2026년 7월 24일 17세 3개월 10일로 K리그 통산 최연소 득점 기록을 세웠습니다. 종전 기록은 2024년 박승수의 17세 3개월 13일이었습니다.", "출처: 경향신문, 뉴시스"),
    ("2026년 9월 4일 안주완은 17세 4개월 21일의 나이로 K리그 최연소 멀티골 기록을 세웠습니다.", "출처: 스타뉴스, YTN"),
    ("2025년 9월 28일 제주 SK가 수원FC전에서 4명이 퇴장당한 것은 K리그 한 경기 최다 퇴장 기록입니다.", "출처: 뉴데일리, 경향신문"),
    ("K리그의 첫 경기는 1983년 5월 8일 동대문운동장에서 열린 할렐루야와 유공의 개막전이었습니다.", "출처: 위키백과 '대한민국의 축구 최상위리그 우승 구단'"),
    ("K리그 원년인 1983년에는 할렐루야, 유공, 포항제철, 대우, 국민은행의 5개 구단이 참가했고, 그중 프로는 2개 팀, 실업은 3개 팀이었습니다.", "출처: 위키백과 'K리그', 나무위키 'K리그/역사'"),
    ("이동국은 K리그 통산 228골로 역대 1위이고, 200골을 넣은 선수는 이동국이 유일합니다.", "2020년 은퇴 시점 기록 기준 · 출처: MK스포츠"),
    ("이동국은 K리그에서 MVP, 신인상, 득점왕, 도움왕을 모두 받은 그랜드슬램을 달성한 최초의 선수입니다.", "출처: MK스포츠"),
    ("K리그 통산 최다 출장 1·2위는 골키퍼 김병지(708경기)와 김영광(605경기)입니다.", "2024년 기록 정정 반영 기사 기준 · 출처: 문화일보"),
    ("김주성은 공격수·미드필더·수비수 세 포지션에서 모두 베스트일레븐에 뽑힌 K리그 최초의 선수입니다.", "출처: 골닷컴(K리그 명예의 전당 발표)"),
    ("데얀은 외국인 선수로는 처음으로 K리그 명예의 전당에 헌액됐습니다.", "출처: 골닷컴(제2회 K리그 명예의 전당)"),
    ("2023년 서울이 수원FC를 7-2로 이긴 경기는 양 팀 9골로, 당시 K리그 역대 한 경기 최다골 2위 기록이었습니다.", "2023년 8월 기준 · 출처: 골닷컴"),
    ("2020년 K리그는 코로나19의 영향을 받은 국가 중 가장 먼저 개막해 무관중으로 시작했습니다.", "출처: 골닷컴"),
    ("2024년 3월 연맹은 승강제 이전 최상위 리그 기록을 모두 K리그1로 표기하도록 기록 표기를 개편했습니다.", "출처: 엑스포츠뉴스"),
]
for t, s in EXTERNAL: add(t, s)

out = os.path.join(ROOT, 'trivia.js')
if '--print' in sys.argv:
    for i, x in enumerate(T, 1): print(f"{i:2d}. {x['t']}  [{x['s']}]")
else:
    open(out, 'w', encoding='utf-8').write(
        '// 자동 생성: python3 tools/make_trivia.py (직접 수정하지 마세요)\nwindow.TRIVIA = ' + json.dumps(T, ensure_ascii=False, indent=1) + ';\n')
    print(len(T), '개 →', out)
