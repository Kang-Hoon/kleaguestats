"""portal.kleague.com 선수 상세(시즌·팀·대회별 출장/득점/도움) 수집. 사용: python3 kleague_portal_players.py ids.txt out.json"""
import sys, re, json, time, urllib.request
from bs4 import BeautifulSoup
B = 'https://portal.kleague.com/common/search/popUpPlayerDetail.do?playerDetailInfo='
COMP = ['K리그1', 'K리그2', '플레이오프', '리그컵', '슈퍼컵']
def get(pid):
    err = ''
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(B + pid, headers={'User-Agent': 'Mozilla/5.0 (compatible; football-records)', 'Accept-Language': 'ko'}), timeout=30) as r: return r.read().decode('utf-8', 'replace')
        except Exception as e: err = repr(e); time.sleep(2 * (i + 1))
    raise RuntimeError(err)
def num(x): return None if x in ('-', '') else int(x)
def parse(h):
    s = BeautifulSoup(h, 'html.parser'); info = {}
    t0 = s.find('table')
    if not t0: return None
    cells = [c.get_text(' ', strip=True) for c in t0.find_all(['th', 'td'])]
    for i in range(0, len(cells) - 1):
        if cells[i] in ('이름', '영문명', '소속구단', '포지션', '배번', '국적', '생년월일'): info[cells[i]] = cells[i + 1]
    if '이름' not in info: return None
    seasons = []
    for t in s.find_all('table'):
        rows = [[c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'])] for tr in t.find_all('tr')]
        if rows and rows[0][:3] == ['시즌', '팀', '대회']:
            for r in rows[3:]:
                if len(r) == 20 and re.fullmatch(r'\d{4}', r[0]):
                    v = [num(x) for x in r[2:]]
                    seasons.append({'season': int(r[0]), 'team': r[1], **{c: v[i * 3:i * 3 + 3] for i, c in enumerate(COMP + ['통산'])}})
    return {'info': info, 'seasons': seasons}
ids = [x.strip() for x in open(sys.argv[1]) if x.strip()]; out = {}; empty = 0
for n, pid in enumerate(ids):
    try: p = parse(get(pid))
    except Exception as e: out[pid] = {'error': str(e)}; continue
    if p is None: empty += 1; out[pid] = None
    else: out[pid] = p
    if n % 100 == 0: print(n, pid, 'empty', empty, flush=True)
    time.sleep(0.25)
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
print('done', len(out), 'empty', empty)
