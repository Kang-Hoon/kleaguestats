"""포털 기록부 JSON(result0051RptData.do)을 로그인 없이 받을 수 있는지 확인 (1997년 한 경기와 목록)"""
import os, re, json, urllib.request, urllib.parse
B = 'https://portal.kleague.com'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; football-records-probe)', 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'}
def post(ep, **kw):
    try:
        with urllib.request.urlopen(urllib.request.Request(B + ep, data=urllib.parse.urlencode(kw).encode(), headers=UA), timeout=30) as r: return r.read().decode('utf-8', 'replace')
    except Exception as e: return 'ERR ' + repr(e)
os.makedirs('out', exist_ok=True); res = {}
res['meets'] = post('/data/matc/getGameNameInfoByMeetYearForSelectTagJson.do', meetYear='1997')
res['rpt'] = post('/common/result/result0051RptData.do', workingTag='L', iptMeetYear='1997', iptMeetName='97 라피도컵 프로축구대회', iptGameid='5', iptMeetSeq='1')[:1500]
res['rpt_len'] = len(post('/common/result/result0051RptData.do', workingTag='L', iptMeetYear='1997', iptMeetName='97 라피도컵 프로축구대회', iptGameid='5', iptMeetSeq='1'))
json.dump(res, open('out/rpt_probe.json', 'w', encoding='utf-8'), ensure_ascii=False)
print(res['meets'][:200]); print(res['rpt_len'], res['rpt'][:200])
