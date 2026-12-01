import json, os, time
from playwright.sync_api import sync_playwright
os.makedirs("raw", exist_ok=True); log=[]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={"width":1400,"height":900},locale="ko-KR"); pg=ctx.new_page()
    def onresp(r):
        try:
            body=r.text() if r.request.resource_type in ("xhr","fetch","document") else ""
        except Exception: body=""
        log.append({"u":r.url,"s":r.status,"t":r.request.resource_type,"m":r.request.method,"pd":(r.request.post_data or "")[:600],"len":len(body),"b":body[:1500]})
    pg.on("response",onresp)
    for name,u in [("home","https://www.joinkfa.com/"),("match","https://www.joinkfa.com/service/newWindow/main.jsp?accType=PAGELINK&formPath=MAT::MAT_10_002.xfdl")]:
        try: pg.goto(u,wait_until="networkidle",timeout=60000)
        except Exception as e: print(name,"goto",repr(e))
        time.sleep(8); pg.screenshot(path=f"raw/{name}.png"); open(f"raw/{name}.html","w",encoding="utf-8").write(pg.content())
        print(name,pg.url,len(pg.content()),flush=True)
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1); print(len(log))
