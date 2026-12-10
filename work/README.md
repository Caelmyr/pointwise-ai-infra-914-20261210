# 彩窗轮换演练记录与复现脚本

本目录是本次“分片成功数预测修复 + 体验盒交付 + 装盒边界”演练的操作脚本、
生成的变体清单和逐步证据。产品代码在 `../src/prismbench`，测试在 `../tests`。

所有命令均在仓库根目录 `/workspace` 执行，仅用 Python 3.11 标准库。

## 结论速览

| 试架 | 实物数（去扫描别名/空位后） | 各计数概率 P(0..4) | P(≥2) | 对 7/10 门槛 | 真实排产入口决定 |
|---|---:|---|---:|---|---|
| `showcase`（3/4, 3/4, 1/4, 1/4，`pane-a` 有 `scan-a`/`scan-a-return` 两扫描） | 4 | `9/256, 15/64, 59/128, 15/64, 9/256` | **187/256 ≈ 0.7305** | 达到 | `schedule day-plan` 免复核成功，`quote.recommendation=queue` |
| `even`（四个 1/2） | 4 | `1/16, 1/4, 3/8, 1/4, 1/16` | **11/16 = 0.6875** | 未达到 | `schedule` 抛 `yield`（CLI 退出 2；HTTP 422），须存人工复核凭据才能越线 |
| `routine`（三个 3/4，demo 普通课） | 3 | `1/64, 9/64, 27/64, 27/64` | 27/32 | 达到 | `demo` 全流程通过 |

旧引擎把机会取平均（showcase 与 even 的平均都是 1/2）再套 `Binomial(4,1/2)`，
两份材料都得到 `11/16`、同一排产结论；修复后按实物逐片精确卷积，两份决定分开。

## 复现步骤

```bash
cd /workspace
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1

# 0) 全部 59 个测试（含新增的精确分布、变体不变性、双扫描边界用例）
python3 -m unittest discover -s tests

# 1) 先用 demo 跑通统一机会的普通课（routine：登记→排产→验片→装盒→领盒→转窗）
rm -f var/demo.sqlite*
python3 -m prismbench --db var/demo.sqlite demo

# 2) 导入 showcase 与 even 两份对照试架到主柜台库
rm -f var/show.sqlite*
python3 -m prismbench --db var/show.sqlite load fixtures/showcase.json
python3 -m prismbench --db var/show.sqlite load fixtures/even.json
python3 -m prismbench --db var/show.sqlite desk chance '["showcase-estimate",2]'  # {"n":187,"d":256}
python3 -m prismbench --db var/show.sqlite desk chance '["even-estimate",2]'      # {"n":11,"d":16}
python3 -m prismbench --db var/show.sqlite desk acceptance '["showcase-estimate",4,{"n":7,"d":10}]'

# 3) 用 fixtures/showcase-assembly.json 在同一个 showcase 决定下完成一盒
#    （脚本内 35 项断言：宽计划 quote/schedule、5 份验片、装三窗常设盒、
#     教师 lu 领取、series 实读、底座/备用件扣账、even 同入口被拒）
python3 work/run_main_lesson.py

# 4) showcase 四种重导形状进入新库 var/variants.sqlite 并逐项比对
python3 work/make_variants.py
rm -f var/variants.sqlite*
for f in fixtures/showcase.json work/manifests/show-one.json \
         work/manifests/show-shuffle.json work/manifests/show-gaps.json \
         work/manifests/show-dup.json; do
  python3 -m prismbench --db var/variants.sqlite load "$f"
done
python3 work/verify_variants.py   # 五个 run 的分布/实物数/门槛/quote 必须全部相同

# 5) 装盒边界：新柜台库 var/boundary.sqlite
python3 work/run_boundary.py      # 17 项断言（脚本会自建/重建该库，内含一次重开）

# 6) 进程级重开：读回原交接，原样重送同一装盒操作，确认只扣一次
python3 -m prismbench --db var/boundary.sqlite desk receipt '["open-day-box"]'
PACK='[{"plan":"day-plan","box":"open-day-box","scans":["scan-a","scan-b"],"minute":16,"packer":"xu"}]'
python3 -m prismbench --db var/boundary.sqlite desk pack "$PACK"   # 返回同一 seal
python3 -m prismbench --db var/boundary.sqlite desk stock '["studio"]'          # used=1
python3 -m prismbench --db var/boundary.sqlite desk spare-status '["demonstrator"]'  # used
python3 -m prismbench --db var/boundary.sqlite desk packing-totals '["showcase"]'  # packed=1
```

