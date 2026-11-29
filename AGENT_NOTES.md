# AGENT NOTES — 三國志 Lite（单文件 HTML 策略游戏）
> 当前版本：v12.1（仓库内文件名为 `sangokushi_lite_zh.html`，无版本后缀）。界面语言为繁体中文，代码注释与本文为简体。接手前先读本文。

## 1. 项目概览
- 受光荣《三国志》系列启发的回合制战略游戏，**单个 HTML 文件**（HTML + CSS + 原生 JS，无依赖、无构建）。
- 目标：控制全部 10 座城池。3 个势力（0 魏 / 1 蜀 / 2 吴），玩家选 1 个，其余由 AI 控制。
- 1 次“结束回合”＝1 个月：玩家行动 → AI 行动 → 经济结算 → 下月。

## 2. 代码结构（script 内顺序）
1. `CFG`：全部可调数值（成本、经济、战斗、难度、地形、起始资源、事件率）。**新数值先放这里**，并同步到参数面板 `PS`。
2. 静态数据：`F` 势力、`CN` 城池、`E` 邻接、`SC` 剧本（含 `mul` 兵力/金倍率）、`ON` 内置武将、`BOND` 羁绊。`ROSTER` 是可被用户改写的名册（来自 `ON` 或 localStorage）。
3. 全局状态：`C` 城池、`O` 武将、`D` 外交、`lord`、`me`、`month/year`、`wind/weather`、`turn`、`dipLeft`、`quiet`、`autopilot`。
4. 工具：`offs`、`isLord`、`dip/setDip/favAdd`、`power`、`advm`、`bestUnit`、`lowerOrder`、`clamp`、`ask`。
5. 自检：`selfCheck(fix)`（返回问题列表，`fix=true` 时修复）、`openCheck()`。
6. 存档：`snapshot / restore / migrate`，3 个槽位、自动存档、撤销（`turnStart`）、导入导出。
7. 绘制：`draw()`（SVG 地图）、`show()`（右侧城池面板）。
8. 玩家指令：`cmd()` → 需目标时设 `pend` → `clickCity()` → `doTarget()`。
9. 战斗：`launch → battle`（战前计略、单挑、兵种/地形/天气修正、攻陷处理）、`kill`、`lordLost`、`factionFall`。
10. 内政/委任：`domestic()`（玩家委任与 AI 共用）、`delegRun`、`autoNow`。
11. 外交：玩家 `dipPanel/dipAct`；AI `aiDip/propose`。
12. AI：`aiTurn(f)`：求援防守 → 后方调兵 → 前线出征（估算胜算）→ 计略 → 内政。
13. 回合：`endTurn → runMonth → economy → monthly`；`autoplay()`（托管）。
14. 模拟与平衡：`sandbox(fn)`、`winRates(s,runs)`、`simulate()`、`autoBalance()`。
15. 编辑器：武将编辑、存档编辑、JSON 编辑、参数设定；`openHelp()` 说明。

## 3. 核心数据模型
- 城池 `C[i]`：`{id,n,x,y,terr,unit,o,gold,food,troops,farm,com,order,adj[],auto}`；`o`=所属 0/1/2；`unit` 0步1骑2弓；`auto`=委任内政。
- 武将 `O[i]`：`{n,war,int,pol,o,c,tr,loy,acted,found,dead}`
  - `o`：0/1/2 所属；**-1 在野；-2 阵亡**。`c`：所在城，阵亡为 -1。
  - `found`：在野武将是否被探索发现（未发现不能登用）。
  - 特技 `tr`：猛将/火攻/神算/仁德/水战/骑神/强弓。
- 外交 `D['a-b']`（a<b，用 `dk(a,b)`）：`{s:0交战/1停战/2同盟, fav:0-100, t:停战剩余月}`。读 `dip()`，写 `setDip/favAdd`。
- `lord[f]` = 君主在 `O` 中的**下标**；死亡由 `lordLost` 选政治最高者继任。
- 宝物 `TR`（v10）：`{宝物名:{h:持有者下标|-1, f:库存所属势力|-1, c:可探索的城, b:[实际写入的武/智/政加成]}}`；静态表 `TREASURES`。持有者用 `itemOf(下标)` 反查，加成已直接写入武将属性（上限 110），卸下/换装必须走 `takeItem/giveItem` 以免加成对不上。
- 诏令 `quest`（v10）：`{kind:'cap'|'cities'|'troops'|'officers'|'ally', target?, need?, dl:截止 turn, reward, txt}` 或 null；仅玩家有，`monthly()` 扫描判定。

## 4. 一个月的流程
玩家行动（每武将每月 1 次，`acted`）→ `endTurn`：确认未行动武将 → 委任城 `delegRun` → `runMonth`：各 AI `aiDip + aiTurn` → `economy`（7月金、10月粮、军粮、民心、民变）→ 重置 `acted` → `monthly`（月份+1、天气、忠诚、停战倒计时、历史/随机事件）→ 摘要弹窗、写 `turnStart`、自动存档。

## 5. 关键规则
- 战斗：兵种相克（步>弓、骑>步、弓>骑，×1.25/×0.85），`CFG.terr` 地形守城倍率，雨天削弱骑兵与火计，东风强化火计。战前计略：0无/1火计/2伏兵/3激将（逼单挑）。单挑胜方全军加成，败方可能战死（君主不会死于单挑）。
- 条约：停战/同盟期间不能进攻或用计；玩家进攻需确认破约（好感大降）。仅剩 2 势力时条约自动失效。
- AI：难度见 `CFG.diff`（收入倍率、出征胜算门槛、积极度）。会求援、调兵、选克制兵种、对共同敌人提议同盟、可能背盟。
- 君主被俘/战死 → 继任 + 全军忠诚/民心下降。势力无城即灭亡，武将变在野。
- 忠诚：玩家武将缓慢下降，<30 可能出走；可“赏赐”。AI 武将自动回升。
- 登用：同城已发现的在野武将，花 `cost.recruit`，成功率 `0.3 + 政治/150 − 对方忠诚/250`（仁德+0.15，吕布−0.2）；多人时会让玩家选。
- 托管：`autoplay()` 临时设 `autopilot=true`，对玩家势力调用 `aiDip/aiTurn`，并跳过所有 confirm（单挑、结盟提议）。

## 6. 不变量 / 坑（必读）
- **逻辑层禁止直接 `alert/confirm/prompt`**，用 `ask(fn, 默认值)`；`quiet=true` 时返回默认值。模拟（`sandbox`）依赖这一点。
- **`quiet=true` 时 `log/draw/show/sfx/autoSave` 必须短路**；新增 UI 副作用要检查。用 `sandbox(fn)` 跑模拟（带 try/finally 恢复状态）。
- 改动武将/城池所属后调用 `fixOfficers()` 与 `ensureLords()`；批量改动后可调 `selfCheck(true)`。
- 阵亡一律用 `kill(x)`（会处理君主），别手改 `dead`。
- **武将下标稳定**（`lord`、`BOND`、`ROSTER` 都按下标），不要 splice 删除，用 `dead` 标记。
- 外交 key 必须用 `dk(a,b)`；`D` 可能没有该 key，读用 `dip()`。
- 数值可能是小数，显示用 `|0`/`Math.round`；民心用 `lowerOrder()` 扣减以免为负。
- 存档带版本号 `v`：改结构要升版并在 `migrate` 补默认值；`restore()` 会先校验再 `selfCheck(true)`，坏数据应抛错而不是半载入。
- 战败时守军兵力：`Math.max(Math.min(原兵力,100), 剩余)`，不要无条件抬到 100。
- 日志 `log(html, rel, warn)`：`rel`=与玩家有关（战报筛选用）、`warn`=红底提醒；日志超 500 行会截断到 400。电脑战斗音效仅在与玩家有关时播放（`inv`）。
- localStorage 键：`sgs_slot_1..3`、`sangokushi_lite_auto`、`sangokushi_lite_autoflag`、`sgs_cfg`（参数）、`sgs_roster`（名册）。
- 参数面板：`setP` 会把值限制为 ≥0（倍率 ≥0.1）；`CFG0/MUL0` 保存默认值用于还原。

## 7. 如何测试（无需浏览器）
1. 抽出 `<script>` 内容，用 Node `eval`，stub：`document.getElementById`（带 `innerHTML/value/classList`）、`querySelectorAll/querySelector`、`localStorage`、`alert/confirm/prompt`、`URL`。
2. **随机玩家 fuzz**：循环 `start(f)` → 随机 `cmd()` + `clickCity()` → `endTurn()`/`autoplay()`，每月调用 `selfCheck(false)` 并断言无问题；周期性 `restore(snapshot())`。v9 通过 45 局 + 30 局纯 AI（0 错误、0 不一致）。
3. **编辑器测试**：把 `#mbox` 的 `innerHTML` 里的 input/select 解析成假元素，验证“原样套用不改变状态”与“修改后生效”。
4. **平衡**：`winRates(s,runs)`；用 `autoBalance(s)` 或网格搜索调 `SC[s].mul`。

## 8. 平衡现状（150 场 AI 对战，普通难度，胜率 魏/蜀/吴；v12.1 调倍率后，两轮独立测量）
- 调整前（旧倍率）：190年 33/47/20；200年 65/21/14；208年 53/42/5。
- 调整后：190年（mul 1.1/.85/1.2）39/33/29 与 39/31/29；200年（mul .9/1.3/1.4）45/33/22 与 47/31/23；208年（mul 1/1.5/2）53/33/15。
- 目标：190 年≈各 1/3；200/208 年魏≈50%、蜀吴各≈25%。三剧本已大幅接近；208 年吴仍偏弱（~15%）——倍率已达 2.0 上限，属结构性（地理/武将池），再往上需改规则而非倍率。
- 注意 AI 对 AI 的结果不等于真人体验。测量脚本：`~/workspace/sanguogame-test/balance.js`（支持倍率覆写参数）。

## 9. 更新日志

