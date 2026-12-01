import json, os, time
from playwright.sync_api import sync_playwright
os.makedirs("raw", exist_ok=True); log=[]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={"width":1400,"height":900},locale="ko-KR"); pg=ctx.new_page()
    def onresp(r):
        if r.request.resource_type not in ("xhr","fetch"): return
        try: body=r.text()
        except Exception: body=""
        log.append({"u":r.url,"s":r.status,"pd":(r.request.post_data or "")[:1500],"len":len(body),"b":body[:6000]})
    pg.on("response",onresp)
    pg.goto("https://www.joinkfa.com/",wait_until="networkidle",timeout=60000); time.sleep(6)
    def shot(n): pg.screenshot(path=f"raw/{n}.png"); log.append({"mark":n})
    pg.mouse.click(285,490); time.sleep(1); pg.mouse.click(208,505); time.sleep(8)
    JS="""async (b)=>{const r=await fetch('/portal/mat/'+b.ep,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b.body)});return await r.text();}"""
    def api(ep,body): return pg.evaluate(JS,{"ep":ep,"body":body})
    res={}
    def L(y,title,page=1): return {"v_CURPAGENUM":str(page),"v_ROWCOUNTPERPAGE":"20","v_ORDERBY":"","v_YEAR":str(y),"v_STYLE":"","v_MGC_IDX":"","v_AREACODE":"","v_SIGUNGU_CODE":"","v_ITEM_CD":"S","v_TITLE":title,"v_TEAMID":"","v_USER_ID":""}
    for y in range(1990,2027):
        seen={}
        for t in ("코리아컵","FA컵","FA CUP","FA Cup","전국축구선수권"):
            try:
                d=json.loads(api("getMatchList.do",L(y,t)))
                for m in d.get("matchList") or []: seen[m["IDX"]]={k:m.get(k) for k in ("IDX","TITLE","MA_MCH_DATE","MGC_NM","STYLE_NM","PLAYING_AREA")}
            except Exception as e: print(y,t,"err",repr(e)[:100])
        res[y]=list(seen.values()); print(y,[(v["TITLE"][:28],v["MA_MCH_DATE"]) for v in seen.values()],flush=True)
    json.dump(res,open("raw/cup_by_year.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
    cup25=[v for v in res.get(2025,[]) if "하나은행 코리아컵"==v["TITLE"].replace("  "," ").strip()[5:] or "코리아컵" in v["TITLE"]]
    if cup25:
        mid=cup25[0]["IDX"]; out={}
        out["info"]=api("getMatchInfo.do",{"v_MATCH_IDX":mid}); out["teams"]=api("getApplyTeamList.do",{"v_MATCH_IDX":mid})
        for ym in ("2025-03","2025-04"):
            out["single_"+ym]=api("getMatchSingleList.do",{"v_CURPAGENUM":"1","v_ROWCOUNTPERPAGE":"1000","v_ORDERBY":"","v_MATCH_IDX":mid,"v_YEAR_MONTH":ym,"v_TEAMID":"","v_USER_ID":""})
        json.dump(out,open("raw/cup2025_sample.json","w",encoding="utf-8"),ensure_ascii=False,indent=1); print("sample saved", {k:len(v) for k,v in out.items()})
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
