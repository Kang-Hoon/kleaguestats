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
    for y in range(1996,2027):
        L={"v_CURPAGENUM":"1","v_ROWCOUNTPERPAGE":"5000","v_ORDERBY":"","v_YEAR":str(y),"v_STYLE":"","v_MGC_IDX":"","v_AREACODE":"","v_SIGUNGU_CODE":"","v_ITEM_CD":"S","v_TITLE":"","v_TEAMID":"","v_USER_ID":""}
        try:
            d=json.loads(api("getMatchList.do",L)); ml=d.get("matchList") or []
            hit=[m for m in ml if any(k in (m.get("TITLE") or "") for k in ("코리아컵","FA컵","FA CUP","FA Cup"))]
            res[y]={"total":d.get("totalCount"),"got":len(ml),"hit":[{k:m[k] for k in ("IDX","TITLE","MA_MCH_DATE","MGC_NM","STYLE_NM")} for m in hit]}
            print(y,d.get("totalCount"),len(ml),[h["TITLE"] for h in res[y]["hit"]][:4],flush=True)
        except Exception as e: print(y,"err",repr(e)[:150])
    json.dump(res,open("raw/cup_by_year.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
