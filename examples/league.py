#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
三國志 Lite — Agent 聯賽跑者（零依賴，Python 標準庫）

一條命令跑完整場多 Agent 對戰：自動啟動文字橋 + 靜態伺服器 + 無頭瀏覽器頁面，
三個勢力全由 Agent 認領（內建簡易策略：內政優先、兵力佔優才出征），
走 v30 協議（token 認領、ver 版本、batch 批量下令、ready 屏障推進），
打滿指定月數後以 SGS.score() 計分判定，結果累積進 league_table.json。

用法：
    python3 examples/league.py [--matches 3] [--months 24] [--scenario 0] [--port 8753]

需要一個 Chromium/Chrome 可執行檔：依序找 $CHROME、Playwright 快取、
google-chrome / chromium / macOS Chrome。頁面與橋都只在本機回環位址上。
"""
import argparse, json, os, shutil, subprocess, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "league_table.json")


def find_chrome():
    cands = [os.environ.get("CHROME"),
             os.path.expanduser("~/.cache/ms-playwright/chromium-1247/chrome-linux64/chrome"),
             shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"),
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def http(method, url, body=None, timeout=150, retries=3):
    """橋呼叫：503（頁面暫時未輪詢）/504（頁面忙碌）時退避重試——無頭頁面在弱 CPU 上偶爾慢半拍，不該整場作廢。"""
    import urllib.error
    last = None
    for attempt in range(retries + 1):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8")
                try:
                    return json.loads(raw)
                except Exception:
                    return {"text": raw}
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (503, 504) or attempt == retries:
                raise
        except Exception as e:
            last = e
            if attempt == retries:
                raise
        time.sleep(5 * (attempt + 1))
    raise last


class Match:
    def __init__(self, port, scenario, seed):
        self.base = f"http://127.0.0.1:{port}"
        self.scenario, self.seed = scenario, seed
        self.tokens = {}

    def cmd(self, body):
        return http("POST", self.base + "/cmd", body)

    def state(self, f):
        return http("GET", f"{self.base}/state?f={f}&format=json")

    def claim_all(self):
        for f in (0, 1, 2):
            r = self.cmd({"cmd": "claim", "f": f})
            if not r.get("ok"):
                raise RuntimeError(f"claim {f} failed: {r}")
            self.tokens[f] = r.get("token")

    def plan(self, f, st, actions):
        """簡易策略：每名閒置武將一令——佔優才出征，否則內政（缺金經商、缺糧屯田、餘者操練/徵兵）。"""
        cities = {c["id"]: c for c in st.get("cities", [])}
        by_officer = {}
        for a in actions:
            by_officer.setdefault(a.get("officer"), []).append(a)
        orders = []
        for officer, opts in by_officer.items():
            if officer is None:
                continue
            pick = None
            atk = [a for a in opts if a.get("cmd") == "attack" and a.get("treaty") == 0]
            for a in atk:
                mine = cities.get(a.get("city"), {}).get("troops", 0)
                theirs = cities.get(a.get("target"), {}).get("troops", 0)
                if mine > 1600 and mine > theirs * 1.6:
                    pick = a
                    break
            if pick is None:
                city = cities.get(opts[0].get("city"), {})
                want = "com" if city.get("gold", 0) < 250 else ("farm" if city.get("food", 0) < 900 else None)
                for cand in (want, "draft", "train", "patrol", "search"):
                    if cand is None:
                        continue
                    hit = [a for a in opts if a.get("cmd") == cand]
                    if hit:
                        pick = hit[0]
                        break
            if pick is not None:
                orders.append(pick)
        return orders

    def play(self, months):
        self.claim_all()
        for m in range(months):
            st0 = self.state(0)
            if st0.get("over"):
                break
            print(f"    月 {m + 1}/{months}", flush=True)
            for f in (0, 1, 2):
                st = self.state(f)
                if not st.get("started") or st.get("over"):
                    continue
                acts = http("GET", f"{self.base}/actions?f={f}").get("actions", [])
                orders = self.plan(f, st, acts)
                if orders:
                    try:
                        http("POST", f"{self.base}/act?f={f}",
                             {"type": "batch", "actions": orders, "ver": st.get("ver"), "token": self.tokens.get(f)})
                    except Exception as e:  # 批量逾時：以最新局勢重列一次（已行動的武將會自動消失）
                        print(f"    （{f} 號勢力批量下令逾時，以新局勢重試：{e}）", flush=True)
                        try:
                            st = self.state(f)
                            acts = http("GET", f"{self.base}/actions?f={f}").get("actions", [])
                            orders = self.plan(f, st, acts)
                            if orders:
                                http("POST", f"{self.base}/act?f={f}",
                                     {"type": "batch", "actions": orders, "ver": st.get("ver"), "token": self.tokens.get(f)})
                        except Exception as e2:
                            print(f"    （{f} 號勢力重試仍失敗，略過本月：{e2}）", flush=True)
            # v30 屏障：先送出 advance 請求，再全員 ready——最後一個 ready 觸發結算
            self.cmd({"cmd": "advance"})
            fired = False
            for f in (0, 1, 2):
                r = self.cmd({"cmd": "ready", "f": f, "token": self.tokens.get(f)})
                if r.get("fired"):
                    fired = True
            if not fired:  # 屏障逾時或單人局時 advance 已直接結算；再確認一次月份有前進
                time.sleep(0.3)
        scores = self.cmd({"cmd": "score"}).get("scores", [])
        record = self.cmd({"cmd": "record"}).get("record")
        st = self.state(0)
        rec_name = None
        if record:
            rec_dir = os.path.join(ROOT, "examples", "records")
            os.makedirs(rec_dir, exist_ok=True)
            rec_name = f"match_{self.seed}_{time.strftime('%Y%m%d%H%M')}.json"
            json.dump(record, open(os.path.join(rec_dir, rec_name), "w", encoding="utf-8"), ensure_ascii=False)
        return {"seed": self.seed, "scenario": self.scenario, "record": rec_name,
                "date": f"{st.get('year')}年{st.get('month')}月", "over": bool(st.get("over")),
                "winner": (scores[0]["n"] if scores else None), "scores": scores}


def run_match(idx, args, chrome):
    port, webport = args.port, args.port + 100
    bridge = subprocess.Popen([sys.executable, os.path.join(ROOT, "examples", "bridge.py")],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    server = subprocess.Popen([sys.executable, "-m", "http.server", str(webport), "--directory", ROOT],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    page = os.path.join(ROOT, "_league_page.html")
    chrome_log = open(os.path.join(ROOT, "_league_chrome.log"), "wb")
    prof = os.path.join(ROOT, f"_league_profile_{idx}")
    browser = None
    try:
        src = open(os.path.join(ROOT, "sangokushi_lite_zh.html"), encoding="utf-8").read()
        inj = ("<script>window.addEventListener('load',function(){setTimeout(function(){try{"
               f"document.getElementById('seedIn').value='L{idx}';"
               f"initGame(-1,{args.scenario},'normal');"
               f"SGS.bridge('http://127.0.0.1:{port}')"
               "}catch(e){document.title='ERR:'+e.message}},600)});</script></body>")
        open(page, "w", encoding="utf-8").write(src.replace("</body>", inj, 1))
        browser = subprocess.Popen([chrome, "--headless", "--no-sandbox",
                                    "--disable-dev-shm-usage", "--disable-extensions", "--mute-audio", "--no-first-run",
                                    "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                    f"--user-data-dir={prof}", "--window-size=1024,768",
                                    f"http://127.0.0.1:{webport}/_league_page.html"],
                                   stdout=chrome_log, stderr=chrome_log)
        match = Match(port, args.scenario, f"L{idx}")
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                if match.state(0).get("started"):
                    break
            except Exception:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("page did not come up in 60s")
        t0 = time.time()
        try:
            result = match.play(args.months)
        except Exception:
            rc = browser.poll()
            print(f"    （頁面程序狀態：{'已結束 rc=' + str(rc) if rc is not None else '仍在運行'}）", flush=True)
            try:
                chrome_log.flush()
                tail = open(os.path.join(ROOT, "_league_chrome.log"), encoding="utf-8", errors="replace").read()[-1500:]
                print("    --- chrome log tail ---\n" + tail, flush=True)
            except Exception:
                pass
            raise
        result["seconds"] = round(time.time() - t0, 1)
        return result
    finally:
        for p in (browser, bridge, server):
            if p:
                p.terminate()
        for p in (browser, bridge, server):
            if p:
                try:
                    p.wait(timeout=5)
                except Exception:
                    p.kill()
        if os.path.exists(page):
            os.remove(page)
        shutil.rmtree(prof, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--matches", type=int, default=3)
    ap.add_argument("--months", type=int, default=24)
    ap.add_argument("--scenario", type=int, default=0)
    ap.add_argument("--port", type=int, default=8753)
    args = ap.parse_args()
    chrome = find_chrome()
    if not chrome:
        print("找不到 Chrome/Chromium 可執行檔（可設環境變數 CHROME）")
        return 1
    table = []
    if os.path.exists(TABLE):
        try:
            table = json.load(open(TABLE, encoding="utf-8"))
        except Exception:
            table = []
    for i in range(1, args.matches + 1):
        print(f"— 第 {i} 場（劇本 {args.scenario}，{args.months} 個月，種子 L{i}）…", flush=True)
        r = run_match(i, args, chrome)
        table.append(r)
        line = "、".join(f"{s['n']} {s['score']}（{s['cities']}城）" for s in r["scores"])
        print(f"  結束於 {r['date']}，用時 {r['seconds']}s — {line} → 勝：{r['winner']}", flush=True)
    json.dump(table, open(TABLE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    wins = {}
    for r in table:
        if r.get("winner"):
            wins[r["winner"]] = wins.get(r["winner"], 0) + 1
    print("累積勝場：" + "、".join(f"{k} {v}" for k, v in sorted(wins.items(), key=lambda kv: -kv[1])))
    print(f"完整紀錄：{TABLE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
