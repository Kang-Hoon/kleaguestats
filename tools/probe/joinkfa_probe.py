import json, os, re, time, urllib.request
os.makedirs("raw", exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 (compatible; football-records)"}
for f in ["MAT/MAT_04_01.xfdl.js","MAT/MAT_10_002.xfdl.js","MAT/MAT_10_003.xfdl.js","MAT/MAT_10_004.xfdl.js","frame/MAIN_Mat.xfdl.js"]:
    try:
        t=urllib.request.urlopen(urllib.request.Request("https://www.joinkfa.com/"+f,headers=UA),timeout=40).read().decode("utf-8","replace")
        open("raw/"+f.replace("/","_"),"w",encoding="utf-8").write(t)
        eps=sorted(set(re.findall(r"[\w/]*portal/[\w/]*\.do|[\w]+\.do",t))); print(f,len(t),eps,flush=True)
    except Exception as e: print(f,"err",repr(e)[:120])
