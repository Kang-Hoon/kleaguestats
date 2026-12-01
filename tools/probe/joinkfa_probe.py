import json, os, re, urllib.request
os.makedirs("raw", exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 (compatible; football-records)"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request("https://www.joinkfa.com"+u,headers=UA),timeout=40).read().decode("utf-8","replace")
t=get("/MAT/MAT_04_001.xfdl.js"); open("raw/MAT_04_001.xfdl.js","w",encoding="utf-8").write(t); print("04_001",len(t))
print(sorted(set(re.findall(r"gfn_getSvcUrl\(\"(\w+)\"\)",t))), sorted(set(re.findall(r"[\w/]+\.(?:jsp|do)",t)))[:30],flush=True)
for m in list(re.finditer(r"matchIdx|pSINGLE_IDX|singleIdx",t))[:6]: print(t[max(0,m.start()-200):m.start()+300].replace("\n"," ")); print("--")
a=get("/App_Desktop.xadl.js")
for k,u in re.findall(r'<Col id=\\"key\\">([^<]*)</Col><Col id=\\"url\\">([^<]*)</Col>',a): print("SVC",k,u)