### v12.1（当前）
主题：全面审查修复（逐行读完全部代码 + 扩展压力测试）。
- 🐛 **季节索引差一（真 bug）**：`draw()` 三处误用 `SEASON[month]`（数组为 0 起、应 `month-1`）——12 月日期栏会显示「（undefined）」、无雪景，其余月份季节整体提前一个月。已修复，harness 新增 16 项断言（12 个月日期栏无 undefined、正月/12 月为冬、7 月为夏、12 月地图有雪），截图复核通过。
- 🎬 过场图片加 `onerror` 兜底：图片缺失（HTML 与 `img/` 分离）时移除 img 元素，只剩黑底金字，不出现破图。
- ⚔ 终局外交失效不再静默：只剩两强时若玩家有停战/同盟被废，战报会明确提示（仅首次）。
- 🖼 事件图片压缩：1600px 宽、质量 76——赤壁 637→238KB、官渡 827→288KB（总计 1.46MB→526KB），全屏显示无可见损失。
- ⚖ 平衡回调（150 场标准、两轮独立测量，见 §8）：190 倍率 1.1/.9/1.1→1.1/.85/1.2；200 倍率 1.1/1.3/1.3→.9/1.3/1.4；208 倍率 1.1/1.6/1.9→1/1.5/2。
**验证**（2026-11-27）：harness 单元检查 42 项全过；随机玩家 45 局 + 纯 AI 30 局 0 错误；种子扫掠 0–399 无复现。

### v12
主题：历史事件电影化过场（图片放在仓库 `img/` 目录，相对路径引用；HTML 不再是纯单文件——离线打开时需连同 `img/` 文件夹一起，否则过场只剩黑底金字，仍可玩）。
- 🎬 `cine(src,标题,副题)`：全屏过场层 `#cine`（z-index 20）——图片淡入 + Ken Burns 缓推镜（6.2s CSS 动画）、金字大标题与副题依序浮现、14 颗余烬粒子上升、点击任意处跳过，6.3s 自动关闭。`quiet`/`autopilot`/观战时不触发。
- 挂点（`monthly()` 内既有史实事件）：200年10月官渡之战 → `img/event_guandu.jpg`（乌巢焚粮）；208年11月赤壁之战 → `img/event_chibi.jpg`（东风火攻）。两事件同时写入史册。图片为 AI 生成的中国风历史插画（无文字），`start()` 时预加载。
**验证**（2026-11-27）：harness 单元检查扩至 26 项（新增 cine 渲染、官渡/赤壁事件触发过场与史册断言）全过；随机玩家 45 局 + 纯 AI 30 局 0 错误；无头 Chromium 冻结帧截图确认版式（全屏图 + 金字标题 + 副题 + 余烬）。

### v11
主题：沉浸感（只动呈现层与文案，不动规则；台词选择用 `linePick` 按 turn/姓名确定性取句，不消耗随机数、不影响模拟）。
- 📖 剧本序章：`start()` 按剧本显示 `PRO[s]` 演义风序章弹窗（⚔ 開戰关闭）；开局同时往史册写入第一条。
- 📜 编年史（史册）：全局 `chron=[{y,m,t}]`（上限 300），记录攻陷城池、名将阵亡（含遗言）、君主更替、势力灭亡、宝物现世、诏令达成、统一/覆灭。系统栏「📖 史冊」按钮 `openChron()` 按年分组查看。存档升 v4（`chron` 入存档；`migrate` v3→v4 补 `[]`）。
- 💬 武将之言：`DEATH`（18 位名将临终言）、`DUELW`/`DUELG`（单挑胜者言）、`JOINF`/`JOING`（登用/策反成功时来投者言）。挂点：`kill()`、`battle()` 单挑段、登用与策反成功分支。
- 🎬 戏剧横幅：`banner(主,副)` 全屏金字浮现（2.6s 淡出，不拦截点击）；触发：与玩家有关的攻陷/陷落、单挑胜负、任一势力灭亡。`quiet`/`autopilot`/观战（me<0）时不触发。
- 🗺 季节与天气：`draw()` 按月份设地图渐变（春/夏/秋/冬四套 `SEAGRAD`），日期栏显示季节；雨天叠加 `.rain` 雨线动画，冬季叠加 `.snow` 飘雪。武将卡加姓氏徽章 `.med`（势力色圆牌）。
**验证**（2026-11-27）：harness 单元检查扩至 20 项（史册种子/序章弹窗/史册渲染/存档往返/v3 迁移）全过；随机玩家 45 局 + 纯 AI 30 局 0 错误；400 种子扫掠无复现。

### v10
主题：增加可玩性——目标感、收集感、随机惊喜。
**新增功能**
- 🏺 宝物系统：`TREASURES` 共 12 件（名称/武智政加成/所在城/标志性主人）。关羽·青龙偃月刀、吕布·方天画戟、曹操·倚天剑、诸葛亮·遁甲天书、周瑜·孙子兵法开局自带；其余 7 件藏于各城，玩家用「探索」寻得（概率 `CFG.treasureChance` + 智/300，与人才探索互斥、先宝物后人才）。状态存全局 `TR`：`{宝物名:{h:持有者下标|-1, f:所属势力|-1（库存）, c:可探索城, b:[实际加成]}}`。武将卡「寶物」按钮配戴/卸下/换装（不耗行动）。加成直接写入武/智/政并记在 `b`，卸下按 `b` 扣回；属性上限放宽为 110（`selfCheck` 同步）。武将阵亡由 `kill()` 调 `dropItem()` 掉落在阵亡城（f=-1 可再探索）；策反/登用/出走/势力灭亡时 `syncItem()` 同步库存归属。AI 不主动找宝物/配戴，但自带宝物生效。
- 📜 朝廷诏令（任务）：全局 `quest`，开局由 `start()` 调 `newQuest()` 生成，之后每年 1 月/7 月在 `monthly()` 补发。类型：攻下指定城（6 月/600 金）、城数+1（12 月/500）、总兵力达标（12 月/400）、武将数+1（6 月/300）、与某势力结盟（9 月/400）。`questDone()` 每月状态扫描判定；达成赏金送君主所在城，逾期无惩罚。顶栏日期行显示当前诏令与剩余月数。仅玩家（`me>=0 && !quiet` 时运行，模拟不受影响）。
- 🎲 随机事件扩充：原 5 种外新增旱灾（粮×0.75）、工匠（农/商+4）、流民（兵+300、粮-300）、异宝（公布一件未现世宝物的所在城）。
**存档**：版本升至 v3，`snapshot` 增 `TR`、`quest`；`migrate` 处理 v2→v3（TR/quest 置 null，`restore` 时以 `freshTR()` 补默认——旧存档无已配戴宝物，标志性宝物回到各自所在城可探索）。
**界面（v10.1）**：CSS 全面翻新（金色主题、卡片式武将栏、圆角按钮、弹窗模糊背景、手机版大按钮与吸顶顶栏）；`draw()` 地图加地形色晕、双层道路、城池双环节点与描边文字。仅视觉层，不动逻辑与存档。
**小硬化**：`cmd()` 入口加 `o.o!==me` 守卫（原本靠 UI 只显示自家武将卡来保证；fuzz 曾在托管后以过期名单对已投敌武将下令而触发自检报警——真实 UI 无法触发，但守卫成本为零）。
**验证**（2026-11-27，用户许可后运行）：Node fuzz harness（`~/workspace/sanguogame-test/harness.js`，按第 7 节 stub 方案）全过——v10 单元检查 15 项（自带宝物/110 上限/换装还原/存档往返/v2 迁移/迁移后自检）0 错误；随机玩家 45 局、纯 AI 30 局，每月 `selfCheck(false)` + 周期性存档往返，0 错误 0 不一致。`winRates` 各 50 场（含宝物）：190 年 34/50/16、200 年 68/12/20、208 年 46/38/16（全场次均完全统一）。与 v9（150 场）相比：190 年蜀略强（关羽/诸葛亮双宝物）、208 年吴略有起色但仍最弱；样本较小，精确平衡仍以 150 场为准。

### v9
**Bug 修复**
1. 进攻失败时，兵力不足 100 的守军被无条件补到 100（凭空增兵）→ 改为 `max(min(原兵力,100), 剩余)`。
2. `simulate()` 中途出错会让 `quiet` 一直为 true，界面不再刷新 → 新增 `sandbox()`，用 try/finally 恢复，并在结束后还原进行中的游戏。
3. 读档/JSON 编辑不校验，坏数据会崩溃或半载入 → `restore()` 先校验（城池数、武将数组、势力编号），再 `selfCheck(true)` 自动修复，并在战报提示修复了几项。
4. 官渡事件（200年10月鄴城粮草被烧）仅在鄴城不属于玩家时触发 → 改为任何情况都触发，日志按是否与玩家有关标记。
5. 徵兵、断粮可能把民心扣成负数 → 统一用 `lowerOrder()`，下限为 0。
6. 战报无限增长拖慢界面 → 改用 `insertAdjacentHTML`，超过 500 行截断到 400 行。
7. 所有电脑间的战斗都会播放音效 → 现在只有与玩家有关的战斗才播放。
8. 同城有多个已发现人才时只能登用第一个 → 弹出选择；城池面板新增“已发现在野人才”列表（含武智政与特技）。
9. 参数面板可输入负值 → `setP` 限制下限（一般 ≥0，倍率 ≥0.1）。
10. 登用费用原写死为 100 → 新增 `CFG.cost.recruit`，并加入参数面板。

**新增功能**
- 🔍 自检：`selfCheck(fix)` 检查城池数值、武将状态与所在城、君主、外交；可一键修复；读档/套用存档编辑/套用 JSON 后自动运行。
- 🤖 托管：`autoplay()`，由电脑代替玩家行动 1～12 个月，自动处理确认视窗。
- 📖 说明：`openHelp()` 一页玩法说明；开始菜单有提示。
- 结局画面：统一/灭亡时显示统计，可“返回主选单”（`toMenu()`）。
- 🎯 自动平衡：`autoBalance(s)` 在沙盒里反复模拟并微调 `SC[s].mul`，结果存入 `sgs_cfg`；入口在参数面板。
- 其它：Esc 关闭弹窗；`sandbox()/winRates()` 抽出供模拟与平衡共用。

**平衡调整（`SC[].mul`，魏/蜀/吴）**
- 190年：1/1/1 → 1.1/0.9/1.1
- 200年：1.3/0.8/1 → 1.1/1.3/1.3
- 208年：1.4/0.8/0.9 → 1.1/1.6/1.9
- 调整前 200/208 年魏胜率约 95～100%，调整后约 66% / 53%。

**验证**
- 45 局随机玩家 + 30 局纯 AI fuzz，每月自检，0 错误、0 不一致；150 场模拟得到上方胜率。

