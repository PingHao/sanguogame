# 三國志 Lite — Agent 接口（window.SGS）

讓外部 AI Agent 遊玩本遊戲的程式接口。多個 Agent 可以**同時接入、分別操控不同勢力**，人類可以在旁觀戰，並逐月確認推進速度。

## 核心概念

- **同一個頁面實例 = 一局遊戲。** 所有 Agent 必須共用同一個瀏覽器分頁（透過同一個 driver / CDP 連線呼叫 `window.SGS`）。另開視窗或分頁是另一局，狀態互不相通。
- **勢力編號**：`0` 魏、`1` 蜀、`2` 吳、`3` 自立勢力（遊戲中出現後才存在）。
- **操控模式**（`SGS.control()` 查看）：
  - `human` — 相機勢力（開局所選），由人類在畫面上操作；
  - `ai` — 內建 AI（預設的非人類勢力）；
  - `agent` — 被 `SGS.claim(f)` 認領的勢力，由外部 Agent 下令。
- **回合流程**：一個月內，各 Agent 透過 `act()` 自由下令（順序不限）；全部下完後呼叫 `SGS.advance()` 結算月份——`ai` 勢力由內建 AI 行動、`agent` 勢力只執行已下達的指令、`human` 勢力等待人類在畫面操作。
- **逐月確認（預設關閉，可選）**：預設 `advance()` 立即結算，Agent 全速連打。想逐月盯著看時，`SGS.gate(true)` 開啟閘門：此後 `advance()` 只送出請求並在頁面頂部彈出確認條，人類點「▶ 進入下一月」才結算，回傳 `{pending:true}` 表示正在等確認；`SGS.pending()` 查詢、`SGS.approve()` 代替點擊確認、`SGS.gate(false)` 隨時關閉（並釋放待確認的月份）。

## 純文字接入（推薦）：文字橋

Agent **不需要任何瀏覽器工具**。它只用 HTTP 讀純文字、回純文字；遊戲頁面（你觀戰的那個分頁）負責執行。

```bash
# 1) 啟動橋接器（零依賴，Python 標準庫）
python3 examples/bridge.py            # 監聽 127.0.0.1:8753

# 2) 在遊戲頁面主控台（F12）執行一次：
#    SGS.bridge('http://127.0.0.1:8753')

# 3) Agent 端就只是 curl：
curl 'http://127.0.0.1:8753/state?f=0'                  # 純文字局勢（魏視角）
curl 'http://127.0.0.1:8753/actions?f=0'                # 合法動作（JSON）
curl -X POST 'http://127.0.0.1:8753/act?f=0' -H 'Content-Type: application/json' \
     -d '{"type":"cmd","officer":0,"cmd":"farm"}'       # 下令 → 回 ok/戰報/新局勢文字
curl -X POST 'http://127.0.0.1:8753/cmd' -H 'Content-Type: application/json' \
     -d '{"cmd":"advance"}'                             # 進入下一月（立即結算）
curl -X POST 'http://127.0.0.1:8753/cmd' -H 'Content-Type: application/json' \
     -d '{"cmd":"claim","f":2}'                         # 認領勢力
```

`/state` 回傳的文字局勢長這樣（節錄）：

```
190年3月 春 晴｜視角：魏（agent）｜本月外交次數 2
勢力：魏 4城 兵12000 金3000 糧9000 學者0 基礎研發[0/0/0/0] (agent)｜蜀 …｜吳 …
【城池】
鄴(id0) 魏 兵3000 金800 糧4000 農60 商55 安80 氣70 騎 鄰[洛陽,許昌] 將[曹操,夏侯惇]
【你的武將】
曹操(id0) 於鄴 武70 智92 政85 忠100 特技:神算 待命
【外交】魏-蜀 好感40 戰爭｜…
【最近戰報】
…
```

原理：頁面連上橋之後每秒取一次令（state/actions/act/advance/approve/claim/release/start），執行完把結果回交橋，Agent 的 HTTP 請求隨即得到回應。橋本身不含遊戲邏輯。頁面沒連上時，橋會直接回 503 並附上連接指令，不會讓 Agent 空等。

## 快速開始（瀏覽器主控台）

