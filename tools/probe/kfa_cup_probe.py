import re, time, urllib.request, json, os
UA={"User-Agent":"Mozilla/5.0 (compatible; football-records)","Accept-Language":"ko"}
B="https://www.kfa.or.kr"
U=["/archive/league.php?act=fa_cup&div=ZmFfY3Vw","/archive/league.php?act=korea_cup&div=a29yZWFfY3Vw","/competition/?act=fa"]
os.makedirs("raw",exist_ok=True); rep=[]
for i,u in enumerate(U):
    try:
        r=urllib.request.urlopen(urllib.request.Request(B+u,headers=UA),timeout=30); t=r.read().decode("utf-8","replace"); st=r.status
    except Exception as e: t="";st=repr(e)
    open(f"raw/p{i:02d}.html","w",encoding="utf-8").write(t)
    links=sorted(set(re.findall(r'href="([^"]*(?:cup|competition|round|year)[^"]*)"',t)))[:60]
    rep.append({"url":u,"status":str(st),"len":len(t),"links":links}); print(u,st,len(t),flush=True); time.sleep(0.5)
json.dump(rep,open("raw/report.json","w"),ensure_ascii=False,indent=1)
