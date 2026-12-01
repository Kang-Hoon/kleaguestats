import json, os, re, urllib.request, urllib.parse
os.makedirs("raw", exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 (compatible; football-records)"}
def post(ep,body):
    r=urllib.request.Request("https://www.joinkfa.com/portal/mat/"+ep,data=json.dumps(body).encode(),headers={**UA,"Content-Type":"application/json"})
    return urllib.request.urlopen(r,timeout=40).read().decode("utf-8","replace")
L={"v_CURPAGENUM":"1","v_ROWCOUNTPERPAGE":"20","v_ORDERBY":"","v_YEAR":"2025","v_STYLE":"","v_MGC_IDX":"","v_AREACODE":"","v_SIGUNGU_CODE":"","v_ITEM_CD":"S","v_TITLE":"코리아컵","v_TEAMID":"","v_USER_ID":""}
d=json.loads(post("getMatchList.do",L)); print("list",d.get("totalCount"),flush=True)
mid=d["matchList"][0]["IDX"]; print("mid",mid)
s=json.loads(post("getMatchSingleList.do",{"v_CURPAGENUM":"1","v_ROWCOUNTPERPAGE":"1000","v_ORDERBY":"","v_MATCH_IDX":mid,"v_YEAR_MONTH":"2025-03","v_TEAMID":"","v_USER_ID":""}))
gid=s["singleList"][0]["IDX"]; print("game",gid)
for name,u in [("single_jsp",f"/service/match/matchSingle.jsp?matchIdx={mid}&mgctype=s"),("single_jsp2",f"/service/match/matchSingle.jsp?matchIdx={mid}&mgctype=s&matchSingleIdx={gid}")]:
    try:
        t=urllib.request.urlopen(urllib.request.Request("https://www.joinkfa.com"+u,headers=UA),timeout=40).read().decode("utf-8","replace")
        open(f"raw/{name}.html","w",encoding="utf-8").write(t)
        print(name,len(t),sorted(set(re.findall(r"[\w/\.]+\.(?:do|jsp)",t)))[:40],flush=True)
    except Exception as e: print(name,"err",repr(e)[:150])
json.dump({"mid":mid,"gid":gid},open("raw/ids.json","w"))