```js
SGS.start(1, 0, 'normal');   // 以蜀為相機勢力開局（劇本 0=190年）
SGS.claim(0);                // 魏 → 交給 Agent A
SGS.claim(2);                // 吳 → 交給 Agent B
const wei = SGS.as(0);
wei.state();                 // 讀局勢
const acts = wei.actions();  // 本月全部合法動作（物件可直接傳回）
wei.act(acts.find(a => a.cmd === 'farm'));
SGS.advance();               // 請求進入下一月（預設等人類確認）
```

## API 一覽

| 呼叫 | 說明 |
|---|---|
| `SGS.help()` | 回傳接口說明文字 |
| `SGS.start(f, scenario, diff)` | 開新局；`f` 為相機（人類）勢力，`scenario` 0/1/2/3 = 190/200/208/211，`diff` `'easy'/'normal'/'hard'` |
| `SGS.claim(f)` / `SGS.release(f)` | 認領勢力給 Agent / 還給 AI（相機勢力還給人類） |
| `SGS.control()` | 回傳操控表，如 `{0:'agent',1:'human',2:'ai',3:'ai'}` |
| `SGS.state(f)` | 全局狀態（見下）；`f` 省略 = 相機勢力視角 |
| `SGS.as(f)` | 回傳勢力專屬介面 `{state(), actions(), act(a), inbox()}` |
| `SGS.actions(f)` | 該勢力本月全部合法動作 |
| `SGS.act(f, a)` | 以勢力 `f` 執行作 `a` |
| `SGS.advance()` | 結算一個月（立即執行；逐月確認閘門開啟時改為等人類確認） |
| `SGS.approve()` / `SGS.pending()` / `SGS.gate(on?)` | 確認推進 / 查詢待確認 / 開關閘門 |
| `SGS.raw()` / `SGS.load(json)` | 完整存檔快照 / 載入快照 |
| `SGS.demo.start()` / `SGS.demo.stop()` | 觀戰演示（內建 AI 對戰）開/關 |

### state() 回傳結構（節錄）

```jsonc
{
  "year": 190, "month": 3, "season": "春", "weather": "晴", "wind": 0,
  "over": false, "winner": null,
  "you": 0, "control": {"0":"agent","1":"human","2":"ai","3":"ai"}, "dipLeft": 2,
  "factions": [{"f":0,"n":"魏","cities":4,"troops":12000,"gold":3000,"food":9000,
                "scholars":0,"tech":[0,0,0,0],"modern":[],"lord":"曹操","control":"agent"}],
  "cities": [{"id":5,"n":"成都","o":1,"troops":3000,"gold":800,"food":4000,"farm":60,"com":55,
              "order":80,"mor":70,"unit":0,"terr":"平原","adj":[4,6,9],"besiegedBy":null,"officers":["劉備","關羽"]}],
  "officers": [{"i":6,"n":"關羽","f":1,"c":5,"war":97,"int":75,"pol":62,"loy":100,"tr":"萬人敵",
                "age":30,"amb":10,"xp":0,"item":"青龍偃月刀","status":"待命"}],
  "armies": [{"from":5,"to":6,"left":1,"n":3000,"f":1,"siege":false,"form":0}],
  "convoys": [], "diplomacy": [{"a":0,"b":1,"fav":40,"state":0,"stateName":"戰爭","months":0}],
  "research": {"basic":[],"modern":[]},
  "inbox": [{"id":1,"from":1,"kind":"truce","turn":12}],
  "pendingEvent": null, "quest": null,
  "log": ["最近 25 條戰報（純文字）"]
}
```

武將 `status` 可能值：`待命`、`已行動`、`移動中（…）`、`出征中`、`俘虜（被 X 扣押）`、`在野（已發現）`、`未現世`、`陣亡`。

### act() 與動作格式

`actions()` 回傳的每個物件都可以原樣傳給 `act()`（可先修改參數）。回傳：

- 成功受理：`{ok:true, messages:[本次新產生的戰報], state:{…}}`
- 拒絕：`{ok:false, error:"原因"}`

注意 `ok:true` 只表示指令已受理並按真人點按鈕的同一套規則執行；成敗（登用被拒、計略被識破等）看 `messages` 與 `state`。

