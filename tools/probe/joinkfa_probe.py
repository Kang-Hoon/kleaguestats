import json, os, time
from playwright.sync_api import sync_playwright
os.makedirs("raw", exist_ok=True); log=[]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={"width":1400,"height":900},locale="ko-KR"); pg=ctx.new_page()
    def onresp(r):
        if r.request.resource_type not in ("xhr","fetch"): return
        try: body=r.text()
        except Exception: body=""
        log.append({"u":r.url,"s":r.status,"pd":(r.request.post_data or "")[:1500],"len":len(body),"b":body[:12000]})
    pg.on("response",onresp)
    pg.goto("https://www.joinkfa.com/",wait_until="networkidle",timeout=60000); time.sleep(6)
    def shot(n): pg.screenshot(path=f"raw/{n}.png"); log.append({"mark":n})
    pg.mouse.click(285,490); time.sleep(1); pg.mouse.click(208,505); time.sleep(8)
    pg.mouse.click(700,253); pg.keyboard.type("코리아컵"); pg.keyboard.press("Enter"); time.sleep(5)
    pg.mouse.click(430,520); time.sleep(10); shot("e0")
    print([f.url for f in pg.frames])
    fr=[f for f in pg.frames if "matchSingle" in f.url]
    if fr:
        f=fr[0]; n=f.locator(".divCusCard").count(); print("cards",n)
        if n:
            log.append({"mark":"click card"}); f.locator(".divCusCard").first.click(timeout=8000,force=True); time.sleep(12); shot("e1")
            print("frames after",[x.url for x in pg.frames])
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
