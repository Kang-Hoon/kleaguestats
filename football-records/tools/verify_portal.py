"""포털(portal.kleague.com) 선수 시즌 기록과 우리 데이터 대조. 사용: python3 tools/verify_portal.py portal_players.json

포털 값은 tools/probe(collector-kleague 브랜치) kleague-portal-players 워크플로로 수집. 골키퍼는 포털 표의 열 의미가 달라 제외, 2026 K리그1은 대전만 수집이라 제외."""
import os
import csv, json, sys, collections
D=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + os.sep
rd=lambda n: list(csv.DictReader(open(D+n,encoding='utf-8')))
roster={r['player_id']:r for r in rd('roster.csv')}
M={m['match_id']:m for m in rd('matches.csv')}
kid=lambda pid: roster[pid]['kleague_id'] if pid in roster else ''
apps=collections.defaultdict(set); G=collections.Counter(); A=collections.Counter()
for e in rd('events.csv'):
    m=M.get(e['match_id']); 
    if not m or m['league'] not in ('K리그1','K리그2','플레이오프'): continue
    k=(m['season'],m['league'])
    if e['type'] in ('START','SUB_IN'):
        q=kid(e['player_id']); 
        if q: apps[(q,)+k].add(e['match_id'])
    elif e['type']=='GOAL':
        q=kid(e['player_id'])
        if q: G[(q,)+k]+=1
        if e['related_player_id']:
            q2=kid(e['related_player_id'])
            if q2: A[(q2,)+k]+=1
mine=collections.defaultdict(lambda:[0,0,0])
for k,v in apps.items(): mine[k][0]=len(v)
for k,v in G.items(): mine[k][1]=v
for k,v in A.items(): mine[k][2]=v
P=json.load(open(sys.argv[1],encoding='utf-8'))
site=collections.defaultdict(lambda:[0,0,0]); have=set()
for q,p in P.items():
    if not p or 'error' in p: continue
    have.add(q)
    for s in p['seasons']:
        for c in ('K리그1','K리그2','플레이오프'):
            v=s[c]
            if any(x is not None for x in v):
                t=site[(q,str(s['season']),c)]
                for i in range(3): t[i]+=v[i] or 0
# 비교: 우리 데이터가 있는 (시즌,리그)만 + 사이트
seasons_have={(m['season'],m['league']) for m in M.values() if m['league'] in('K리그1','K리그2','플레이오프')}
diff=[];same=0
keys=set(mine)|{k for k in site if (k[1],k[2]) in seasons_have}
gk={q for q,p in P.items() if p and p['info'].get('포지션')=='GK'}
keys={k for k in keys if k[0] in have and k[0] not in gk and not (k[1]=='2026' and k[2]=='K리그1')}
for k in sorted(keys):
    a=mine.get(k,[0,0,0]); b=site.get(k,[0,0,0])
    if a==b: same+=1
    else: diff.append((k,a,b))
print('비교 행',len(keys),'일치',same,'불일치',len(diff))
cnt=collections.Counter()
for k,a,b in diff:
    cnt[('apps' if a[0]!=b[0] else '')+('G' if a[1]!=b[1] else '')+('A' if a[2]!=b[2] else '')]+=1
print(cnt)
json.dump([[list(k),a,b] for k,a,b in diff],open(os.path.join(D,'ref','portal_diff.json'),'w'),ensure_ascii=False)