| 動作 | 格式 | 說明 |
|---|---|---|
| 內政 | `{type:'cmd', officer, cmd:'farm'}` | `farm` 開墾 / `com` 商業 / `patrol` 巡查 / `train` 訓練 / `draft` 徵兵 / `search` 探索 / `reward` 賞賜 / `school` 興學（智≥75）/ `wind` 借東風 / `rain` 祈雨（智≥90） |
| 登用 | `{type:'cmd', officer, cmd:'recruit', officerTarget}` | 登用任何城中已發現的在野人才，對方會自行趕來 |
| 傳授 | `{type:'cmd', officer, cmd:'teach', officerTarget}` | 同城武將傳授經驗 |
| 研發 | `{type:'cmd', officer, cmd:'rd', track}` / `{cmd:'mod', node}` | 基礎研發 track 0–3（弓弩/騎兵/攻城/守城）；近代科技 node：`gun` 火藥、`cannon` 火炮、`repeater` 連發火銃、`rail` 鐵道、`tele` 電訊、`ironship` 鐵甲艦、`air` 飛行器、`tank` 裝甲戰車（需學者數與前置） |
| 移動 | `{type:'cmd', officer, cmd:'go', target}` | 武將移動到自城（按路程耗時） |
| 輸送 | `{type:'cmd', officer, cmd:'move', target, gold, food, troops}` | 向自城輸送物資/兵力 |
| 出征 | `{type:'cmd', officer, cmd:'attack', target, troops, unit, pre, mode, form, deps}` | `unit` 0 步/1 騎/2 弓/3 火器；`pre` 0 無/1 火攻/2 伏兵/3 決鬥；`mode` 0 野戰/1 圍城；`form` 0–5 陣型；`deps` 最多 2 名副將編號。攻擊停戰/同盟目標需加 `breakTreaty:true`（破約降好感） |
| 計略 | `{type:'cmd', officer, cmd:'rumor', target}` | `rumor` 流言 / `fire` 火計 / `defect` 策反 / `discord` 離間 / `bolt` 落雷 / `hex` 妖言（後二者需智≥88 或特定特技） |
| 俘虜 | `{type:'cmd', officer:俘虜編號, cmd:'cap', action:'rec'}` | `rec` 勸降 / `rel` 釋放 / `exe` 斬首 |
| 迎擊 | `{type:'cmd', officer, cmd:'sortie', city}` | 被圍城池出城迎擊圍軍 |
| 寶物 | `{type:'cmd', officer, cmd:'item', item:'寶物名'}` | 配戴；不帶 `item` 為卸下 |
| 外交 | `{type:'dip', faction, kind}` | `gift` 贈金 / `truce` 停戰 / `ally` 同盟 / `break` 破約 / `joint` 共同對敵；每勢力每月有獨立外交次數 |
| 回覆提議 | `{type:'dipReply', id, accept:true/false}` | 回覆 `inbox()` 中的提議（其他勢力向你提出停戰/結盟時入箱，不再擲骰決定） |
| 事件抉擇 | `{type:'event', choice}` | 僅相機（人類）勢力有隨機事件抉擇 |

## 即時觀戰

遊戲頁面本身就是即時畫面：Agent 的每個 `act()` 都會立刻重繪地圖與面板，戰報即時滾動，推進請求會彈出確認條。只要承載遊戲的瀏覽器是**看得見的視窗**（headed，不要用 headless），你就能全程旁觀、隨時點開任何城池武將查看，還能親自點「進入下一月」掌控節奏。repo 附了開箱即用的觀戰範例（內建兩個簡易規則 Agent 打魏、吳）：

```bash
pip install playwright && playwright install chromium
python3 examples/watch_agents.py
```

## 多 Agent 裁判（referee）範例（替代方案）

也可以由一個 driver 程序持有頁面、逐月向各 Agent 索取決策——但注意這只是「誰來開頁面」的選擇，Agent 本身仍然只需要文字（用上面的文字橋即可）；driver 直連頁面時才需要瀏覽器自動化：

