import re, time, urllib.request, json, os
UA={"User-Agent":"Mozilla/5.0 (compatible; football-records)","Accept-Language":"ko"}
B="https://www.kfa.or.kr"
U=["/competition/korea_cup.php","/competition/fa_cup.php","/competition/korea_cup.php?year=2024","/competition/fa_cup.php?year=2019",
   "/competition/korea_cup_2024.php","/competition/fa_cup_2019.php","/competition/korea_cup.php?act=round&year=2025",
   "/competition/k3_2026.php","/competition/korea_cup_schedule.php","/history/fa_cup.php","/archive/fa_cup.php"]
os.makedirs("raw",exist_ok=True); rep=[]
for i,u in enumerate(U):
    try:
        r=urllib.request.urlopen(urllib.request.Request(B+u,headers=UA),timeout=30); t=r.read().decode("utf-8","replace"); st=r.status
    except Exception as e: t="";st=repr(e)
    open(f"raw/p{i:02d}.html","w",encoding="utf-8").write(t)
    links=sorted(set(re.findall(r'href="([^"]*(?:cup|competition|round|year)[^"]*)"',t)))[:60]
    rep.append({"url":u,"status":str(st),"len":len(t),"links":links}); print(u,st,len(t),flush=True); time.sleep(0.5)
json.dump(rep,open("raw/report.json","w"),ensure_ascii=False,indent=1)
