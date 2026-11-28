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