```python
# pip install playwright && playwright install chromium
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    page = p.chromium.launch().new_page()
    page.goto('file:///path/to/sangokushi_lite_zh.html')
    page.evaluate("SGS.start(1, 0, 'normal'); SGS.claim(0); SGS.claim(2)")
    agents = {0: my_llm_agent, 2: my_rule_agent}   # 各自的決策函數
    while not page.evaluate("SGS.state().over"):
        for f, agent in agents.items():
            view = page.evaluate(f"SGS.as({f}).actions()")
            for action in agent.decide(page.evaluate(f"SGS.as({f}).state()"), view):
                page.evaluate(f"SGS.as({f}).act({action!r})".replace("'", '"'))
        page.evaluate("SGS.advance()")
```

若想邊看邊玩，改呼叫 `SGS.gate(true)`：每個月都會停下來等你在頁面點「進入下一月」，你也可以隨時點開城池、武將卡查看局勢。

## 限制與備註

- 隨機事件抉擇只屬於相機（人類）勢力；Agent 勢力的城市發生事件時自動按預設處理（與 AI 勢力相同）。
- Agent 勢力不會被內建 AI 代打：沒下達的指令就等於按兵不動，記得每個月都要給指令（或用 `release()` 還給 AI）。
- 觀戰演示（`SGS.demo`）與 Agent 接口互斥使用：演示中不要 claim/advance。
- 接口版本：`SGS.version`（目前 `'18'`）。
## 經濟戰（v21）

- 計略（type:'cmd'，需 officer + target 相鄰敵城）：`grain` 購糧（抽走敵城糧倉、半數運回；敵糧不足養兵時士氣跌、逃兵）、`coin` 偽幣（敵城 ecoC=3：三個月商業收入減半、民心緩降）、`block` 斷商（敵城 ecoB=2：兩個月無金收入）。成本 cost.grain/coin/block（預設 200/150/180）。同城已有同類效果時 doTarget 會在付款前拒絕。
- 外交（type:'dip'）：kind `embargo` 宣佈禁運（門檻：發動方經濟總量 ecoPower＝全城金＋糧/2＋商業×30，須 ≥ 對方 1.5 倍，SGS.state/text 的 factions 帶 `eco` 欄位；優勢跌破 1.2 倍時禁運每月自動瓦解；AI 經濟佔優時也會主動禁運。佔 1 次外交次數；對方全城商業收入 ×0.6、好感每月 -4，同盟不可禁運，停戰中禁運即破約）、`lift` 解除禁運（免費）、`appease` 送禮求和解除對方對你的禁運（gift×2 金 + 1 次外交次數）。AI 勢力每月可能自動送禮求和解除禁運。
- 狀態：存檔含 `EMB`（`'a>b':1`）；城池欄位 `ecoC`/`ecoB` 為剩餘月數。巡察（patrol）與委任內政有機率查緝清除 ecoC/ecoB。電腦 AI 會以 aiEco 使用三招（富裕、交戰、相鄰時）。

## 三大模式（v22）

每勢力同時專精一條立國之道，存於 `MODE[f]`（`mil|tech|eco`），SGS.state 的 factions 帶 `mode` 欄位、text 摘要顯示模式名。切換：`SGS.act(f, {type:'mode', mode:'tech'})`，冷卻 6 個月（`MODE_CD`），actions 列舉會在冷卻結束時給出可切換項。
- 軍事 mil：戰力 +6%、徵兵 -30%、訓練 +50%；金糧收入 -8%。
- 科技 tech：研發費用 -35%、時間 -1 月、興學 +2、改行科技時學者 +4（學者 <8 時）、戰鬥中研發效果 +1 級；無直接戰力/收入加成。
- 經濟 eco：金糧收入 +8%、經濟總量 +25%（禁運門檻與維持）、經濟戰計略 -30%；戰力 -5%。
平衡以 balance.js 混合輪換實驗（每局三勢力各執一模式、輪換分配抵消勢力強弱）調校，見 AGENT_NOTES v22。

## 劇本與地圖（v25）