### v8
- 新增武将编辑器（可改属性、特技、所属、所在城、陣亡；可新增武将；可存为预设名册 `sgs_roster`）。
- 新增存档编辑器（年月、天气、难度、操控势力、城池数值/所属/兵种/地形/委任、君主、外交）与 JSON 编辑。
- 新增参数面板（`CFG` 与劇本倍率，存于 `sgs_cfg`）；`CFG` 扩充 `econ/draft/battle/start/eventRate`。
- 新增 `ensureLords()`、`mkO` 支持阵亡标记。

### v7
- 战前计略（火计/伏兵/激将）、单挑可选择发起/应战。
- AI：受威胁城池求援、保留防守兵力、对共同敌人提议同盟、可能背盟、优先打盟友的敌人。
- 委任增强：委任城自动征兵防守、自动赏赐低忠诚武将；“全部委任”开关。

### v6
- 外交（停战、同盟、赠礼、破约）、单挑、地形/兵种/天气、特技与羁绊、君主继任。
- 40 名武将、3 个剧本（190/200/208）、难度、历史与随机事件、模拟测试。
- 3 个存档槽、撤销本回合、回合摘要、战报筛选、音效与动画、自创武将。

### v1–v5（早期）
- 基础内政/战争/登用/策反、中文化、武将移动、存档读档、自动存档、电脑行动战报。

## 10. 扩展建议
1. 继续平衡劇本（200 年魏偏强、208 年吴偏弱）。
2. 更大的地图（改 `CN/E/SC.own`，保持长度一致，`restore` 里的 `CN.length` 校验也要改）。
3. 补给线、亲密度、更多事件。
4. 拆分为数据/规则/界面模块并加自动化测试。

## 11. 3D 地图原型（prototype-3d/）
- `prototype-3d/index.html`：Three.js 3D 地图原型（2026-11-27），与主游戏数据一致（10 城/190 年剧本），纯展示层：地形（山地/平原/长江水域）、道路、城池模型、点击城市镜头飞入、长江帆船、选中光柱与道路高亮、闲置自动环绕。
- `prototype-3d/lib/three.min.js`：Three.js r149 本地库（不走 CDN）。
- 右上角「寫實光影」开关：开 = 程序生成的石墙/瓦片/木纹/地表纹理 + 天空图环境光 + 流水；关 = 原扁平色风格。默认开，可用 `?mode=classic` 直接进经典模式；`?focus=N&snap=1` 为截图用定位参数。
- 只是原型，未接入游戏逻辑；正式转换时以此为渲染层基础，规则与存档不动。

## 12. v13（2026-11-27，Ping 回报的四项）
- **移动武将可达任意我方城池 + 行军状态**：`doTarget 'go'` 不再限相邻；按道路最短路程（`pathLen` BFS）耗时 N 个月，期间武将带 `o.mv={from,to,left}`，`offs()` 一律排除（不在原城/目的城名单、不参与守城），`cmd()` 拒绝给行军武将下令。每月 `monthly()` 开头结算到达：目的城已易主时普通武将流落在野、君主突围至最近我方城。城面板有「移動中／趕往此城」行，节点有「將至N」标记。AI 内部调动仍是相邻瞬移，未改。
- **出征可带副将**：`doTarget 'attack'` 先问副将（同城未行动者，最多 2 位）；`launch/battle` 增 `party` 参数：每位副将攻击 +5%，副将特技（騎神/強弓/水戰/神算）生效，伏兵取全队最高智力，单挑仍主将对主将；攻陷后全队进驻新城。AI 出征仍单将。
- **输送可选数量**：`doTarget 'move'` 先问比例（¼／½／¾／全部），全部时兵力保留 100 守军；同样放宽到任意我方城池。
- **节点反馈**：我方城池节点下（最底排改在上方）多一行金色小字：`未令N`（还没下令的武将数）、`野N`（已发现在野人才数）、`將至N`（行军赶来数），不用点开城池就能看。
- 存档升 v5（v4 及更早自动迁移；`mv` 字段随 O 一起序列化，旧档无此字段即视为不在行军）。
- **v13.1 出征改点选面板**：点目标城后开 `openAttack` 弹窗（`atkUI` 状态 + `atkDep/atkUnit/atkPre/atkTroops/atkGo/atkCancel`）——副将点选切换（金色高亮，最多 2 位）、兵力滑杆、兵种与战前计略点选，不再用 prompt 输编号；原来的 prompt 链（副将/兵力/兵种/计略）已全部移除。输送的比例选择仍是 prompt（单选一键，暂留）。
- **v13.2 右侧面板现代化**：`#info` 改玻璃拟态（半透明渐变 + backdrop blur + 金边圆角），默认收起（`panelOpen=false`、markup 带 `shut` 类），点选城池才滑出（`clickCity` 置 `panelOpen=true`；`show()` 调 `panelApply()` 同步），标题右上角有「收起 »」按钮（`panelHide()`），收起后侧栏顶部出现「▶ 城池資訊」小条（`panelOpenUp()`）可再展开；`#side`/`#log` 同步半透明，武将卡改半透明、面板内按钮改胶囊形。
- **v13.3 全面点选化**：输送改弹窗（`openTransport/trUI`：快捷比例按钮 ¼/½/¾/全部 + 金/粮/兵三条滑杆，兵力上限＝全兵−100）；宝物配戴（`itemGive/itemTake`）、登用多人时选人（`recruitPick/doRecruit`）、存档/读档栏位（`saveSlot/loadSlot`）、托管月数（`autoRun`）全部改点选弹窗，不再用 prompt 输编号。只有自创武将（姓名+数值）与编辑器/参数设定等配置界面保留输入，符合 Ping「只有配置界面不得已才输入数字」的原则。
- **v13.4 顶部系统工具栏可收起**：`#sys`（存档/读档/外交/托管等按钮排）加 `shut` 收起态（高度/透明度过渡），顶栏加「⚙ 選單 ▲/▼」小按钮（`sysToggle/sysApply`），状态存 localStorage（`sgs_sys_shut`），下次打开记得。
- **v13.5 修 bug：开始选不了势力**：主菜单（选剧本/难度/势力）本来就写在 `#info` 里，v13.2 让面板默认收起后菜单被一起藏了。修法：加 `inMenu` 状态——`menu()` 时面板强制展开，`initGame` 时退出菜单态；`panelApply()` 的展开条件为 `inMenu || (panelOpen && sel!==null)`。
- **v13.6 主界面渲染化**：地图不再是圆圈+线——`draw()` 画地形（黄河/长江河道、山地城旁山峦、固定种子散布的林木岩石）、道路，城池由 `cityArt(c,hi)` 按状态渲染：繁荣四档城貌（<30 木栅小寨／30–54 石墙单楼／55–79 双层楼／≥80 三层大城+金顶），屋顶与旗帜用势力色，繁荣带民居、兵力带军营帐篷，主公在城有金菱标记；民心<35 飘轻烟、<30 红虚线圈；新经战火的城（`launch()` 给目标城打 `ash=turn` 标记，存档兼容可选字段）一个月内冒灰烟+火星；冬季屋顶积雪。城名改为势力色边名牌，底排城（南中）兵将行改到城上方避免压页脚。
- **v13.7 城池渲染重做（Ping 评 v13.6「太简陋太假」）**：`cityArt` 全面重画——中式曲面屋顶（`roofP` 飞檐翘角+瓦垄线）、每城独立渐变（城墙石渐变/势力色屋顶渐变/木楼渐变/土台径向渐变）、城墙砖纹（clipPath 裁切）+雉堞、双扇城门（门钉）、角楼、城楼按繁荣叠层（1/1/2/3 层，带亮窗）、城头悬挂势力字竖幡、飘旗、高繁荣城带田畴。`shade(hex,p)` 做势力色明暗。
- **v13.8 AI 素材渲染（Ping 定版方向）**：地图与城池改用 AI 生成图片——`img/map_bg.jpg`（AI 全景地形图：西部山地/中部平原田畴/长江，裁 10:9 微暗化）作底图，季节色调薄罩其上；城池为一张四档素材图（品红底）抠图切片 `img/city0..3.png`（木寨/小城/大城/金饰都城，alpha 去边+去溢色），`cityArt` 只叠状态层（势力色地环+势力徽+地形徽、帐篷、烟/火星、红圈/选环、主公菱），名牌/兵将/徽标拆到 `cityLabel` 第二遍绘制保证文字永远在最上层。势力分块：`voroCell()` 半平面裁剪算 Voronoi 疆域，势力色 0.24 透明填充 + 异势力相邻边金色疆界线（去重）。素材源图在 ~/workspace/sanguogame-assets/。另：fuzz 偶发抓到 `launch()` 用过期兵数扣成负兵，已在 launch 入口 clamp（n ≤ 本城兵−100）。
- **v13.9 道路自然化（Ping 评黄线「连续太不自然」）**：道路改 `roadPath()` 二次贝塞尔弯曲（每边固定弯曲量），两端按城池档位宽度收进城门处不再直插城心；样式改土路：宽幅低透明棕色路基 + 浅黄虚线路面，去掉黑色硬描边。
- **v14 士氣＋距離行軍（Ping 提出）**：新增城池士氣 `c.mor`（0–100，初始 70）：戰鬥攻守雙方按士氣縮放（係數 0.72+士氣×0.0056，士氣 50≈1.0、100≈1.28）；駐軍士氣每月向「55+民心×0.3（缺糧 −15）」漂移 ±3；戰敗城 −8、破城後新守軍 45、敗退方 −5。新指令「訓練」（金 80，武將操練 +10+武/6，AI 民心≥60 且士氣<50 時也會訓練）。距離：`edgeMonths` 按地圖直線距離（≈100px/月）計相鄰路程，`pathLen` 改 Dijkstra 加權（武將移動同步受益）；出征若路程 ≥2 個月改為行軍部隊 `AR`（出發即扣兵糧、將領 `o.army` 旗標不可用、每月 −5 士氣、地圖上有「軍」標記與剩餘月數，抵達才開戰；途中停戰折返、目標已歸我方則會合、主將全滅或後方盡失則潰散）。存檔 v5 增量（AR 入檔、舊檔 mor 補 70）。**順帶修復 v13.6 遺留 bug**：「繁榮」`c.pro` 從未有定義（實際對局所有城永遠是最小城圖）——改為 `proOf(c)=(農業+商業+民心)/3` 派生，發展城池真的會長大。
- **v14.1 審查修復（Ping 要求 review）**：① 行軍武將不再中途叛逃（desertion 加 `!x.army`，抵達名單加 `x.o===ar.f` 過濾）；② 士氣 0 不再被 `||70` 誤讀（battle 攻方與敗退方兩處）；③ 士氣漂移達標時不再誤降（sign+min 步進）；④ 戰報顯示雙方士氣；⑤ **輸送改運輸隊 DL**（按 pathLen 月數押運、地圖「運」標記、入存檔/復原/新局重置）——審查抓到記錄字面量 `f` 鍵衝突（糧食被勢力編號覆蓋，到貨只 +0/1/2 糧），已改名 `fd/fac` 並加 `from/tot`；目的地易主時改道最近我方城（優先出發城），無路可退才散失；⑥ `factionFall` 補 `delete x.army`、`fixOfficers` 豁免 army 且清掃孤兒 army 旗標（編輯器/讀檔路徑）；⑦ selfCheck 補驗 `mor`、restore 過濾畸形 AR/DL 條目；⑧ AI 出征評估納入雙方士氣（攻方按抵達時衰減士氣）。