HTTP 柜台可选验证：`python3 -m prismbench --db var/show.sqlite serve` 后
`POST /api/chance`、`POST /api/schedule`（even 返回 422 `yield`）、
`POST /api/receipt`、`POST /api/series`，完整记录见 `transcripts/35-http-walk.txt`。

## 交付选择

订单 `open-day` 只交一盒，选择 **宽方案 `day-plan` + `studio` 三窗常设底座 +
已确证备用片 `demonstrator`（rose，玻璃原片 `spare-rose`，证书 `certificate-a`）**：

- 第 1 格：amber `pane-a`，来源扫描 `scan-a`（`scan-a-return` 是同一实物的别名，只贡献一次）
- 第 2 格：blue `pane-b`，来源扫描 `scan-b`
- 第 3 格：rose `spare-rose`，来源备用证书 `certificate-a`

验片结果：`scan-a`/`scan-a-return`/`scan-b` clear；`scan-c`、`scan-d` returned，
故实际只有两枚待验窗合格，与装盒所用一致。两窗便携方案（`portable`，不用备用片）
仅做了 `quote` 对照，未排产、未交付；`portable` 底座库存保持 `free=1`，
而 `studio` 底座 `used=1`、`demonstrator` 备用片 `status=used`。

## 边界验证要点（var/boundary.sqlite）

1. 新柜台先只录同一实物 `pane-a` 的两份合格扫描 `scan-a`（minute 10）与
   `scan-a-return`（minute 11），用 `scans=["scan-a","scan-a-return"]` 尝试装
   原本需要两枚不同待验窗的 `day-plan` 盒 → 服务以 `duplicate-pane` 拒绝（HTTP 422）。
2. 拒绝发生在封盒/扣件之前：无 `boxes` 记录、`sealed open-day-box` 为 missing；
   `studio` 底座仍 `allocated=1, used=0`，备用片仍 `held`，`packing-totals.packed=0`，
   `scan-a` 未被任何盒消耗。
3. 重开服务（新 `BenchService`/新进程）后预占仍在；补录 `scan-b` clear（minute 12），
   同一计划用 `["scan-a","scan-b"]` 成功装盒、教师 `lu`（minute 18）领取并实读三格。
4. 再次重开后 `receipt` 读回同一交接（seal 一致）；原样重送同一 `pack` 返回同一封盒，
   `studio used=1`、`packed=1`，没有第二次扣账。

## 证据索引（transcripts/）

- `01-demo.json`：demo 普通课完整返回（投影/计划/盒回执/轮转/库存）
- `02..12-*`：showcase/even 导入、chance、acceptance、projection、rack 对照、别名、layout
- `13-variants-check.json`：四种重导形状与规范 showcase 的逐项比对结果
- `14-main-lesson.json`：主课 35 项检查的完整轨迹
- `15..27-*`：CLI 领盒回执、逐格 view、series、光路、窗格卡、来源证据、库存/备用件/托管
- `28-boundary.json`：边界脚本 17 项检查与失败前后状态
- `29..34-*`：进程重开后的回执读回、幂等重放封盒、库存与轮转
- `35-http-walk.txt`：HTTP 柜台实测（含 even 排产 422）
- `36-cli-schedule-even.err`：CLI 排产 even 的 `yield` 拒绝（退出码 2）
- `37-cli-schedule-showcase-replay.json`：showcase 排产决定快照（queue，无复核凭据）
- `load-variants-*.json`：五个新库导入回执

## 脚本

- `make_variants.py`：从 `fixtures/showcase.json` 生成四种重导清单到 `manifests/`
- `verify_variants.py`：打开 `var/variants.sqlite` 比对分布/实物数/门槛/quote
- `run_main_lesson.py`：对 `var/show.sqlite` 执行装配清单并断言（需先按上面步骤导入两份试架）
- `run_boundary.py`：自建 `var/boundary.sqlite` 并执行边界全流程与断言