- 劇本共 4 個：0=190 群雄割據、1=200 官渡、2=208 赤壁、3=211 潼關之戰。
- **每個劇本自帶地圖**：城池數量、位置、道路與武將初始佈局都由劇本決定。0/1/2 是經典 10 城地圖；3 是 12 城（多襄陽、壽春），武將佈局也不同（例：曹操駐長安、劉備在成都、周瑜已逝不登場、魯肅守柴桑）。
- **城池 id 是劇本相對的**：id 是該劇本城池清單的序號——經典劇本 id5=成都，211 的 id5=漢中。跨局不要沿用上一局的 id；每局先讀 `state()` / `text()` 對照城名。
- `state.cities` 的長度即本局城數；勝利條件是佔領全部城池（數量隨劇本而變）。`SGS.version` 與 state 的 `version` 欄位自 v25 起為 `'25'`。

## 立志模式（v26，太閣式個人養成）

- 主選單「🎴 立志模式」（`persSetup()`）選一名非君主武將扮演本人：世界照常由 AI 運轉（me=-1），主角每月可行動一次，完成出仕→立功→升官→自立的攀升線。
- `state.pers`：主角狀態 `{who, name, faction, rank, merit（功績）, fame（名聲）, gold（個人金）, skills{wu/zhi/zheng/bian:{lv,xp}}, bond{武將序號:親密}, acted, mission}`；非立志局為 `null`。
- `act({type:'pers', ...})`：`act:'train', skill:'wu'|'zhi'|'zheng'|'bian'` 修行；`act:'visit', officer, gift` 拜訪同城武將；`act:'move', city` 移動；`act:'serve'` 出仕（須身在該勢力城池）；`act:'resign'` 辭官；`act:'mgen'` 請領主命；`act:'mexec'` 執行主命（須抵達地點）；`act:'rise'` 自立（名聲≥50、3 位親密≥60 同城追隨者、軍資 300 金）；`act:'advance'` 結束本月（世界推進＋月俸/晉升/事件結算）。
- 自立成功後 `PERS` 結束：主角成為勢力 3 的君主、`me=3`、操控轉為 human，遊戲回到一般爭霸模式。
- 存檔含 `PERS`；讀檔校驗的城數改按劇本（12 城劇本的存檔可正常讀取）；`SGS.load` 接受 JSON 字串或物件（v26 修復了舊版雙重解析的問題）。

## 立志深化：結婚家庭與專屬劇情（v27）

- **結婚**：`act({type:'pers',act:'marry',lady:'蔡琰'})` 向當地名門之女求婚（`LADIES`：黃月英@荊州、蔡琰@長安、甄氏@鄴、孫尚香/步練師@建業、大喬/小喬@柴桑；各有 名聲門檻，成婚名聲+8 並彈《詩經·桃夭》典籍卡）；或 `act:'marry', officer:<貂蟬序號>`（名冊唯一的女性武將，須同城且親密≥85）。
- **家庭**：婚後每月有持家小事（進言加技能經驗/家計結餘/鄉里稱賢）；子女隨機出生（≤4 名），14 歲（168 月）成年後自動加入名冊成為武將（能力取父母均值±浮動，親密 85，歸主角當下勢力或在野）。`state.pers` 含 `spouse`（名）、`children`（人數）、`storiesDone`（已觸發劇情數）。
- **專屬劇情**：9 位名將有人生節點（趙雲長坂坡、呂布下邳、諸葛亮三顧、關羽掛印、司馬懿狼顧、周瑜反間、馬超潼關、姜維拜師、黃忠定軍山），條件（年份/勢力/所在城）滿足時於月結算觸發。人類玩家在彈窗抉擇；Agent 的 `advance` 自動選第一項。抉擇效果含檢定（武/智）與成敗兩段結果，並記入編年史「【某傳】」。

## 新職業與主遊戲深化（v28）