## v15（2026-11-27）— 大版本：围城/野战/成长/抉择 + 特技/法术/培养/研发/相性/俘虏/自立
- 已有（本版前半）：`mor` 士气 + 訓練令、行军军队 AR（按路程月数、士气衰减）、成长系统（BIRTH/ageOf/gainXP、1 月老化与病逝）、事件抉择 EVQ（蝗災/瘟疫/旱災/商隊/流民）。
- 围城断糧：launch(mode=1) 远途先行军、抵达后变围城营 `ar.sg`（ret=补给城）；monthly 的 AR filter 分流 siegeTick（城粮按兵数耗、城/营士气月减、断粮啃兵、城可夜袭 sortie、邻城可 intercept 拦截、投降 surrenderCity 走 captureOfficers）。野战统一走 fieldBattle()，胜负只决定去留、伤亡按比例——拦截/破围/解围都用它，不要再写第二套战斗公式。
- 阵型 FORM/formMul：攻防乘数，巧變放大加成；launch/出征弹窗/AI 共用参数 mode/form。
- 特技 TRAIT2（mkO 里覆盖 ON 的旧特技列）：约 45 个三国杀式特技，钩子分散在 battle/计谋/外交/经济/gainXP——加新特技先 grep 同类钩子。相性 AFFIN（名将→旧主）+ 羁绊 BOND/bondPartner：策反/劝降/叛逃都要查这两者。
- 俘虏：`x.cap=俘获方势力, x.capT`；offs/fixOfficers/ensureLords/selfCheck/脱队检查全部排除 cap；captureOfficers 统一处理城破（君主被俘走 succession，不要用 lordLost——那是阵亡文案）；monthly 里俘虏块处理逃跑/AI 劝降释放；玩家在城池面板 capAct。
- 自立：势力槽位 3（F[3]，名字在自立时改 `X軍`，存档字段 FR3）；FALL=[0,1,2,3]——所有势力循环必须用 FALL，不要再写 [0,1,2]。触发：amb≥70、loy<35、本城最强、兵≥1200、月 25%。
- 研发 TECH/RDQ（四系 Lv.5 上限，效果走 techOf，在 battle/fieldBattle/siegeTick 乘算）；法术 bolt/hex（走 doTarget，智 88 门槛）、wind/rain（走 cmd，rainNext 钩 monthly 天气）；傳授 teachPick（+35 经验质量、18% 领悟老师特技）。
- 跨城登用：doRecruit 成功后用 mv 让人才自行赶来（路程 pathLen 月）；recruitPick 只验 found。名册 58 人（BOND 索引是数字下标——新增武将只能往 ON 末尾追加！）。
- 画像：img/portraits/{liubei,guanyu,zhugeliang,zhaoyun,sunquan,lubu,simayi,generic}.jpg，PORTRAIT 映射 + portraitOf()；曹操/張飛/周瑜生成被拒，用 generic，不要反复重试生成这三人。
- 开局动画：img/opening.mp4（生成后 ffmpeg 压到 854w/crf30 约 1.2MB）；start() 的序章弹窗内嵌 video，onerror 回退 map_bg.jpg。
- 结构（v15.1 重构）：脚本顶部有结构地图注释；共享 helper morOf()/nearestCity() 已收编各处重复写法；武将卡抽成 officerCard(o,c)；v15 系统集中在「特技・相性・俘虏・研发」与「野战・围城」两节（monthly 之前）。改代码前先看结构地图。
- 测试：test15.js（42 项 v15 专项）+ harness.js（100 单元 + 45 随机玩家局 + 30 AI 局 selfCheck）全绿；winRates 三剧本约 30/38/32、46/30/24、56/28/16（单次跑动噪声 ±10，吴 208 仍弱属结构性已知）。
- 注意：不需向后兼容旧存档（玩家本人定的）；存档仍写 v:5，新字段（TECH/RDQ/FR3/rainNext/cap/amb）restore 时都有缺省兜底。

## v16（2026-11-27）— 学者 + 近代科技树 + 火器兵 + 研发过场动画（Ping 明示可不依据历史）
- 学者 SCH（势力级，上限 30）：武将指令「興學」（智≥75、120 金，智≥95 +2 人，其余 +1）；城池陷落流失 1 名（battle 翻城与 surrenderCity 两处都要扣）；AI 每月会自己興學。
- 近代科技 MODTECH（8 节点：火藥→火炮→連發火銃、鐵道、電訊、鐵甲艦、飛行器、裝甲戰車）：学者门槛 2~22 人 + 前置链；主持武将需智≥85（rdModStart）；队列 MODQ 与 RDQ 并行，入口在 openRD 弹窗下半部。效果钩子：hasMod(f,k) 散布在 battle/fieldBattle/siegeTick（火炮耗粮）/intercept（飛行器免拦截）/pathLen 与 launch（鐵道 ×0.6）/计谋公式（電訊 +8%）。
- 火器兵 = 兵种索引 3：ADV 矩阵扩成 4×4（火剋步、騎剋火）；雨天攻 ×0.6、守 ×0.75（看 weather 不要看 wx）；連發火銃再 +20%。bestUnit(t,f) 多了势力参数（未研發火藥不推荐火器，同分时火器优先 .02）。守军兵种仍只有 0~2（UNIT0），unit=3 仅自检放行。
- 过场动画：cine() 已支持 .mp4 源（video 标签 object-fit:cover，沿用余烬粒子+字幕+6.3 秒自动关）；素材 img/cine_forge.mp4（基础研发完成，RDQ 钩子）、img/cine_lab.mp4（近代科技完成，MODQ 钩子），只对玩家势力播（cine 自带 quiet/autopilot 守卫）。生成源图在 ~/workspace/sanguogame-assets/，ffmpeg 854w/crf30 压到 ~1MB。
- 测试：test16.js（14 项：興學/门槛/队列/鐵道折时/雨天火器/陷城失学者/存档往返）+ test15 + harness 全绿；winRates 仍在带内（近代科技成型晚，对 AI 模拟胜率影响有限）。

## v17（2026-11-27）— 观战演示（Ping：模拟只有结果没意思，要有过程）
- 主菜单新增「🎬 觀戰演示」：startDemo() 以蜀开局（190/普通），setInterval 每 1.5 秒推进一个月（aiDip(me)+aiTurn(me)+runMonth(false) 后手动 draw/show），镜头 demoCam 自动跟随（围城城 > 本月战场 ash > 君主所在城）。底部 demoBar 显示年月与各势力城数，可暂停/变速（快 0.7s/中 1.5s/慢 2.6s）/结束；统一或 360 个月自动停。
- DEMO 全局标志三处联动，缺一不可：autoSave() 在 DEMO 时跳过（演示局不污染玩家自动存档——startDemo 必须先置 DEMO=true 再 start()）；ask() 在 DEMO 时直接取默认值（拦截询问、外交提案的 confirm 不会卡住演示）；demoTick 有 !C 守卫（玩家中途回主菜单时自动收尾）。
- 与「🧪 模擬測試」的分工：simulate/winRates 是无画面的平衡统计工具（保留）；观战是给人看的过程。EVQ 在演示中只入队不弹窗（runMonth(false) 不调 showEvChoice），无碍。
- 测试：test17.js（9 项：启动/推进 80 月/暂停/恢复/selfCheck/存档不污染/收尾）+ 既有全部测试全绿。

## v18（2026-11-27）— Agent 接口（多 Agent 分勢力）+ 逐月确认闸门 + 审查修复
- window.SGS 接口（文件见 repo AGENT_API.md）：SGS.start/claim/release/control/state/actions/act/as(f)/advance/approve/pending/gate/raw/load/demo。势力操控模式 CTRL（human/ai/agent）：start() 时相机势力=human、其余=ai；claim 后为 agent。runMonth 的 AI 阶段只跑 CTRL==='ai' 的势力（me<0 沙盒视为全 ai）。
- 实现关键：withFaction(f,fn) 临时交换全局 me 与 dipLeft 执行玩家指令函数（cmd/doTarget/launch/doRecruit/dipAct/capAct/rdStart 等全部以 me 为准），DIPB 为每势力独立外交预算（initGame/runMonth 月结时重置）；SGS_SWAP 期间 autoSave 禁用，防止把 agent 势力存成玩家存档。外交提议 propose() 对 agent 目标改入 INBOX[f]，用 {type:'dipReply',id,accept} 回覆（效果与 propose 接受分支一致）。actions() 由当前合法动作生成、物件可原样传回 act()；act 回 {ok,messages,state} 或 {ok:false,error}。
- 逐月确认（Ping 要求，防 agent 推进太快）：GATE 默认开。SGS.advance() 在 GATE 开时只登记 gatePending 并弹 #gateBar（进入下一月/不再逐月确认两钮），人类点 sgsApprove() 才 doAdvance()；SGS.gate(false) 关闭并释放待确认月份。人类自己的「结束回合」按钮不受闸门影响（点击即确认）。
- 审查修复 1（罕见 fuzz 失败「君主无效」根因）：monthly 自立结算的 mates 名单可能包含该势力君主——君主会被 50% 概率翻面到自立势力（o=3）或在无城可逃时变在野，lord[f] 就此失效且无人修复（ensureLords 不在月结路径上）。修：mates 中君主永不翻面，只突围/出走并清 lord[f]；自立夺走最后一城时补 factionFall(f) 清理；runMonth 在 monthly() 后加 ensureLords() 安全网。v17 对照实测同样会犯（各跑 10 次：v17 1 次、旧 v18 2 次），非接口回归；修复后 harness 连过 6 次。
- 审查修复 2：单挑战死原为败者一律 15%，与武力差无关（武 86 姜维打武 82 黄盖约 5.5% 暴毙）。改为随胜者武力差递减：max(.02, .15-(win.war-lose.war)*.008)。
- 测试侧对齐（非游戏问题）：harness 事件抉择用例先清 EVQ 再入队（此前队列残留导致偶发误报）；长途行军用例断言对齐单挑契约（攻陷必成，主将可能单挑阵亡）；新增 test18（多 agent 22 项）、test19（闸门 11 项）、test20（自立君主回归 4 项）。全套：unit 100 + test15 42 + test16 14 + test17 9 + test18 22 + test19 11 + test20 4 + fuzz，连过 6 次全绿。
- 结构：文件头结构地图更新至 v18（补 v16 学者/近代科技、v17 观战、v18 接口的实际位置）；v15 段横幅更名为（v15/v16）。

