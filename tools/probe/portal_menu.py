"""portal.kleague.com 메뉴·경기기록 화면 구조 확인 (2013년 이전 경기별 기록이 있는지)"""
import os, re, json, urllib.request, urllib.parse
UA = {'User-Agent': 'Mozilla/5.0 (compatible; football-records-probe)', 'Accept-Language': 'ko'}
B = 'https://portal.kleague.com'
def get(u, data=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u if u.startswith('http') else B + u, data=data, headers=UA), timeout=30) as r: return r.read().decode('utf-8', 'replace')
    except Exception as e: return 'ERR ' + repr(e)
os.makedirs('out', exist_ok=True); res = {}
for p in ['/main.do', '/mainFrame.do']:
    open('out/' + p.strip('/').replace('/', '_') + '.html', 'w', encoding='utf-8').write(get(p))

for p in ['/', '/main/main.do', '/main.do', '/index.do', '/common/search/popUpPlayerDetail.do?playerDetailInfo=20060013']:
    h = get(p); res[p] = {'len': len(h), 'head': h[:300], 'links': sorted(set(re.findall(r'''(?:href|src|action)=["']([^"'#]+)["']''', h)))[:150], 'js': sorted(set(re.findall(r'''["'](/[A-Za-z0-9_/\-]+\.do)["']''', h)))[:150]}
    print(p, len(h), len(res[p]['links']), len(res[p]['js']))
# 메인 페이지가 불러오는 js 안의 .do 주소 수집
seen = {}
for p, v in list(res.items()):
    for l in v['links']:
        if l.endswith('.js') and 'jquery' not in l.lower() and l not in seen:
            seen[l] = sorted(set(re.findall(r'''["'](/[A-Za-z0-9_/\-]+\.do)["']''', get(l))))[:100]
res['_js'] = seen
json.dump(res, open('out/portal_menu.json', 'w', encoding='utf-8'), ensure_ascii=False)