- **商人路線**：立志模式內建行商——`GOODS` 七種貨物（糧米/蜀錦/井鹽/戰馬/茶葉/青瓷/絲綢）各有產地，產地買價約 0.68 倍、越遠越貴（按地圖距離）。`act({type:'pers',act:'buy'|'sell',good:<序號>})` 買 5 件／賣出全部（不耗月行動，移動才耗）；貨艙 24 件；帶貨或護送途中可能遇賊（武力檢定）。累積獲利決定商號：行商→富商（500）→大賈（1500）→陶朱公（3000）。`state.pers` 含 `cargo`、`profit`。
- **護送主命**：主命新增 `escort` 型——先到目標武將所在城接人（執行一次，stage 0→1），護送者隨行移動，抵達目的城再執行一次結算（功績+65）。途中遇襲可能失敗。
- **結局評定**：`persEnding()` 依功績/名聲/官職/家資/家庭/劇情數評定一生（開國功臣/一代名將/富甲一方/國之棟樑/傳奇人物/兒孫滿堂/名震一方/安穩一生/平凡一生）；面板「功成身退」可主動結算，天下統一時自動彈出。
- **隨機命運**：選角畫面「🎲 隨機命運」抽一位偏弱小的武將開局。
- **武將列傳**：`openBio()`/`bioOf(i)`——全武將列傳頁：能力、特技、現況、心許關係、編年史中與他有關的記載（自動彙整）。
- **城池特產**：城池 `spec` 欄位（劇本可自訂，預設按城名）：蜀錦（成都，稅收+25%）、西涼馬（長安，徵兵+30%）、普洱茶（南中，稅收+15%）、青瓷（建業，稅收+20%）、鐵礦（漢中，徵兵+20%）、魚米（荊州/211 襄陽，糧產+25%）、書香（洛陽，每年學者+1）。城池面板可見。
- **君主性格**：`LORD_PERSO` 按君主名定性格（曹操進取寡外交、劉備仁厚好外交、孫權持平、呂布驍勇…），影響 AI 出兵門檻與停戰/結盟傾向；`persoOf(f)` 可查。

## 系統深化（v29）

- **補給線**：城池須經自家城池與都城（君主所在城）相連，否則「補給斷絕」：稅糧 ×0.85、士氣目標 -12、自該城出征耗糧 ×1.5。`SGS` 無新介面，屬世界規則；城池面板會標示 ⚠。
- **太守任命**：武將卡「🏯 任命太守」（或全域 `setGov(i)`）；太守須人在本城且屬本城勢力，其政績按 (政-60)/250 增減本城稅糧。AI 每月自動任命各城最佳人選（`aiGov`）。
- **會盟討伐**：某勢力兵力佔全圖 ≥45% 時，其餘勢力自動結盟共討（玩家在列時由盟友發結盟提議）；目標衰至 <30% 解散。狀態在全域 `COAL`。
- **世代交替**：立志主角引退時可傳位給已成年的子女（面板引退窗按鈕，或 `persSucceed(kidIdx)`）——新一代繼承 60% 家資、50% 名聲、60% 人脈，`PERS.gen` 遞增。
- **在野營生**：未出仕時可講學（智≥65）／行醫（智≥70 或知略 2 級）／遊俠行（武≥60），`act:'teach'|'heal'|'hero'`；次數記 `PERS.deeds`，各滿 25 次可得「一代宗師／杏林聖手／江湖大俠」評定。
- **成就**：10 項成就存於 localStorage（`sg_ach_v1`），主選單外由「🏆 成就」（`openAch()`）查看；含統一速度、弱者逆襲（≤2 城開局，`STARTC`）、仁君（不斬俘虜，`EXEC_N` 計數玩家斬首）、桃園結義、眾矢之的、薪火相傳等。
- **挑戰種子**：主選單種子欄（`#seedIn`）——同種子同開局（mulberry32 換入 `R`）；清空恢復隨機。
- **新劇本**：219 漢中之戰、234 五丈原、249 高平陵之變（`scenarios/sc219.js` 等）；劇本可用 `lords: ['司馬懿','諸葛亮','孫權']` 按名指定君主（晚期劇本必需）。234 勝率以 mul [2.0,0.65,1.25] 調至 38/35/28；249 因名冊晚期凋零（僅 8 名在世武將）AI 模擬完賽率偏低，屬設計取捨。
- **劇本編輯器**：「編輯」頁 🗺 劇本編輯器（`openEditor(baseIdx)`）——改城名/座標/地形/歸屬/特產、加城（選鄰城方位，自動連路）、道路與武將佈局（JSON）文本編輯；儲存進 localStorage 並加入劇本選單（`loadCustomScen` 於 menu 時載入），或匯出 `.js` 檔。改動佈局後背景自動改用程序繪圖。

## 多 Agent 協作（v30）

