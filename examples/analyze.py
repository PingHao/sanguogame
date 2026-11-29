#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
三國志 Lite — 對局錄影復盤（零依賴）

讀 v31 錄影 JSON（SGS.record() / 橋 {"cmd":"record"} 取得，或 league.py 存的
examples/records/*.json），印出文字復盤：每月勢力消長、易主的城、關鍵戰報、
各勢力下令統計。Agent 也可直接讀 JSON 自行分析——欄位：
  events[0] {k:'start', seed, sc}
  {k:'act', turn, f, a:{type,cmd,officerName,cityName,targetName,...}, ok}
  {k:'month', turn, scores:[{n,score,cities}], owners:[每城勢力], troops:[每城兵力], feed:[當月戰報]}

用法：python3 examples/analyze.py <record.json>
"""
import json, sys
from collections import Counter

FN = ['魏', '蜀', '吳', '自立']
KEY = ('⚔', '🏯', '🔥', '💀', '📜', '🌐', '🏆', '陷落', '攻陷', '破城', '結盟', '會盟')


def main(path):
    rec = json.load(open(path, encoding='utf-8'))
    evs = rec.get('events', [])
    print(f"📼 復盤：劇本 {rec.get('sc')}，種子 {rec.get('seed')!r}，共 {len(evs)} 條事件")
    months = [e for e in evs if e['k'] == 'month']
    acts = [e for e in evs if e['k'] == 'act']
    prev_owners = None
    for m in months:
        sc = '｜'.join(f"{s['n']} {s['score']}（{s['cities']}城）" for s in m['scores'])
        print(f"\n— 第 {m['turn']} 月結算：{sc}")
        if prev_owners is not None:
            flips = [(i, prev_owners[i], o) for i, o in enumerate(m['owners']) if o != prev_owners[i]]
            for i, a, b in flips:
                print(f"  🔀 城 #{i} 易主：{FN[a]} → {FN[b]}")
        prev_owners = m['owners']
        hot = [t for t in m.get('feed', []) if any(k in t for k in KEY)]
        for t in hot[:6]:
            print(f"  {t}")
    print("\n— 下令統計：")
    by_f = Counter(a['f'] for a in acts)
    for f in sorted(by_f):
        cmds = Counter((a['a'] or {}).get('cmd') or (a['a'] or {}).get('type') or '?' for a in acts if a['f'] == f)
        bad = sum(1 for a in acts if a['f'] == f and not a['ok'])
        top = '、'.join(f"{k}×{v}" for k, v in cmds.most_common(5))
        print(f"  {FN[f]}：共 {by_f[f]} 令（失敗 {bad}）— {top}")
    if months:
        top = months[-1]['scores'][0]
        print(f"\n🏁 最終（第 {months[-1]['turn']} 月）：{top['n']} 領先，{top['score']} 分，{top['cities']} 城")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])
