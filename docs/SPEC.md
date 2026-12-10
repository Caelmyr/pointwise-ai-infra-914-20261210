# 教具柜台操作契约

各记录使用小写英文字母开头的 ID。日期内时间为整数分钟。概率写成 `{"n":3,"d":4}`，分母介于 1 和 10000，分子非负且不大于分母。内部以精确分数保留入参和每个概率格。颜色为 `amber/blue/green/rose`。

## 试架和报告

`open` 收 `{run,title,expected}`，`shard` 收 `{run,shard,slots}`。`slots` 为记录或 `null`，实物记录有 `scan/pane/color/opportunity`。`pane` 是该试架的原片实物号，可有多个 `scan` 扫描记录。相同试架内同一实物的色号和机会必须一致，扫描不得指向另一原片。不同报送的空位不参与概率。`layout` 查分片容量，`panes` 查原片，`aliases` 查每片扫描号。`estimate` 收 `id/run`，`projection` 读取已存报告，`chance` 读取至少所需数量的机会，`acceptance` 核对指定排产线。`load` 收 `racks` 数组，每项提供 `book/shards/estimate`。

## 底座、订单、验片

`base` 收 `base/label/windows/quantity`，窗格数为 2 或 3。`spare` 收 `spare/color/witness/glass`，`glass` 是已独立验收的原片号。`booking` 收 `order/run/classroom/minimum_chance`。`quote` 与 `schedule` 的首参数含 `plan/order/estimate/base/spare`，`spare` 可为 `null`。`quote` 查排产推荐和材料是否可占用。`schedule` 可选第二参数作为人工复核凭据 `{worker,reason}`，越过现有名义模型排产线时必须保存这张凭据。`stock` 查已持有和已出库的底座，`spare-status` 查备用片是否已占用或已出库。

`inspect` 收 `run/scan/operator/minute/result`；`result` 为 `clear` 或 `returned`。`inspect-many` 收一整组见证。`probe [run,pane,minute]` 查同一实体已收到的验片结论和冲突；`candidates` 列截至所给分钟已得到一致通过的原片。

## 配盒和领用

`pack` 收 `plan/box/scans/minute/packer`。实际到达的合格扫描证据应覆盖需要从本批拿的片数，装盒只使用排产计划所指定的备用片。`sealed` 查封好盒的窗件、扫描记录或备用证书，`insert` 生成打印给教师的窗格卡。`pickup` 收 `box/teacher/minute/seal`，教师提交实际盒签；`receipt` 查已领回件。`view [box,teacher,slot]` 读实际第几格和下一格，`series [box,teacher,start,turns]` 读连续转动时实际可见的入盒窗片。接口结构化报错并返回 HTTP 404、409 或 422。
