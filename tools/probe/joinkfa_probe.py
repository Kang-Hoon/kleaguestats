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
    for y in (2026,2025,2024):
      for rows in ("20","100","1000"):
        for title in ("","코리아컵","하나은행"):
            L={"v_CURPAGENUM":"1","v_ROWCOUNTPERPAGE":rows,"v_ORDERBY":"","v_YEAR":str(y),"v_STYLE":"","v_MGC_IDX":"","v_AREACODE":"","v_SIGUNGU_CODE":"","v_ITEM_CD":"S","v_TITLE":title,"v_TEAMID":"","v_USER_ID":""}
            try:
                d=json.loads(api("getMatchList.do",L)); ml=d.get("matchList") or []
                print(y,rows,repr(title),d.get("totalCount"),len(ml),[m["TITLE"][:30] for m in ml[:2]],flush=True)
            except Exception as e: print(y,rows,title,"err",repr(e)[:120])
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
