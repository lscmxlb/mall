# 演示数据归档

## 正式基线（一次全绿的重放结果）

- `demo_data_calls_20261117-000313.json` — 八条链一次性重放的完整请求/响应归档：**71 次调用，0 失败**
  顶层是数组，每项 `{chain, step, method, path, body, response, error}`；
  按 `chain` 字段分组即链 1..8 的执行轨迹。演示或回归怀疑数据被改时，先比对这个文件。
- `demo_data_trace_20261117-000313.txt` — 上面对应的逐步人读轨迹（每行一步，含单号），
  适合演示时对着讲「现在走到哪一步了」。

## 历史尝试（`_history/`，仅供追溯，不要用于演示话术）

六个中断前的半成品归档 + 一次冒烟接口遍历：

| 文件 | 说明 |
| --- | --- |
| `demo_data_calls_20261116-234232.json` / `..._trace_...txt` | 链 1-5 跑到一半，链 6 缺币种夹具 |
| `demo_data_calls_20261116-234410.json` | 链 6 补跑，报价/订单/开票通过 |
| `demo_data_calls_20261116-234658.json` | 链 7 POS 首跑，班次/收银/关班通过；链 1-4 部分接口 404（BUG-005） |
| `demo_data_calls_20261116-235714.json` | 修复后重试，链 6 因网络抖动失败一次 |
| `demo_data_calls_20261116-235813.json` | 链 6 再次失败（网络层 timeout）；`call()` 补重试后解决 |
| `demo_data_calls_20261117-000021.json` | 修复前最后一条失败链 7；`shifts/open` 响应结构改成 `{'shift':..,'summary':..}` 后通过 |
| `api_smoke_result_20261116-2241.tsv.bak` | 首轮 183 个 GET 端点冒烟遍历（两次运行合并的脏数据备份） |

## 接口响应快照

见 `../api/`：看板六接口 + 核心链列表接口 + 报表接口的实际响应体（含 BUG-001/003 现场）。

## 重放

```bash
cd ../            # docs/test/demo
python3 demo_data.py --chain 1,2,3,4,5,6,7,8 --out data
```

每次重放都会生成带当天日期的新单号（不覆盖旧数据），并落地一对 `demo_data_calls_*.json` + `demo_data_trace_*.txt`；
只有 **最后一次全绿** 的那对算当前基线，其余都只作历史参考。
