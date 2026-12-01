import json, os, time
from playwright.sync_api import sync_playwright
os.makedirs("raw", exist_ok=True); log=[]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={"width":1400,"height":900},locale="ko-KR"); pg=ctx.new_page()
    def onresp(r):
        if r.request.resource_type not in ("xhr","fetch"): return
        try: body=r.text()
        except Exception: body=""
        log.append({"u":r.url,"s":r.status,"pd":(r.request.post_data or "")[:1500],"len":len(body),"b":body[:4000]})
    pg.on("response",onresp)
    pg.goto("https://www.joinkfa.com/",wait_until="networkidle",timeout=60000); time.sleep(6)
    def shot(n): pg.screenshot(path=f"raw/{n}.png"); log.append({"mark":n})
    pg.mouse.click(285,490); time.sleep(1); pg.mouse.click(208,505); time.sleep(8); shot("d0")
    # 직접 API 호출: 2025 코리아컵
    H={"Content-Type":"application/json","Accept":"application/json"}
    body={"v_CURPAGENUM":"1","v_ROWCOUNTPERPAGE":"50","v_ORDERBY":"","v_YEAR":"2025","v_STYLE":"","v_MGC_IDX":"","v_AREACODE":"","v_SIGUNGU_CODE":"","v_ITEM_CD":"S","v_TITLE":"코리아컵","v_TEAMID":"","v_USER_ID":""}
    r=ctx.request.post("https://www.joinkfa.com/portal/mat/getMatchList.do",data=json.dumps(body),headers=H)
    t=r.text(); open("raw/api_list_2025.json","w",encoding="utf-8").write(t); print("api",r.status,len(t),t[:300])
    # UI: 검색창에 입력
    try:
        pg.mouse.click(700,253); pg.keyboard.type("코리아컵"); pg.keyboard.press("Enter"); time.sleep(5); shot("d1")
        pg.mouse.click(430,520); time.sleep(8); shot("d2")
    except Exception as e: print("ui",repr(e)[:200])
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
