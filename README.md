# 万花筒体验盒工作台

## 本机运行

在本目录使用 Python 3.11。普通示例登记试架，做排产、录验片、装盒和教师领盒，再依序读教具的三个转动位置。

```bash
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
python -m unittest discover -s tests -v
python -m prismbench demo
python -m prismbench bench --rounds 80 --panes 33
python -m prismbench fault-replay --cases 128 --seed 103
```

`bench` 测试一个等概率工作架的完整预测，输出吞吐、p95 和 Python 分配峰值。`fault-replay` 对比试架顺序、概率质量、期望和零命中条件。

## 登记和装盒

`--db 文件` 可把彩窗批次隔离到不同库。`load` 导入由多个分片组成的试架表。`desk` 使用动作名和 JSON 参数数组，也可用 `@文件名` 读入数组。

```bash
python -m prismbench --db var/show.sqlite load fixtures/showcase.json
python -m prismbench --db var/show.sqlite desk chance '["showcase-estimate",2]'
python -m prismbench --db var/show.sqlite desk aliases '["showcase","pane-a"]'
python -m prismbench desk receipt '["first-box"]'
```

样例 `routine` 是统一验片机会，`showcase` 和 `even` 给两份质检机会录入表。`fixtures/showcase-assembly.json` 提供对应课堂的底座与备用片、两份候选指令及验片回报。每个课堂订单只能预约一份装盒计划。

## HTTP 柜台

```bash
python -m prismbench serve
curl -fsS http://127.0.0.1:19320/healthz
curl -fsS http://127.0.0.1:19320/routes
curl -fsS http://127.0.0.1:19320/api/receipt -H 'Content-Type: application/json' -d '["first-box"]'
```

共用数据库可读取已经装好的普通课盒。所有业务调用采用 JSON 数组参数。见 [操作契约](docs/SPEC.md) 和 [工作台设计](docs/DESIGN.md)。

## Compose 部署

```bash
docker compose up --build -d
docker compose exec app python -m prismbench --db /state/kits.sqlite demo
curl -fsS http://127.0.0.1:19320/healthz
docker compose down
```
