import json, os, time
from playwright.sync_api import sync_playwright
os.makedirs("raw", exist_ok=True); log=[]; full={}
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={"width":1400,"height":900},locale="ko-KR"); pg=ctx.new_page()
    def onresp(r):
        try: body=r.text() if r.request.resource_type in ("xhr","fetch") else ""
        except Exception: body=""
        log.append({"u":r.url,"s":r.status,"m":r.request.method,"pd":(r.request.post_data or "")[:800],"len":len(body),"b":body[:3000]})
        if "commonDataList" in r.url or "menu" in r.url.lower(): full[r.url+str(len(full))]=body
    pg.on("response",onresp)
    pg.goto("https://www.joinkfa.com/",wait_until="networkidle",timeout=60000); time.sleep(6)
    try: pg.get_by_text("닫기",exact=True).first.click(timeout=3000)
    except Exception as e: print("close",repr(e))
    log.append({"mark":"click 리그/대회"})
    for step,label in enumerate(["리그/대회","일정 및 결과"]):
        try: pg.get_by_text(label,exact=True).first.click(timeout=8000)
        except Exception as e: print("click",label,repr(e))
        time.sleep(7); pg.screenshot(path=f"raw/s{step}.png"); open(f"raw/s{step}.txt","w",encoding="utf-8").write(pg.inner_text("body")); log.append({"mark":"after "+label})
        print(label, pg.url, pg.inner_text("body")[:600].replace("\n"," | "), flush=True)
    b.close()
json.dump(log,open("raw/net.json","w"),ensure_ascii=False,indent=1)
for i,(k,v) in enumerate(full.items()): open(f"raw/full{i}.txt","w",encoding="utf-8").write(k+"\n"+v)