## v18.1（2026-11-27）— 文字桥（Ping：agent 不该需要 Playwright，应只收发文字）
- SGS.text(f)/sgsText(f)：把 sgsState 渲染成 LLM 可读的纯文字局势（年月天气/势力总览/城池表/你的武将/行军/外交/收件箱/待决事件/最近 10 条战报）。
- 页面侧桥客户端：SGS.bridge(url) 开关轮询（1 秒），bridgeExec(cmd) 执行 state/actions/act/advance/approve/claim/release/start 并回结果；act/advance 的结果附带最新 text。断线/死桥轮询静默容忍。
- examples/bridge.py：零依赖（Python 标准库）中继——内存队列+等待者唤醒；页面心跳（/poll 时间戳）超 6 秒未跳动时 /cmd 直接 503 并附连接指令；CORS 全开（含 Private-Network 预检头，file:// 页面可连）。Agent 端点：GET /state?f=（纯文字）、GET /actions?f=、POST /act?f=、POST /cmd、POST /advance。
- 测试：test21（10 项：文字渲染/bridgeExec/闸门透传/连接开关）+ bridge.py 实测全链路（503 指引、agent→桥→页面→桥→agent 往返、说明页）通过；既有测试全绿。AGENT_API.md 已改以文字桥为首选接入方式，Playwright 裁判降为「谁来开页面」的替代方案。

## v18.2（2026-11-27）— 去限流（长轮询）+ 逐月确认默认关（Ping：让 agent 快速学玩）
- 去限流：页面侧原为 setInterval 1000ms 轮询取令，agent 每条指令最多等 1 秒。改为长轮询：桥 /poll 无令时阻塞最多 25 秒（threading.Condition，enqueue 时 notify），页面改为 async 长轮询循环（取令→逐条执行→回结果→立即再取），失败才退避 1 秒重试。实测本机往返 3–6ms，连发 6 条全 <10ms。桥的存活判定改为「有长轮询在等 或 最近 6 秒内轮询过」。
- 逐月确认闸门改为默认关：GATE 初始 false，advance() 立即结算，agent 可全速连打（快速试错学玩）。闸门保留为可选：SGS.gate(true) 随时开启（test19 改为先断言默认关、再手动开闸测确认流程；test21 的闸门透传断言改为显式开闸后测）。watch_agents.py 的 GATE_KEEP 默认改 False。

## v20（2026-11-28）— 存档扩容：8 栏位 + 删除 + 已玩月数（Ping 要求）
- 存档栏位 3 → 8（SLOTS=8）；存/读档弹窗共用 slotRows(mode) 生成行：每行「栏位 N：信息」主按钮 + 已占用栏位带 🗑 删除按钮（delSlot(i, back)，confirm 后 ls.del(KEY+i)，栏位 1 另删旧版 legacy 键 sangokushi_lite_save；删后重开原弹窗刷新）。ls 包装新增 del 方法。
- slotInfo 显示已玩时长（按游戏月）：「蜀軍 190年X月・已玩 N 個月・<存档时间>」，N 取快照的 turn（开局 0，每过一月 +1）。
- 同批小修：右上头像 stats 的 統兵 NaN（武将 o.tr 可能为 NaN/缺失 → 改为有限值才显示 統兵，否则显示所在城 城兵；魅 缺失时整段省略）；主选单时隐藏空的左下战报 overlay；顶部时间条 margin-left 74px 避开左上印章（窄窗下曾重叠）。
- test22.js 11 项全过（8 栏、turn=3 存档、info 含已玩月数、删除、读档恢复 turn、栏位 8 可存）；全套测试 + harness ALL PASS。

## v20.1（2026-11-28）— 音效默认关 + 白雾边界（Ping）
- 音效默认关：sndOn 初始值 true → false（无存储偏好时静音；⚙ 纪录页签的音效开关可随时打开）。
- 白雾边界：新增 #mist 全屏层（z 25，面板之下、地圖之上）——四角 + 边缘的暖白径向雾渐变，地图与画面边缘没入雾中；同时柔化各 overlay：边框/描边透明度降低、阴影变软、系统面板与右侧面板背景更透 + blur 12px，全屏金框 opacity 降至 .45。四个角不再是硬盒子贴在画面上。
- 截图验证教训（重要）：无头 Chromium 截这游戏会卡死在「自动推进月份」触发的事件对话框/过场影片上（曾烧 3.5 小时）——截图脚本只许做无副作用动作：开局+点城（~30 秒内完成）或直接注入 localStorage 假存档开弹窗（16 秒）；永远不要在截图脚本里 advance/跑月份。Chromium 命令外层加 timeout 兜底。

## v20.2（2026-11-28）— 图例与势力列表移出地图（Ping）
- 地图左上角的势力城数盒子（F.forEach 画在 SVG 里）删除：改为右側面板顶部「勢力形勢」筹码行（updStand，show 时随 updCrest 刷新）——色点+势力名+城数・总兵力+（你），0 城势力直接不列（不再有「自立 0城」）；主选单隐藏。
- 地图底部图例条（SVG rect+text，y428）删除：改为屏幕底部边缘的 HTML 药丸条 #legend（fixed bottom center，半透明），不再遮住南中（最南城 y400 的标签原本被它盖住）。
- 选单字体放大：全局 button 13.5→15px，#sys 按钮 16px，页签 16.5px，顶栏按钮 17px。
- test22 扩至 14 项（形势筹码渲染、无 0 城自立、图例显隐）；全套 + harness ALL PASS。截图验证：点选南中，标签与面板信息完整可见。

## v20.3（2026-11-28）— 指令反馈强化（Ping：「左下角没反馈」）
- 复查结论：指令本身有执行、战报也有写（实测開墾：農業+17、金-100、战报+1 行），问题是反馈只在左下角小字里，太不显眼。修法是加强反馈而非改逻辑：
- 闪烁横幅 #flash：cmd 改为包装器（原函数改名 cmdDo），玩家每次下令后，把该令产生的最新战报行以 25px 书法金字在屏幕上方中央闪烁弹出（2.3 秒脉冲动画）；无战报行但进入待选目标（pend）时闪「🎯 請點選目標城池」。SGS_SWAP（Agent 操作）与 quiet 时不闪。战报最新一行另有 lnIn 高亮动画。
- 左下战报字体 13.5→15px 起；新增可调字體：系統页签「🔤 字體：中」按钮循环 中/大/特大（body.f-lg/f-xl 放大戰報、面板、按鈕、形勢、圖例、橫幅），存 localStorage sgs_font，开机 applyFont 恢复（applyFont 对无 body 的环境有防护）。
- test22 扩至 18 项（指令闪烁内容+开关、字體循环持久化）；注意 test22 的 classList stub 已升级为 Set 版真实现。全套 + harness ALL PASS。

## v20.4（2026-11-28）— 城内武将名单制（Ping）
- 我方城池面板不再为每位武将铺一整张指令卡：改为一行名字筹码（.offnames/.onm，君主带👑、已行动带「・已令」且变暗），只展开当前选中武将（selOff）的一张卡。默认选中：君主在城则君主，否则名单第一位；pickOff(i) 点名切换；selOff 失效（武将离城等）时 showCity 自动回落默认。敌城本来就是纯名单，未动。
- test22 扩至 22 项（名单出现、卡片恰为 1 张、点名切换到另一武将）；注意 test22 的存档里成都归吴，断言须动态找我方有 ≥2 武将的城，勿写死城号。
- test16 的「雨天火器」是统计型断言，偶发失败（与本次改动无关，重跑即过）——见到先重跑再判断。

## v21（2026-11-28）— 经济战（Ping 拍板「全做：三招計略＋外交禁運」）
- 计略三招（武将卡新一行按钮，走 CMD/doTarget 邻城目标流，智力对抗公式同流言）：購糧 grain 200 金——ecoStrike 抽走敌城糧 320+智×3.2，半数运回本城；敌糧低于养兵线时士气-10、逃兵 5%。偽幣 coin 150 金——敌城 ecoC=3（每月 economy 递减；期间商业收入减半、民心每月-1）。斷商 block 180 金——ecoB=2（期间收获月金收入归零）。同城已有同类效果时 doTarget 在付款前拒绝。
- 外交禁運：EMB{}（'a>b':1，随存档 snapshot/restore，旧档默认 {}）。dipAct 新 kind：embargo（占 1 次外交次数；同盟不可、停战中禁运即破约、好感-15）、lift（免费解除）、appease（被禁运方以 gift×2 金+1 次外交求和解除）。效果：被禁运方全城商业收入 ×0.6（economy month7），好感每月-4（ecoEmbargoTick 在 economy 开头）；AI 被禁运且富裕时 18%/月自动送礼求和。dip 面板按状态显示禁運/解除禁運/送禮求和按钮。
- 防御：巡察（pol 影响成功率）与委任内政 domestic 都会「查緝偽幣、重開商路」一次清掉 ecoC/ecoB。
- AI：aiEco(f) 挂在 aiTurn 开头——富裕（城金≥700 且留 400 底）交战邻城时，高智武将按「敌糧多→購糧、无偽幣→偽幣、否则斷商」出手（40% 触发）；打到玩家城时战报红色警告。
- 呈现：受害城地图标签带红字 幣/斷（tspan）；城池面板顶部 .ecowarn 警示条（伪币/断商剩余月数、禁运来源）；图例已补 幣/斷 说明；参数设定可调三招成本；SGS actions/help 与 AGENT_API.md 同步（dip kinds +embargo/lift/appease，计略 +grain/coin/block）。
- 测试：新增 test23（18 项：抽糧量/运回/饿兵、ecoC/ecoB 置位与重复拒绝、巡察清除、收获月收入 400→198（伪币含民心-1）→0（断商）→240（禁运）、月数递减、禁运存档往返、aiEco 冒烟）。全套 + harness ALL PASS（harness 的 winRates 是 50 局统计断言，偶发 FAILURES 属既有波动，连跑三次皆过）。

