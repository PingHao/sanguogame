#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
即時觀戰範例：開一個看得見的瀏覽器視窗，兩個簡易規則 Agent 分別操控魏、吳，
蜀留給你在視窗裡自己玩（或純觀戰）。預設全速連打；想逐月盯著看，
把 GATE_KEEP 改成 True，Agent 每個月會停下來等你在頁面點「▶ 進入下一月」。

用法：
    pip install playwright && playwright install chromium
    python3 examples/watch_agents.py

想逐月確認（每個月停下來等你點確認）：把下面 GATE_KEEP 改成 True。
想換劇本/相機勢力：改 START = (勢力, 劇本, 難度)。
"""
import json
import pathlib
import time

from playwright.sync_api import sync_playwright

GAME = pathlib.Path(__file__).resolve().parent.parent / "sangokushi_lite_zh.html"
START = (1, 0, "normal")   # 相機（人類）勢力=蜀, 劇本 0=190年
AGENT_FACTIONS = [0, 2]    # 魏、吳交給範例 Agent
GATE_KEEP = False          # False=全速連打（預設）；True=逐月等你確認


def js(page, expr):
    return page.evaluate(expr)


def decide(page, f):
    """簡易規則 Agent：讀 SGS.as(f).state()/actions()，回傳要執行的動作列表。"""
    state = js(page, f"SGS.as({f}).state()")
    actions = js(page, f"SGS.as({f}).actions()")
    cities = {c["id"]: c for c in state["cities"]}
    picks = []

    # 1) 外交收件箱：有人求停戰就答應（先活下去）
    for a in actions:
        if a["type"] == "dipReply" and a["accept"]:
            picks.append(a)

    # 2) 研發有空位就排（基礎研發優先）
    for a in actions:
        if a.get("cmd") in ("rd", "mod"):
            picks.append(a)
            break

    # 3) 每位待命武將挑一件事：興學 > 登用 > 內政（最弱的城優先補）
    acted = set()
    weak = sorted(
        (c for c in state["cities"] if c["o"] == f),
        key=lambda c: c["farm"] + c["com"],
    )
    weak_ids = {c["id"] for c in weak[:2]}
    for a in actions:
        if a.get("type") != "cmd" or a["officer"] in acted:
            continue
        cmd = a.get("cmd")
        if cmd == "school" or cmd == "recruit":
            picks.append(a); acted.add(a["officer"])
        elif cmd in ("farm", "com") and a["city"] in weak_ids:
            picks.append(a); acted.add(a["officer"])
        elif cmd == "draft" and cities[a["city"]]["troops"] < 1500:
            picks.append(a); acted.add(a["officer"])

    # 4) 有明顯兵力優勢就出征（我方城兵力 > 目標守軍 2.5 倍）
    for a in actions:
        if a.get("cmd") == "attack" and a["officer"] not in acted:
            src, tgt = cities[a["city"]], cities[a["target"]]
            if src["troops"] > tgt["troops"] * 2.5 and src["troops"] > 2500:
                picks.append(a); acted.add(a["officer"])
                break
    return picks


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # 看得見的視窗 = 即時觀戰
        page = browser.new_page()
        page.goto(GAME.as_uri())
        f0, sc, df = START
        js(page, f"SGS.start({f0}, {sc}, '{df}')")
        for f in AGENT_FACTIONS:
            js(page, f"SGS.claim({f})")
        if not GATE_KEEP:
            js(page, "SGS.gate(false)")
        print("視窗已開啟：魏、吳由 Agent 操控，蜀是你的。")
        if GATE_KEEP:
            print("逐月確認模式：每個月 Agent 下完令會停住——在頁面頂部點「▶ 進入下一月」繼續。")
        while True:
            if page.is_closed():
                break
            state = js(page, "SGS.state()")
            if state.get("over"):
                print("天下統一，觀戰結束。")
                break
            for f in AGENT_FACTIONS:
                for a in decide(page, f):
                    r = js(page, f"SGS.as({f}).act({json.dumps(a, ensure_ascii=False)})")
                    if not r.get("ok"):
                        print(f"  勢力{f} 動作被拒：{r.get('error')}")
            before = (state["year"], state["month"])
            js(page, "SGS.advance()")
            if GATE_KEEP:
                # 等你在視窗裡點確認（或按 Ctrl+C 結束）
                while not page.is_closed():
                    s = js(page, "SGS.state()")
                    if (s["year"], s["month"]) != before or s.get("over"):
                        break
                    time.sleep(0.5)
            else:
                time.sleep(1.0)
            s = js(page, "SGS.state()")
            score = "・".join(
                f"{x['n']} {x['cities']}城" for x in s["factions"])
            print(f"{s['year']}年{s['month']}月　{score}")
        browser.close()


if __name__ == "__main__":
    main()