- **狀態版本 `ver`**：`SGS.state(f)` 回傳 `ver`（每次成功下令或推進月份 +1）。下令時帶上你讀到的 `ver`，若期間別人已行動，舊版本的指令會被拒絕（回傳 `{ok:false, stale:true, state}`）——重新讀取狀態再下令，避免基於過時局勢的誤判。
- **批量下令**：`SGS.act(f, {type:'batch', actions:[...]})`，一次提交同一勢力的多條指令（上限 60），版本只在入口檢查一次。
- **勢力郵箱**：`SGS.act(f, {type:'mail', to, text})` 給另一勢力留言（≤500 字，存於對方郵箱）；`SGS.mailbox(f)` 讀取並清空自己的郵箱。談判、警告、結盟提議都可走郵箱（正式條約仍走 `dip` 指令）。
- **事件流**：`SGS.feed(since)` 回傳自游標 `since` 以來的重要事件（攻陷、結盟、滅亡、典籍等），回傳值含新游標 `cursor`；輪詢它即可掌握全局動態，不必反覆讀全量狀態。
- **比分**：狀態含 `scores`（各勢力綜合分：城×100＋兵/10＋金/5＋糧/10＋將×15＋科技×40＋學者×10）；`SGS.score()` 直接取比分表。
- **回合屏障（ready barrier）**：當 ≥2 個存活勢力由 Agent 控制時，`SGS.advance()` 不會立即推進，而是登記「待推進」並回傳 `{pending:'barrier', waiting:[...]}`；每個 Agent 勢力用 `SGS.ready(f)` 表態，最後一個就緒時月份才真正推進。屏障有超時（預設 120 秒，超時自動推進並跳過未就緒者）；`SGS.barrier(sec)` 可調整（0＝無限等待）。只有一個 Agent 勢力時 advance 直接推進。
- **文字橋代幣**：經 bridge.py 認領勢力時，`/cmd claim` 會回傳該勢力的 `token`；之後該勢力的 `/act` 與敏感 `/cmd` 必須帶同一 token（請求體欄位或 `X-Agent-Token` 頭），防止多個 Agent 互相冒名。`/cmd release` 後代幣失效。
- **戰略筆記**：bridge.py 提供 `GET/POST /notes?f=<勢力>`，把該勢力的長期備忘（純文字）存在橋本地（`sg_notes.json`），跨月、跨場保留，供 Agent 自己做長期規劃；不進遊戲頁面。

## 對局錄影與復盤（v31）

- 每局自動全程記錄：開局種子/劇本、每條指令（含成敗）、每月結算快照（各方比分、每城歸屬與駐軍、當月事件流）。`SGS.record()` 回傳完整錄影（JSON）；經橋用 `/cmd {"cmd":"record"}` 取回。錄影同時存在頁面 localStorage `sg_last_record`。
- `examples/analyze.py <錄影.json>`：把錄影轉成文字復盤——每月比分、城池易主、熱點事件、各勢力指令統計與最終贏家，Agent 可直接讀取分析。
- `examples/league.py`：無頭聯賽跑者——自動開頁面、三方 Agent 按內建策略對局、逐月批量下令＋屏障推進，結束存錄影並更新 `examples/league_table.json` 勝場表。用法：`python3 examples/league.py --matches 2 --months 12 --scenario 0`。

## 無頭模式（v32）

- 頁面經 `SGS.bridge(...)` 連上文字橋時自動開啟 `AGENTMODE`：`draw()`/`show()` 的整圖重繪跳過（遊戲邏輯完全不變），對局速度大幅提升；一切需真人按確認框的抉擇（如單挑邀約）在無頭模式下自動取預設答案，頁面永遠不會卡在對話框上。`SGS.headless(false)` 可關閉、恢復觀戰畫面；`SGS.headless(true)` 手動開啟。

## 軍師（v36）

每勢力一位軍師（預設全勢力最高智者）。`SGS.advise()` 回傳 `{advisor:{name,int,trait}, global:[...], cities:[{city, suggestions:[...]}]}`——建議品質隨軍師智力變化，不保證最優（低智軍師可能給出餿主意，讀取方自行判斷）。任命：`SGS.act({type:'advisor', action:'appoint', officer:'諸葛亮'})`（以當前 actAs 勢力為準）。