## v21.1（2026-11-28）— 禁运门槛（Ping：发动方经济须远超对方、贸易更发达才可以）
- 新增 ecoPower(f) = Σ（城金 + 城糧/2 + 商業×30），即「经济总量」。dipAct embargo 加门槛：ecoPower(发动方) < 对方×1.5 时拒绝（不耗外交次数，日志写明双方数值）。外交面板每行显示「經濟 X（我 Y）」，不达标时禁运按钮置灰并注明需 1.5 倍。
- 维持条件：ecoEmbargoTick 每月检查，优势跌破 1.2 倍禁运自动瓦解（迟滞带 1.5 启/1.2 止，防反复横跳）。
- AI 主动禁运：aiEmbargo()（ecoEmbargoTick 开头）——AI 势力对非同盟对手、经济 ≥1.5 倍时 22%/月宣佈禁運（停战中即破约、好感-15）；打到玩家时日志警告。SGS state/text 的 factions 新增 eco 字段供 Agent 判断门槛。
- test23 扩至 21 项（门槛拒绝且不扣次数、达标后成功、优势丧失自动瓦解）；全套 + harness ALL PASS。

## v21.2（2026-11-28）— 自查自纠（Ping 指令）
自查范围：v20.1–v21.1 全部新代码与旧系统的交叉点。查出并修复 3 处：
1. 闪烁反馈会漏：旧 cmd 包装器用「战报字符串是否变化」判断是否闪烁——连续两次相同结果（如两次「流言之計失敗。」、两次对君主賞賜）第二次不闪。改为 logSeq 序号判断（log() 每次自增），相同文本也必闪。
2. 计略结果不闪：点目标城后的结果（doTarget）原本不在闪烁覆盖内，只有「請點選目標城池」提示闪。clickCity 的 pend 分支（含非相邻报错）接入同一 flashAfter，提示与结果都会闪。
3. 顶栏被压：#top 药丸居中过宽时，左端滑入势力印章下、右端結束回合按钮被头像名牌盖住（多张截图可见）。改为左锚 472px（印章右侧）、max-width 留出头像宽度、詔令过长省略号；≤900px 恢复居中。
另补：SGS.state/text 此前看不到禁运——state 新增 embargoes 字段、text 摘要行显示「禁運中：a>b」。
查过无误的：ecoC/ecoB 在占领/存档/沙盒模拟下的边界、EMB 旧档兼容（默认 {}）、AI/委任查緝路径、selOff 失效回落、字體按钮页签归类、参数表新成本键与自动平衡 CFG0 快照。
新增 test24（1080 项：闪烁计数含相同文本连发与点目标结果、三剧本×18 月不变量 fuzz——城池数值有限非负、eco 月数在界内、EMB 键合法）。全套 + harness ALL PASS。

## v22（2026-11-28）— 三大模式（軍事/科技/經濟）＋平衡調校（Ping：三大模式，保障平衡性）
- 國策模式：每勢力專精其一（MODE/MODE_CD 入存檔 v5 快照；舊檔預設軍事）。玩家在「系統」頁籤「🏛 模式」開 openMode() 切換（冷卻 6 月），印章列顯示現行模式；AI 開局隨機分配、每年正月按 aiPickMode（經濟最強→經濟、科技最強→科技、否則軍事）20% 機率改行。SGS：state factions 帶 mode、act {type:'mode'}、actions 列舉、text 顯示。
- 效果（經調校後定版）：軍事 戰力+6%（battle 的 ma 乘 modeAtk）、徵兵成本×0.7（costFor，玩家/AI/委任共用）、訓練效果×1.5、金糧收入×0.92（modeInc）；科技 研發費用×0.65、研發時間-1 月（基礎 RD 與近代 MODQ）、興學學者+2、改行/開局科技學者+4（SCH<8 時）、戰鬥研發等級 techLv 虛擬+1；經濟 收入×1.08、ecoPower 商業權重×1.25、經濟戰計略×0.7、戰力×0.95。
- 平衡方法（balance.js）：混合輪換——每局三勢力各用一種模式且按局輪換，抵消勢力本身強弱；全軍事為基線。四輪調校（每輪 72–120 局）：初版 經濟42%/軍事36%/科技22%（經濟滾雪球、科技回報太慢）→ 砍經濟收入 15%→8%、軍事戰力 8%→6%、科技去戰力懲罰並加研發效果+1 級、學者+2 與開局+4。定版一輪 120 局：軍事 41%/科技 27%/經濟 33%——無一模式過半或墊底崩盤；科技仍是三者中最慢熱（AI 打法保守，人類直衝學者/近代科技會比此基線強）。test25 18 項（模式數值、收入比例、切換冷卻、研發加速、存檔往返、SGS 面）。注意：test23 收入斷言需先把玩家模式設為中性的 tech（軍事模式收入×0.92 會讓基線 400 變 368——是設計不是 bug）。

## v23（2026-11-28）— 历史与文学感（Ping：关键事件展示历史/文学段落）
- LIT 典籍库 20 篇，全部真实出处、原文节录（繁体）：三剧本开篇（190 曹操《蒿里行》、200 《短歌行》、208 《三國志》隆中對原文）嵌在开局影片弹窗的序幕之下；大事（200年10月官渡→裴注引《曹瞞傳》「卻十五日為汝破紹」；208年11月赤壁→蘇軾《念奴嬌》上半）；势力灭亡与玩家败亡→楊慎《臨江仙》；统一→演義卷首「分久必合」与开篇呼应；13 位名将之死（kill() 统一钩子 eulogy）：曹操《觀滄海》、劉備白帝託孤、孫權「生子當如孫仲謀」、關羽「威震華夏」、張飛義釋嚴顏、諸葛亮杜甫《蜀相》、周瑜念奴嬌下半、呂布「人中呂布」、趙雲空營計、司馬懿狼顧相、陸遜夷陵、姜維膽如斗大、郭嘉奉孝之歎。每篇带一行白话小注（litN）与红色印章式出处（litS）。
- 呈现：宣纸典籍卡 .litcard（米色纸面、楷体、双线边、朱印出处），lit() 经 ask() 排队弹出，litOK() 在演示/托管/Agent 操盘/静默时只记战报不弹窗；开局段落因 start() 的 CTRL 设置顺序问题改为直接嵌进开局弹窗（litCard() 共用渲染）。「紀錄」页签新增「📜 典籍」按钮 openLitIndex() 随时重温全部 20 篇。test26 32 项（库完整性、原文关键字、开局嵌入、kill 悼念、索引渲染、演示守卫）。

