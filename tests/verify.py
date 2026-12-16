"""Integration tests. All real pointer and keyboard events go to a new private Xvfb display."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import traceback
import urllib.error
import urllib.request
import wave

from opendive import benchmark, server, models


def verify_input():
    assert os.environ["OPEN_DIVE_TEST_DISPLAY"]==os.environ["DISPLAY"]
    import tkinter as tk
    from PIL import ImageGrab
    from opendive import overlay, native, control
    root=tk.Tk()
    root.geometry("800x600+0+0")
    entry=tk.Entry(root,font=("Sans",24))
    entry.place(x=100,y=100,width=400,height=80)
    root.update()
    root.focus_force()
    root.update()
    frame=ImageGrab.grab(xdisplay="")
    assert frame.size==(800,600)
    cancel=threading.Event()
    native.perform(dict(action="click",x=250,y=233),frame.size,cancel)
    root.update()
    assert entry==root.focus_get(), "Click did not target entry"
    native.perform(dict(action="type",text="Hello"),frame.size,cancel)
    root.update()
    assert entry.get()=="Hello", entry.get()
    native.perform(dict(action="key",key="backspace"),frame.size,cancel)
    root.update()
    assert entry.get()=="Hell",entry.get()
    cancel.set()
    native.perform(dict(action="type",text="ignored"),frame.size,cancel)
    root.update()
    assert entry.get()=="Hell"
    root.configure(bg="#333333")
    root.update()
    assert not control.unchanged(frame,ImageGrab.grab(xdisplay=""),dict(action="type"))
    root.destroy()
    from tests.display_check import check_panel, check_modes
    check_panel()
    check_modes()
    from opendive import desktop
    import time
    desktop.start("fixture","Circle Export",mode="ask",options={"remember":False})
    for _ in range(100):
        if desktop.status()["events"]:
            break
        time.sleep(.05)
    assert desktop.status()["events"][0].startswith("Review the task"), desktop.status()
    overlay.keyboard.Controller().tap(overlay.keyboard.Key.f6)
    for _ in range(100):
        if desktop.status()["mode"]=="review":
            break
        time.sleep(.05)
    handoff=desktop.status()
    assert handoff["mode"]=="review" and not handoff["done"] and handoff["ms"]==0, handoff
    assert "Review enabled" in handoff["events"][-1],handoff
    overlay.keyboard.Controller().tap(overlay.keyboard.Key.esc)
    for _ in range(100):
        if desktop.status()["done"]:
            break
        time.sleep(.05)
    assert desktop.status()["done"] and desktop.status()["events"]==handoff["events"], desktop.status()
    print("PASS native subprocess, F6 to Review and Escape before screen capture",flush=True)
    print("PASS Xvfb capture, click, type, key, cancel and changed-screen check",flush=True)


def isolated(binary):
    # The server itself never changes displays.
    with subprocess.Popen([binary, "-displayfd","1","-nolisten","tcp","-screen","0","800x600x24"],
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as xvfb:
        try:
            number=xvfb.stdout.readline().strip()
            assert number.isdigit() and xvfb.poll() is None
            env={**os.environ,"DISPLAY":":"+number,"OPEN_DIVE_TEST_DISPLAY":":"+number,"XAUTHORITY":"/dev/null"}
            subprocess.run([sys.executable,"-c","from tests.verify import verify_input; verify_input()"],
                           env=env,check=True,timeout=35)
        finally:
            xvfb.terminate()


def browser(url, output, writer_model=None):
    from playwright.sync_api import sync_playwright
    try:
        urllib.request.urlopen(urllib.request.Request(url+"/api/config",data=b"{}"))
        raise AssertionError("Token missing")
    except urllib.error.HTTPError as exc:
        assert exc.code==403
    with sync_playwright() as p:
        sample=Path("/usr/share/sounds/alsa/Front_Center.wav")
        options=["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"]
        if sample.exists():
            output.mkdir(exist_ok=True, parents=True)
            audio = output.absolute() / "sample.wav"
            with wave.open(str(sample)) as src, wave.open(str(audio), "wb") as dst:
                dst.setparams(src.getparams())
                dst.writeframes(src.readframes(src.getnframes()))
                dst.writeframes(bytes(src.getframerate() * src.getnchannels() * src.getsampwidth() * 2))
            options.append("--use-file-for-fake-audio-capture="+str(audio))
        chrome=p.chromium.launch(channel="chrome",headless=True,args=options)
        try:
            from tests.mac_ui import check_setup
            from tests.routine_ui import check_routines
            output.mkdir(exist_ok=True, parents=True)
            check_setup(chrome, url, output)
            from tests.setup_ui import check_local_setup
            check_local_setup(chrome,url,output)
            check_routines(chrome, url, output)
            page=chrome.new_page(viewport={"width":1440,"height":900})
            errors=[]
            page.on("pageerror",lambda err: errors.append(str(err)))
            page.set_default_timeout(20000)
            page.goto(url)
            page.wait_for_selector("#suggestions button")
            output.mkdir(exist_ok=True,parents=True)
            page.screenshot(path=str(output/"workspace.png"))
            if sample.exists() and (models.SPEECH/"model.safetensors").exists():
                page.locator("#mic").click()
                page.locator("#mic.recording").wait_for()
                page.wait_for_timeout(2700)
                page.locator("#mic").click()
                page.locator("#hint",has_text="Voice input").wait_for(timeout=60000)
                transcript=page.locator("#prompt").input_value()
                print("Voice sample transcript:",transcript,flush=True)
                assert "center" in transcript.lower() or "centre" in transcript.lower()
                page.locator("#prompt").fill("")
                page.locator("#model").click()
                page.locator("[data-select=rules]").click()
                page.locator("#live").click()
                page.locator("#listen").click()
                page.locator("#transcript").wait_for()
                page.locator(".bubble.user").first.wait_for(timeout=30000)
                page.locator("#live").click()
                assert page.locator("#transcript").is_hidden()
                assert "cent" in page.locator(".bubble.user").first.inner_text().lower()
                page.locator("#new").click()
                page.locator("#confirm").click()
                print("PASS live microphone, silence detection, final transcript and mic stop", flush=True)
            if server.native_available() and any(m["vision"] for m in server.registry.values()):
                page.locator("#mode").click()
                page.locator("#hostMode").click()
                page.locator("[value=auto]").check()
                assert "10" in page.locator("#modeHelp").inner_text()
                page.locator("[value=guide]").check()
                assert "F7" in page.locator("#modeHelp").inner_text()
                page.wait_for_timeout(450)
                page.screenshot(path=str(output/"guide.png"))
                page.locator("[value=ask]").check()
                page.route("**/api/desktop",lambda route:route.fulfill(json={}))
                page.route("**/api/status",lambda route:route.fulfill(json={"mode":"review","events":["Review enabled."],"done":False}))
                page.route("**/api/stop",lambda route:route.fulfill(json={}))
                page.locator("#prompt").fill("Point to Export")
                page.locator("#submit").click()
                page.wait_for_selector("#controlMode [value=review]:checked")
                assert page.locator("#annotationTools").is_hidden()
                page.locator("#submit").click()
                assert page.locator("#controlMode [value=ask]").is_checked()
                print("PASS browser shows the review handoff and restores Ask on stop",flush=True)
                page.locator("#mode").click()
                page.locator("#sandboxMode").click()
            page.set_viewport_size({"width":390,"height":844})
            page.screenshot(path=str(output/"mobile.png"),full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.set_viewport_size({"width":1280,"height":768})
            page.locator("nav a").nth(2).click()
            page.wait_for_selector(".score")
            page.locator("#capabilities").click()
            assert page.locator("#cap-group option").count()==11
            page.locator("#cap-group").select_option("7")
            assert page.locator("#cap-reference .cap-score").count()==5
            page.locator("#cap-reference summary").first.click()
            assert page.locator("#cap-reference details[open] .cap-row").count()==4
            page.screenshot(path=str(output/"capabilities.png"),full_page=True)
            page.locator("#back-suites").click()
            page.screenshot(path=str(output/"benchmarks.png"),full_page=True)
            from tests.endurance_ui import inspect_projects, inspect_screens
            inspect_projects(page)
            inspect_screens(page)
            print("PASS project history, marathon breakdown and screen run replay",flush=True)
            if page.locator('[data-suite=writer]').count():
                page.locator('[data-suite=writer]').click()
                assert page.locator(".writer-model").count() >= 1
                assert page.locator(".writer-model").first.locator(".writer-case").count() == 4
                page.screenshot(path=str(output/"writer.png"),full_page=True)
                if writer_model:
                    page.locator("#toggleAll").click()
                    page.locator(".choices input").evaluate_all(
                        "(inputs, model) => inputs.find(el => el.value===model).click()", writer_model)
                    page.locator("#run").click()
                    page.locator(".result-title h2", has_text="Last run").wait_for(timeout=300000)
                    assert page.locator(".writer-model").count() == 1
                    assert page.locator(".writer-case").count() == 4
                    with page.expect_download() as writer_download:
                        page.locator("#export").click()
                    report = json.loads(writer_download.value.path().read_text(encoding="utf-8"))
                    assert len(report["results"]) == 4 and not report["partial"]
                    page.locator("#view").select_option("reference")
                    assert page.locator(".writer-model").count() == 5
                    print("PASS real Writer tasks, model selection, reference switch and export", flush=True)
            page.locator('[data-suite=workflows]').click()
            page.locator('[data-detail]').first.click()
            assert page.locator(".case").count()==benchmark.SUITES["workflows"]
            page.locator(".case summary").last.click()
            assert page.locator(".case-body").last.get_by_text("Request 3",exact=False).count()==1
            page.locator("[data-dismiss]").click()
            page.locator('[data-suite=interactive]').click()
            page.locator('[data-detail="Qwen/Qwen3-VL-2B-Instruct"]').click()
            assert page.locator(".case").count()==benchmark.SUITES["interactive"]
            page.locator(".click-marker").first.wait_for()
            page.locator('button[title="Next step"]').first.click()
            page.locator('img[alt="Simulated screen before step 2"]').wait_for()
            page.screenshot(path=str(output/"replay.png"))
            page.locator("[data-dismiss]").click()
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=str(output/"mobile-benchmarks.png"),full_page=True)
            page.set_viewport_size({"width":1280,"height":768})
            page.locator('[data-suite=vision]').click()
            page.locator('[data-detail]').first.click()
            assert page.locator(".case").count()==benchmark.SUITES["vision"]
            page.locator("[data-dismiss]").click()
            page.locator("nav a").nth(1).click()
            page.wait_for_selector(".model-row")
            page.screenshot(path=str(output/"models.png"),full_page=True)
            page.locator("nav a").nth(0).click()
            page.locator("#model").click()
            page.locator('[data-select=rules]').click()
            page.locator("#prompt").fill("Create a folder named Atlas, then open Notes")
            page.locator("#submit").click()
            page.locator("#app-title",has_text="Notes").wait_for()
            page.locator("#undo").click()
            assert "Atlas" in page.locator("#window").inner_text()
            page.locator('[data-app=Tasks]').click()
            page.locator("#app-title",has_text="Tasks").wait_for()
            page.locator('#manual input').fill("Check report")
            page.locator('#manual button').click()
            page.locator('.items input').check()
            page.locator("#count",has_text="5 actions").wait_for()
            page.locator('#new').click()
            page.locator('#confirm').click()
            page.locator('#suggestions button').first.click()
            page.locator('#submit').click()
            page.locator('#pause').click()
            page.wait_for_timeout(850)
            assert page.locator('#count').inner_text()=='0 actions'
            page.keyboard.press('Escape')
            assert page.locator('#status').inner_text()=='Ready'
            page.locator('#mode').click()
            page.locator('#sandboxMode').click()
            print("PASS local API, responsive workspace, navigation, reference results, manual apps, pause and stop",flush=True)
            if page.locator("#model").is_visible():
                page.locator('#model').click()
                qwen=page.locator('[data-select="Qwen/Qwen3-1.7B"]')
                if qwen.count():
                    qwen.click()
                    page.locator('#prompt').fill("Create a folder called Expeditions")
                    page.locator('#submit').click()
                    page.wait_for_selector('#window:visible',timeout=90000)
                    assert 'Expeditions' in page.locator('#window').inner_text()
                    page.screenshot(path=str(output/"task.png"))
                    page.locator("nav a").nth(2).click()
                    page.locator('[data-suite=sandbox]').click()
                    for item in page.locator('.choices input').all():
                        if item.get_attribute('value')!='Qwen/Qwen3-1.7B':
                            item.uncheck()
                    page.locator('#run').click()
                    page.locator(".result-title h2",has_text="Last run").wait_for(timeout=90000)
                    score = page.locator('[data-detail]').first.inner_text()
                    page.locator('[data-suite=workflows]').click()
                    assert page.locator(".result-title h2").inner_text()=="Reference run"
                    page.locator('[data-suite=sandbox]').click()
                    assert page.locator(".result-title h2").inner_text()=="Last run"
                    with page.expect_download() as dl:
                        page.locator('#export').click()
                    exported=json.loads(Path(dl.value.path()).read_text())
                    assert len(exported["results"])==benchmark.SUITES["sandbox"]
                    passed = sum(row["passed"] for row in exported["results"])
                    assert passed > 0 and f'{passed} / {len(exported["results"])}' in score
                    assert len(exported["models"])==1
                    page.locator("#capabilities").click()
                    page.locator("#cap-model").select_option("Qwen/Qwen3-1.7B")
                    page.locator("#cap-run").click()
                    page.locator("#cap-progress",has_text="4 of 4 completed").wait_for(timeout=90000)
                    with page.expect_download() as cap_download:
                        page.locator("#cap-export").click()
                    comparison=json.loads(cap_download.value.path().read_text())
                    assert len(comparison["results"])==4
                    assert all(row["group"]=="Custom instructions" for row in comparison["results"])
                    print("PASS capability comparison with a real local model and JSON export",flush=True)
                    print("PASS real Qwen3 plan, browser benchmark, per-suite storage and export",flush=True)
                    from tests.endurance_ui import local_project
                    page.locator("#back-suites").click()
                    local_project(page)
                    print("PASS seeded project run, saved result and export",flush=True)
            assert not errors,errors
        except Exception:
            print("Browser errors:",errors,flush=True)
            page.screenshot(path=str(output/"failure.png"))
            raise
        finally:
            chrome.close()


def main():
    args=argparse.ArgumentParser()
    args.add_argument("--xvfb",help="Path to Xvfb for isolated desktop tests")
    args.add_argument("--output",type=Path,default=Path(".runs"))
    args.add_argument("--writer-model", help="Run four real Writer tasks with this installed vision model")
    args.add_argument("--serve",action="store_true",help="Keep serving after verification")
    flags=args.parse_args()
    failed=False
    if flags.xvfb:
        try:
            isolated(flags.xvfb)
        except Exception:
            traceback.print_exc()
            failed=True
    http=server.ThreadingHTTPServer(("127.0.0.1",8734 if flags.serve else 0),server.Handler)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    threading.Thread(target=models.release_idle,daemon=True).start()
    url="http://127.0.0.1:"+str(http.server_port)
    try:
        browser(url, flags.output, flags.writer_model)
    except Exception:
        traceback.print_exc()
        failed=True
    print("Verification failed" if failed else "All integration checks passed",flush=True)
    if flags.serve:
        print("Open Dive running on",url,flush=True)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            server.desktop.status(stop=True)
    http.shutdown()
    http.server_close()
    sys.exit(int(failed))


if __name__=="__main__":
    main()
