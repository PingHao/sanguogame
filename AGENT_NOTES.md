# AGENT NOTES — 三國志 Lite（单文件 HTML 策略游戏）
> 当前版本：v9（`sangokushi_lite_zh_v9.html`）。界面语言为繁体中文，代码注释与本文为简体。接手前先读本文。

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

## 8. 平衡现状（150 场 AI 对战，普通难度，胜率 魏/蜀/吴）
- 190年：36/45/19；200年：66/18/16；208年：53/37/10。
- 目标：190 年≈各 1/3；200/208 年魏≈50%、蜀吴各≈25%。200 年魏仍偏强、208 年吴偏弱。
- 注意 AI 对 AI 的结果不等于真人体验。

## 9. 更新日志

### v9（当前）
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