## v24（2026-11-28）— 剧本独立成文件（Ping：这样可以扩展其他剧本）
- 剧本数据全部移出主程式：scenarios/sc190.js、sc200.js、sc208.js 各含 {n,y,m,own[10],mul[3],pro 序幕，intro 開局戰報，lit 開局典籍}，档头注释写明城序与归属。主 HTML 在主 script 前以 bootstrap（var SCEN_REG + registerScenario）+ 四个 <script src="scenarios/..."> 注册；主程式 SCEN/SC/PRO 全部由注册表派生，LIT 的 open<i> 在 LIT 定义后由各剧本 lit 合并（open190/200/208 已从 LIT 本体删除），开局弹窗改用 litCard('open'+sc)，开局 intro 行、自动平衡的剧本清单与校验都改读注册表（不再写死 0/1/2）。剧本档全失时退回内建 190 保底，不白屏。
- 扩展证明：新增第四剧本 sc211.js「211年 潼關之戰」（own 魏4/蜀4/吳2；序幕＋《龜雖壽》典籍）。mul 经 winRates 探针调校：初值 [1.1,1,1.25] 魏 95% 独大 → 定版 [0.8,1.55,2.5]，60 局探针 魏30/蜀48/吳22、test27 内跑出 40/30/30，无一方绝望、全统一率 ≥95%。
- scenarios/README.md 写明新增剧本三步与字段表。注意：ON 武将名册仍全剧本共用（既有设计），按年份触发的大事（官渡/赤壁）仍在主程式按年份判断。
- 测试基建：全部 15 个测试/harness/balance 的脚本抽取改为「bootstrap 块 + scenarios/*.js（按 HTML 中的 src 顺序读文件）+ 主块」拼接；test27 19 项（注册表完整性、SC/PRO/LIT 派生、211 开局与推进、winRates(3) 烟测）。test26 的 open208 断言改 open2（合并键改为下标）。

- **v25 每劇本自帶地圖與武將佈局（劇本格式 v2）**：劇本檔新增 `cities`（城名/座標/地形/歸屬，城數任意）、`roads`（城名成對）、`map`（`bg:'classic'` 山水畫或 `bg:'proc'` 程序化背景：`rivers` 折線/`mountains`/`forests` 由 `procMapSVG()` 繪製）、`offs`（武將佈局覆寫：`[勢力,城名]` 或 `'dead'`；未列者以名冊預設城名對應，同名城缺席時以座標就近安置，`placeOfficers()` 於 `initGame` 內、`fixOfficers` 之前執行）。`initGame` 有劇本 `cities` 時走自帶地圖，否則走舊 `CN`/`E`/`own` 保底路徑。勝利目標文案與任務城數門檻改按 `C.length` 動態。211 改為自帶 12 城地圖（新增襄陽、壽春）+ proc 背景 + 專屬佈局（曹操駐長安、劉備入成都、周瑜已逝、魯肅守柴桑），`mul [1.0,1.1,2.3]`。測試 `test28.js`（127 項）覆蓋格式/佈局/背景/鄰接。

- **v26 立志模式（太閣立志傳式個人養成）**：主選單新增入口 `persSetup()` 選角（非君主武將，地點/勢力依該劇本佈局），`PERS` 全域承載主角狀態（功績/名聲/個人金/四技能 wu/zhi/zheng/bian 經驗等級/親密 bond/主命 mission/每月一動 acted）。世界以 me=-1 全 AI 運轉，主角以 `x.pers` 旗標自 `offs()`、`fixOfficers`、忠誠漂移中排除（不會被 AI 派活、俘虜、處斬或遷移）。行動：修行（同城高屬性者為師）、拜訪/贈禮（親密+請教）、移動、出仕（機率受名聲/與君主親密影響）、辭官、四類主命（整備/討賊/出使/說客）、月俸與 11 級官職晉升（伍長→大將軍，門檻見 `RANKS`）。自立：名聲≥50＋3 位親密≥60 同城追隨者＋300 金 → 所在城歸勢力 3、主角為君主、me=3 回到爭霸模式。面板 `openPers()`（系統鈕 `#persBtn`，行動分頁）。存檔含 PERS；順帶修復：讀檔城數校驗改按劇本（v25 的 12 城存檔原本讀不回）、`SGS.load` 雙重 JSON 解析、`restore` 讀檔訊息與主選單自動存檔提示在 me=-1 時崩潰、立志局自動存檔放行。SGS：`state.pers`、`act({type:'pers',...})`、`SGS.version='26'`。測試 `test30.js`（19 項）覆蓋完整攀升弧線。

- **v27 立志深化（結婚家庭＋人物專屬劇情）**：結婚兩路——`LADIES` 七位名門之女（按 home 城＋名聲門檻，`persMarryLady`）與名冊唯一女武將貂蟬（同城＋親密≥85，`persMarryOfficer`）；成婚彈《詩經·桃夭》典籍卡（`LIT.wed`）。家庭系統在 `persFamilyTick`（掛在 `persTick` 內）：配偶持家小事、子女出生（月 3.2%，≤4)、14 歲成年自動入名冊（能力父母均值±8、親密 85)。專屬劇情 `STORY` 九段（趙雲/呂布/諸葛亮/關羽/司馬懿/周瑜/馬超/姜維/黃忠），條件＝年份窗＋勢力＋所在城，`persStoryCheck` 於月結算觸發、`PERS.storyPending` 掛起，人類走 `persStoryModal` 抉擇、Agent advance 自動選第一項；效果以 `applyFx` 資料驅動（含 war/int 檢定的 ok/fail 雙段、serve 轉換、bondName 加親密），並記編年史「【X傳】」。`PERS` 新增 spouse/children/storyDone（`persNorm` 補舊檔）。SGS version '27'。測試 `test31.js`（14 項）。

- **v28 新職業路線＋其餘點子全包**：商人系統（`GOODS`/`goodPrice` 按地圖距離定價、產地 0.68 倍；`persBuy`/`persSell` 不耗月行動、貨艙 24；帶貨移動 22% 遇賊）；護送主命（escort 兩段式，stage 0 接人→隨行→stage 1 送達，途中 30% 遇襲）；結局評定 `persEnding`（九種評定，面板引退與天下統一時觸發）；隨機命運 `persRandom`（兩抽取弱者）。主遊戲三件：武將列傳 `openBio`/`bioOf`（編年史按人名自動彙整＋相性關係）；城池特產 `SPECS`/`SPEC_BY_CITY`/`specMul`（稅收/糧產/徵兵/學者四效，掛 economy 與兩處 draftN 呼叫點；劇本 city 可帶 `spec` 覆寫，211 襄陽已用）；君主性格 `LORD_PERSO`/`persoOf`（掛 aiTurn 出兵門檻 `DF.thr*(1.25-a*.5)` 與 aiDip 提案率）。SGS version '28'。測試 `test32.js`（17 項）；test30 因性格改變世界漂移而加固（自立前釘住長安歸屬）。

- **v28.1 自查修復（2026-11-28 review）**：修四處——(1) 關羽劇情 `serve:-2` 是引擎的「不在世」哨兵值，選掛印會讓關羽從世界消失，改 -1（在野）且 `applyFx` 對 serve 做下限鉗制＋死勢力防護；(2) `persEnding` 統一分支用了不存在的 `countF`，天下統一於立志局時必崩，改 `C.every`；(3) `persGuard` 補 `PERS.ended` 檢查，功成身退後不再能行動；(4) 列傳「在野」組漏了已殁的在野武將，改為全收（帶 ✝)。新增 `test33.js` 浸泡測試：三名武將各隨機立志遊玩 240 步（修行/拜訪/行商/主命/求婚/出仕辭官混合），斷言不丟例外、金/名聲/貨艙/子女人數不變量恆成立，並專測關羽掛印落點為在野。

- **v29 八點子全包**：世代交替 `persSucceed`（傳位成年子女，繼承家資/名聲/人脈比例，`PERS.gen/parentName`，引退窗按鈕）；在野營生 `persTeach/persHeal/persHero`（`PERS.deeds` 計次，25 次解鎖專屬結局評定）；會盟討伐 `coalitionTick`（掛 economy 月結，≥45% 觸發、<30% 解散，玩家經 propose 受邀）；補給線 `suppliedSet/isSupplied`（BFS 自都城，斷絕城稅糧×0.85、士氣-12、出征耗糧 n/2，面板標 ⚠）；太守 `setGov/govMul/aiGov`（武將卡按鈕，政績 (pol-60)/250 乘稅糧，AI 每月自動任命）；成就 `ACH/unlockAch/openAch`（localStorage `sg_ach_v1`，鉤 checkEnd/economy/persEnding/coalitionTick；`EXEC_N` 於 capAct 斬首計數、`STARTC` 於 start() 記錄）；種子 `setSeed/applySeedInput`（`R` 改 let，mulberry32，主選單 `#seedIn`）；劇本編輯器 `openEditor/edBuild/edSave/edExport`（localStorage `sg_custom_scen`，menu 載入；改佈局自動轉 proc 背景）；新劇本 sc219/sc234/sc249（`lords` 按名指定君主，initGame 在 placeOfficers 前套用）。SGS version '29'。測試 `test34.js`（25 項：補給斷鏈、太守增益、會盟成形、種子可重現、234 君主與死亡名單、219 關羽駐荊州、在野三路、傳位二代＋成就、編輯器建檔並開局）。

- **v29.1 自查修復（2026-11-28 review）**：先寫探針 `test35.js` 坐實四 bug 再修——(1) 同名子女：雙胞胎同名時兩人都入名冊卻共用一個身分（`grownKids` 按名查找只命中第一人），成年時自動改名避重（次/三/四）；(2) 被俘子女不得繼承：`grownKids` 與 `persSucceed` 雙重排除 `cap` 者（原可傳位給俘虜，主角會卡在俘虜狀態）；(3) 編輯器重複儲存同名劇本會在 localStorage 疊加，改按名去重；(4) `STARTC` 跨局殘留：initGame 一併重置（否則先玩 2 城局再玩立志自立統一可能誤觸「弱者逆襲」）。另確認種子確定性完整（全檔無直接 Math.random 呼叫）。全套 22 個測試檔綠。

## v30–v32（多 Agent 協作包＋錄影＋無頭模式）

- v30：SGS 狀態版本 ver（過時指令拒收）、batch 批量下令、勢力郵箱 mail/mailbox、事件流 feed、比分 scores/score、ready 回合屏障（advance 待所有 Agent 勢力 ready，預設 120s 超時，SGS.barrier 可調）；bridge 認領代幣（claim 回 token，act/敏感 cmd 需帶）＋ /notes 戰略筆記（存 sg_notes.json）。
- v31：對局錄影 REC——initGame 開錄（種子/劇本），sgsAct 記每條指令（recSan 白名單清洗，批量信封跳過、子指令自記），doAdvance 結算前記 month 快照（比分/每城歸屬/駐軍/當月 feed），每月存 localStorage sg_last_record，上限 6000 條；SGS.record() 與橋 /cmd record 取回。examples/analyze.py 文字復盤；examples/league.py 無頭聯賽（批量＋屏障，存 records/ 與 league_table.json）。
- v32：無頭模式 AGENTMODE——連橋自動開啟，draw()/show() 直接返回（邏輯不變）；ask() 在 AGENTMODE 下取預設答案【修復：無頭 Chrome 里 confirm() 單挑邀約會永久凍結頁面——聯賽屢屢卡死第 2 月的真兇】；SGS.headless(on) 手動開關。修復後聯賽 12 個月一場僅約 4 秒。
- 測試：test36（v30 協作 18）、test37（v31 錄影 10）、test38（v32 無頭 13）；test18 已對齊屏障協議（advance 後 ready 才推進）。
- v33 立志可玩性（Ping 實測回饋）：面板改由 persHTML() 生成，同時駐在左欄「🎴 立志」分頁（sysTg5/sysPg5，updPersBtn 兼管顯隱與重繪）與彈出窗口；persDo 改用 refreshPers()——彈窗開著才重開彈窗，在分頁裡行動不會把彈窗彈出來。#sys 是 column+wrap 的 flex 容器：立志頁啟用時以 `#sys:has(#sysPg5.on)` 加寬至 450px 並 flex-wrap:nowrap，否則高頁面會繞到第二欄被裁掉（實測教訓）。行動結果存 PERSMSG，渲染為面板頂部金色橫幅（深色字、附人物頭像）；結束本月的橫幅取 FEED 新增的最後 4 條。討賊主命只派本勢力城池（原為本勢力＋相鄰，連別國的叛亂也能平——bug）。買賣帶數量：persBuy(gi,qty)/persSell(gi,qty)，UI 買1/買5/買滿、賣1/全賣，SGS pers 動作透傳 qty。openMarket() 各城行情比較（最佳買入/賣出城＋全城賣價）。面板頂部加本人大頭像。test39 30 項。 補記（同日）：sysFitTop()——立志分頁啟用時量 #crest 與 #top 的底邊，把 #sys 的 top 推到兩者之下（max-height 同步收縮），切走或非立志模式時還原；updPersBtn 每次重繪都會再校正（詔令文字、字體大小都會改變浮層高度）。窄窗實測：時間膠囊不再壓住面板頂。
- v33.2 部隊標記修復（Ping 指出）：draw() 裡行軍部隊圓標的文字拼接被寫進字串裡，地圖上顯示的是原始碼 `+(ar.sg?"圍":"軍")+` 而非「軍／圍」字。改回正確拼接；全檔掃描確認僅此一處。test40 斷言 SVG 含 >軍<、>圍< 且不含 'ar.sg?'。
- v38 操作減負＋回饋總檢（Ping: review UI, easier, less tedious, more feedback, bug hunt）：**真 bug——dipAct 內含原生 alert()/confirm()，而 SGS 外交指令（sgsDispatch type:dip）直通 dipAct，headless/agent 對局中一旦觸發（金不足贈禮、破約確認等）就會凍結頁面（v32 同類問題，當時只包了 ask 的呼叫點）**。改：失敗改走 dipSay（DIPMSG 進外交面板金色橫幅＋flashSay）、破約改 ask() 包裝、外交結束改 dipRefresh（僅面板開著時重繪，SGS 呼叫不再彈出外交窗）；endTurn 的閒置確認也改 ask()。輸送窗口補 trSum 即時摘要（路程＋送出後來源餘量，trPaint 更新）與 trMsg；trGo 新增零總量攔截（原本全 0 輸送會白耗武將一個月且無聲）與武將失效時的 flashSay 說明。unlockAch 加 flashSay 播報（原本只有角落 log）。回合摘要（runMonth 既有彈窗）擴充：stat() 加糧食 f 欄、摘要表加糧欄、新增 monthHeads(f0) 篩本月與我方相關大事（勢力標籤或 ⚔🏯🔥📈🏆⚠攻陷失守來投等關鍵字，去重上限 6）渲染「本月大事」區（拼表尾的 hidden table 小技巧）。空格鍵結束回合（守衛：彈窗開著/輸入中/立志/託管時不觸發；gate 待確認時改走 sgsApprove）。test45 59 項（alert 陷阱斷言外交零原生彈窗、零輸送攔截、成就播報、monthHeads 篩選、stat 糧食）。截圖：外交橫幅、輸送摘要皆驗證；回合摘要截圖因 headless 跑整月必卡（老問題）未取，邏輯由 test45 覆蓋。
- v37 窗口內結果（Ping 問：軍師彈窗會不會重蹈出征窗口「結果被下層遮住」的覆轍——查證：#flash z-index 40 > #modal 9，醒目橫幅類訊息在彈窗上層可見；但 log() 的逐條結果寫進左下角 #log，被 #modal 全屏遮罩蓋住，採納後只能靠建議消失與否間接判斷，問題屬實）：advExec 執行前快照 FEEDN、執行後把新增 FEED 條目存入 ADVMSG，advPanel 在軍師頭像下渲染金色結果橫幅（比照立志 PERSMSG 模式）；advExecAll 聚合逐項結果（quiet 參數防逐條覆寫）；失敗分支（無可用武將等）改走 advSay 同步進橫幅；城池面板採納（無彈窗場景）則 flashSay 播報 ADVMSG。原則成文：命令的結果必須在下命令的窗口裡看得見（v35 出征 atkMsg、v37 軍師 ADVMSG）。test44 48 項。補記教訓：help 文案替換的錨點「軍師進言（v36）：」先命中了引擎註釋行（同文案兩處），\n 把註釋截斷成裸代碼——錨點要帶幫助文案獨有的後綴再替換。
- v36 軍師進言（Ping 定版：完整版但每勢力只一位軍師）：狀態 ADVR{勢力:武將idx}（注意 ADV 已被兵種相剋矩陣占用，軍師狀態必須叫 ADVR；snapshot 存 ADVR、load 還原）。advOf(f) 懶任命＝全勢力最高智（同分比政）；advPanel 面板（頂欄「🪶 軍師」按鈕）列大勢＋每城建議＋採納鈕＋採納全部（只自動跑內政類，出征/輸送/外交跳過待單獨確認）；選城時右側面板也嵌該城前 2 條進言（ADVCITY 註冊表，與面板 ADVLIST 分開防索引串擾）。advIssues 按優先級偵測：民心<30 巡察(100)、強敵 1.5 倍壓境徵兵(92)、糧荒輸送/巡察(90/88)、忠誠<45 賞賜(70)、在野人才登用(66)、出征機會(58)、薄兵徵兵(52)、低民心敵城流言(48)、農<45/商<45、無事委任(12)。品質分級 advQuality=智+特性（臥龍/神算+12、鬼才+8、毒士+4），挑選用 advHash(turn:city:advisor) 確定性雜湊（不消耗遊戲 RNG）：≥88 取真前 2；70+ 前 2 但 30% 換第 3；52+ 優先級打亂；<52 有 45% 出 advBadIdea 餿主意（攻最強鄰城、語氣自信）。advExec 路由既有系統：cmd→cmdDo（自動挑該城最高政未行動者）、reward/recruit（doRecruit 直呼）/strat（doTarget，流言已是往返制）/attack（開出征窗待確認）/transport（開輸送窗並預填糧量）/deleg/delegAll/dip。主動進言 advAlertCheck 掛在 show() 的 turn 變化鉤子：敵軍 AR 逼近我城、存糧<一月軍糧 → flashSay 急報（ADVQ 節流）。立志模式無軍師。SGS.advise()＋act {type:advisor,action:appoint,officer:名}。test43 42 項。
- v35 三項實測修正：部隊/輸送詳情改右側面板（selArmy/selDl 狀態＋armyHTML/dlHTML，show() 優先渲染、點城池或 armyBack 返回；兵種名用 U[ar.u]——ar.u 是數字索引，舊彈窗直接印 ar.u 在真實對局會顯示數字）；流言改移動成本制（doTarget rumor 分支派武將潛行：o.mv＋o.msn={t:rumor,to,home,dist}，到達 tick 在易主判定前攔截 msn→rumorResolve 擲成功率→設返程 mv；不可對本勢力（既有守衛）、可對任何他城（含同盟/停戰，跳過 hostileOk）、不限相鄰（clickCity far 名單＋draw 高亮＋hint 文案同步）；SGS 計略走同一 doTarget 故 agent 流言也改為往返制）；出征窗口內反饋（atkMsg 區＋atkFoodChk：atkPaint/atkTroops 即時標紅兵糧需數並寫明缺糧原因，atkGo 缺糧時不關窗、窗口內報錯；金不足降級計略改在 launch 後 flashSay）。test42 33 項（流言派遣/抵達/返程/自城拒絕/同盟可流言＋缺糧攔截/足糧出擊）；test41 改面板斷言。
- v34 v39 成就感全套：頂欄常駐爵位＋統一進度（progTxt 併入 #date 行，格式緊湊「👑亭侯 🏯 n/N（統一x%）」——頂欄寬度有限勿加長）；爵位階梯 TT 按據城數（門檻以 C.length/24 縮放，州牧→亭侯→縣侯→郡公→國公→王→皇帝），titleCheck 每月在 runMonth 掛鉤執行（首次呼叫僅同步基線 TITLEBASE 不慶典），晉升走 banner＋flashSay＋史冊，摘要加金色晉爵段（PROMO），登基以專屬儀式彈窗取代當月摘要；命名戰役掛在 battle() 攻陷分支與 surrenderCity——「○○之戰」入 chronicle（攻方兵力 n 對守軍 to.troops 當時值），以少勝多（n<守軍×0.7）另有大捷 flashSay；跨局統計存 localStorage sg_stats_v1（caps/falls 在攻陷點累加、peakGold/peakTr/wins 在 ach2Check 更新，wins 靠 WCF 防重複計數），分級成就 ACH2 六項（銅銀金鑽）存 sg_ach2_v1，openAch 追加分級段；結識名將存 sg_met_v1（ach2Check 每月掃描 o===me 或 found）；📚 圖鑑 openAtlas（寶物狀態取 TR，配戴者勢力可能為 -1 在野需防呆；名將門檻為任一屬性 ≥92）；📈 消長 openHist（HIST 每月在 runMonth 掛鉤 push scoreOf 快照，上限 240，存檔攜帶 TITLELV/HIST/WCF）；SGS factions 帶 title。test24 的「stratagem RESULT flashes」在 v38 原始碼同樣偶發失敗（計謀 RNG），非回歸。
v40 版面重整（純 CSS，</style> 前單一整合區塊，cascade 最後勝出）：四角定位——#crest 左上固定寬 356、#top 頂中置中圓角矩形（max-width min(520px,100vw-652px)，日期 flex 独占一行置中）、#portrait 右上 200、#sys 左列 300（top 仍由 sysFitTop 動態給）、#log 左下 400×27dvh、#side 右下 360、#legend 底中（left:436/right:396 夾在 log 與 side 之間，可換行）；全部面板統一 border .30 金／radius 14／同一漸層與陰影，並以 outline:none!important 拔掉歷代疊加的 outline 描邊。兩個實測教訓：(1) #top 寬度由 max-content 決定，置中後仍會撞左角面板——必須用 max-width 把它關進中央自由區（crest 右緣＋16 ≤ pill 左緣）。(2) #sys 是 flex column＋wrap，內容高超過 max-height 時 active page 會「換欄」跑到分頁列右邊被裁——修法 flex-wrap:nowrap＋.sysPage.on{flex:1 1 auto;min-height:0;overflow-y:auto} 讓頁內捲動。量測法同 v39.1（dump-dom＋getBoundingClientRect 注入 pre）。headless 視口高比 window-size 少 ~99px，底部錨定元素 y 值需按此理解。
v39.1 頂欄重疊修復：#crest 寬度由內容驅動（舊有 max-width:44vw），兵糧數字變大時可達 ~500px，壓住固定 left:472px 的 #top 膠囊並遮住日期行首（實測 crest 右緣 511 > date 左緣 489，「190」被吃掉）。修法：#crest{max-width:452px}＋子層 min-width:0 讓 .sub 換行；日期行改由 #date{flex:1 1 100%;text-align:center} 獨占一行置中；爵位＋統一進度自 #date 行移入 updCrest 的第二條 .sub（progTxt().trim()）。量測以 headless Chromium --dump-dom＋getBoundingClientRect 注入 pre 讀回（python playwright 在此環境 import 失敗，用此法替代）。
部隊資訊＋真人行動紀錄：地圖部隊標記（軍/圍）與輸送標記（運）可點（armyInfo/dlInfo：將領、兵力、兵種、陣形、士氣、路線、剩餘月數／押運金糧兵）。錄影原本只錄 Agent 指令（recAct 只掛在 SGS dispatch）——新增 recHuman 掛在真人入口 cmd/persDo/dipAct/capAct，並以 AGENTMODE/DEMO/CTRL[me]==='human' 把關，避免把 Agent/觀戰的動作誤記為真人（test37 曾因此多出 2 條）。匯出：「紀錄」分頁新增 📼 匯出紀錄（JSON 全量，analyze.py 相容）與 📜 匯出戰報（replayText() 生成 Markdown：按月結算＋戰報＋你的指令）。存檔＝狀態，紀錄＝全程流水，兩者不同。test41 21 項。
