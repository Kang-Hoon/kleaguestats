"""포털 기록부(result0051RptData.do) 수집. 사용: python3 portal_rpt_fetch.py 연도시작 연도끝 팀이름 출력파일
팀이름이 'ALL'이면 전 경기. 결과는 하나의 JSON 파일로 저장(호출 쪽에서 암호화)."""
import sys, re, json, time, urllib.request, urllib.parse
Y0, Y1, TEAM, OUT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
B = 'https://portal.kleague.com'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; football-records)', 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'}
def post(ep, **kw):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(B + ep, data=urllib.parse.urlencode(kw).encode(), headers=UA), timeout=40) as r: return r.read().decode('utf-8', 'replace')
        except Exception as e: err = repr(e); time.sleep(2 * (i + 1))
    return 'ERR ' + err
def opts(s):
    try: h = json.loads(s)['optionTag']
    except Exception: return []
    return re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)</option>', h)
res, log = [], []
for y in range(Y0, Y1 + 1):
    for ms, mname in opts(post('/data/matc/getGameNameInfoByMeetYearForSelectTagJson.do', meetYear=str(y))):
        rounds = opts(post('/data/matc/getRoundInfoByMeetYearSeqForSelectTagJson.do', meetYear=str(y), meetSeq=ms))
        n = 0
        for rid, _ in rounds:
            for gid, label in opts(post('/data/matc/getMatchInfoByRoundIdForSelectTagJson.do', meetYear=str(y), meetSeq=ms, roundId=rid)):
                if TEAM != 'ALL' and TEAM not in label.split('(')[0]: continue
                t = post('/common/result/result0051RptData.do', workingTag='L', iptMeetYear=str(y), iptMeetName=mname, iptGameid=gid, iptMeetSeq=ms)
                try: d = json.loads(t)
                except Exception: log.append([y, ms, rid, gid, label, 'bad']); continue
                res.append({'year': y, 'meetSeq': ms, 'meetName': mname, 'roundId': rid, 'gameId': gid, 'label': label, 'data': d}); n += 1
                time.sleep(0.15)
        print(y, ms, mname, rounds and len(rounds), n, flush=True)
json.dump({'matches': res, 'errors': log}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print('total', len(res), 'errors', len(log))
