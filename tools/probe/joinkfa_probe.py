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
    L={"v_CURPAGENUM":"1","v_ROWCOUNTPERPAGE":"100","v_ORDERBY":"","v_YEAR":"2025","v_STYLE":"","v_MGC_IDX":"","v_AREACODE":"","v_SIGUNGU_CODE":"","v_ITEM_CD":"S","v_TITLE":"코리아컵","v_TEAMID":"","v_USER_ID":""}
    t=api("getMatchList.do",L); open("raw/list2025.json","w",encoding="utf-8").write(t); print("list2025",t[:400])
    # 일정 및 결과 화면의 첫 경기 클릭 (2026 W코리아컵)
    pg.mouse.click(700,520); time.sleep(0)  # no-op safety
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
