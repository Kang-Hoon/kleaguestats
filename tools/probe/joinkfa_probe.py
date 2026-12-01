import json, os, re, urllib.request
os.makedirs("raw", exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 (compatible; football-records)"}
for f in ["lib/libCommon.xjs.js","lib/libApplication.xjs.js","lib/libLibrary.xjs.js","lib/libConstraint.xjs.js","App_Desktop.xadl.js","frame/frame_Work_New.xfdl.js"]:
    try:
        t=urllib.request.urlopen(urllib.request.Request("https://www.joinkfa.com/"+f,headers=UA),timeout=40).read().decode("utf-8","replace")
        open("raw/"+f.replace("/","_"),"w",encoding="utf-8").write(t)
        for m in re.finditer(r"matchSingle|matchResult|matchView|MAT_04",t): print(f,t[max(0,m.start()-150):m.start()+250].replace("\n"," "),flush=True); 
    except Exception as e: print(f,"err",repr(e)[:120])
