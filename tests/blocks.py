import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from harness import serve, open_app
from playwright.sync_api import sync_playwright
problems = []
def check(c, m):
    print(("ok: " if c else "FAIL: ") + m)
    if not c: problems.append(m)
srv = serve()
with sync_playwright() as p:
    b, page, errors, log, db = open_app(p, "light")
    page.wait_for_timeout(1200)
    page.locator('[data-act="openset"]').first.tap(); page.wait_for_timeout(500)
    page.locator('[data-act="addblk"]').tap(); page.wait_for_timeout(500)
    check(page.locator(".srow.blk").count() == 1, "block added to the setlist")
    check(page.locator(".blkin").input_value() == "Prédika", "default label Prédika")
    # drag the block (last row) to after the first song
    s = page.context.new_cdp_session(page)
    T = lambda t, pts: s.send("Input.dispatchTouchEvent", {"type": t, "touchPoints": pts})
    g = page.locator(".srow.blk .grip").bounding_box(); x, y = g["x"] + g["width"] / 2, g["y"] + g["height"] / 2
    h = page.locator(".srow").first.bounding_box()["height"]
    T("touchStart", [{"x": x, "y": y}]); page.wait_for_timeout(320)
    for i in range(1, 11):
        page.wait_for_timeout(20); T("touchMove", [{"x": x, "y": y - (2 * h) * i / 10}])
    T("touchEnd", []); page.wait_for_timeout(800)
    kinds = page.evaluate("[...document.querySelectorAll('.srow')].map(r=>r.classList.contains('blk')?'B':'S').join('')")
    check(kinds == "SBSS", "block dragged between the songs (%s)" % kinds)
    page.fill(".blkin", "Igehirdetés"); page.locator(".blkin").press("Enter"); page.locator("#s-name").click(); page.wait_for_timeout(1800)
    d = db["setlists"]["l1"]["data"]
    blk = [x for x in d["songIds"] if x.startswith("blk-")]
    check(blk and d["blocks"][blk[0]]["label"] == "Igehirdetés" and d["songIds"].index(blk[0]) == 1, "label and position sync (%s)" % d.get("blocks"))
    page.screenshot(path=os.path.dirname(__file__) + "/shots/blocks-set.png")
    # tapping a song row still starts the right song
    page.locator('.srow:not(.blk) .sfront').nth(1).tap(); page.wait_for_timeout(1200)
    top = page.inner_text(".st-top")
    check("2/3" in top, "row after the block opens song 2 on stage (%s)" % top.replace("\n", " "))
    page.locator('.st-zone[data-act="prev"]').tap(); page.wait_for_timeout(900)
    pk = page.inner_text(".peek")
    check("igehirdetés után" in pk.lower(), "last song before the block says what comes after the break (%s)" % pk.replace("\n", " "))
    page.screenshot(path=os.path.dirname(__file__) + "/shots/blocks-stage.png")
    page.locator('.st-zone[data-act="next"]').tap(); page.wait_for_timeout(900)
    check("után" not in page.inner_text(".peek"), "other songs say Következő")
    page.locator('[data-act="exitstage"]').tap(); page.wait_for_timeout(600)
    # remove a song: the block survives
    page.locator('[data-act="picker"]').tap(); page.wait_for_timeout(300); page.fill("#pq", "agnus"); page.wait_for_timeout(300)
    page.locator('#pickList [data-act="pick"]').first.tap(); page.wait_for_timeout(300); page.go_back(); page.wait_for_timeout(1500)
    check(any(x.startswith("blk-") for x in db["setlists"]["l1"]["data"]["songIds"]), "toggling a song in the picker keeps the block")
    check(not errors, "no console errors %s" % errors)
    b.close()
srv.shutdown()
print("PROBLEMS:", json.dumps(problems, ensure_ascii=False))
