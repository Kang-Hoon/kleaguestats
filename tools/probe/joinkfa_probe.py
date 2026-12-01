import json, os, time
from playwright.sync_api import sync_playwright
os.makedirs("raw", exist_ok=True); log=[]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={"width":1400,"height":900},locale="ko-KR"); pg=ctx.new_page()
    def onresp(r):
        if r.request.resource_type not in ("xhr","fetch"): return
        try: body=r.text()
        except Exception: body=""
        log.append({"u":r.url,"s":r.status,"pd":(r.request.post_data or "")[:1500],"len":len(body),"b":body[:2500]})
    pg.on("response",onresp)
    pg.goto("https://www.joinkfa.com/",wait_until="networkidle",timeout=60000); time.sleep(6)
    def shot(n): pg.screenshot(path=f"raw/{n}.png"); log.append({"mark":n})
    shot("c0")
    pg.mouse.click(285,490); time.sleep(1)   # 팝업 닫기
    shot("c1")
    pg.mouse.click(208,505); time.sleep(8); shot("c2")   # 리그/대회 타일
    print(pg.inner_text("body")[:400].replace("\n"," | "))
    # 이후 화면 텍스트를 DOM에서 찾아 클릭 시도
    for label in ["코리아컵","일정 및 결과"]:
        try:
            el=pg.locator(f"text={label}").first; el.scroll_into_view_if_needed(timeout=3000); el.click(timeout=5000,force=True); time.sleep(6); shot("c_"+label[:2])
        except Exception as e: print(label,repr(e)[:150])
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
