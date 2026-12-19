# 问数 · Chat BI

用一句中文提问，就能查询一个电商店的经营数据：模型会生成 SQL（先经过语法树安全校验），DuckDB 只读执行，
页面直接给出结论、中文表头的图表和表格（SQL 默认折叠，给想核对的人看）。

> ⚠️ **演示数据**：数据库不是真实公司数据，而是 `scripts/generate_data.py` 用 `random`（固定种子 42）
> 生成的模拟电商数据（故事里的店名叫「山野优选」）。它用来看“问数”这个产品怎么工作，不代表任何真实经营情况。

![首页](docs/screenshots/home.png)
![结果](docs/screenshots/result.png)

## 能做什么

- 问：*2026 年 10 月，山野优选哪三个品类的销售额最高？* → 自动写 `JOIN + GROUP BY + ORDER BY` SQL → 柱状图 + 表格
- 问：*2026 年每个月有多少订单？* → 月份做维度 → 折线图
- 问：*各类退款原因的退款金额是多少？*、*累计消费最高的客户是谁？*
- 问数据里没有的东西（如“库存还有多少？”）→ 模型输出 `NO_SQL`，页面明确拒答
- 模型生成的 SQL 执行报错（字段名错、语法错）→ 把报错信息带回去让它重写，最多 3 轮
- 结果列名是英文时，接口返回 `display_columns` 翻译成中文（品类 / 销售额（元）…），不改 SQL 也不改评估

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | Python · FastAPI · DuckDB（嵌入式分析库，只读连接） |
| SQL 安全 | sqlglot 解析语法树（AST），不是字符串匹配 |
| 模型 | DeepSeek `deepseek-chat`（OpenAI 兼容接口） |
| 前端 | React 18 · TypeScript · Vite · ECharts（按需引入） |
| 测试 | pytest（29 个用例）· GitHub Actions |

## 快速开始

```bash
# 1) 安装依赖（Python 3.10+）
pip install -r requirements.txt

# 2) 生成样例数据库（固定随机种子，数据可复现）
python scripts/generate_data.py

# 3) 配置模型
copy .env.example .env      # 填入 DEEPSEEK_API_KEY；没有 key 可设 MOCK=1

# 4) 先不花钱地验证后端（命令行）
python scripts/ask_cli.py "2026 年 10 月销售额最高的三个品类是哪些？"

# 5) 构建前端（需要 Node 18+）
cd web && npm install && npm run build && cd ..

# 6) 启动，打开 http://127.0.0.1:8000
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

开发时前端可以单独跑：`cd web && npm run dev`（5173 端口，`/api` 已代理到 8000）。

也可以直接在浏览器地址里带问题：`http://127.0.0.1:8000/?q=哪个地区的订单总数最多（包含已取消订单）？`

## 数据

**数据来源：本项目自己生成的模拟数据，不是真实经营数据。** `scripts/generate_data.py` 用 `random`（SEED=42）
生成 6 张表（共约 1.8 万行），每次生成结果完全一样，所以评估集的标准 SQL 和答案也稳定。页面顶部也会显示
「演示数据 · 山野优选电商（脚本生成，非真实经营数据）」的提示。

| 表 | 行数 | 备注 |
|---|---:|---|
| regions | 8 | 地区（region_name）与省份 |
| customers | 400 | 注册日期、分群（新客 / 老客 / VIP）；**姓名可能重名** |
| products | 36 | 6 个品类 × 6 个商品，含 price / cost |
| orders | 5000 | 2025-01-01 ~ 2026-11-30，状态（已完成 / 已退款 / 已取消）、渠道 |
| order_items | 12476 | 成交单价 `unit_price`（可能低于 product.price） |
| refunds | 502 | 退款日期、金额、原因 |

这些**业务含义**（状态取值、销售额口径等）写在 `app/prompt.py` 的 `TABLE_NOTES` 里，和表结构一起喂给模型。

## 一条 SQL 是怎么安全执行的

```
问题
  → prompt.py   表结构 + 字段取值说明 + 今天日期 + 输出格式约束
  → llm.py      调 DeepSeek，要求输出「解释 + ```sql 代码块```」
  → sqlguard.py 用 sqlglot 解析成语法树：
                    ✓ 只能一条语句
                    ✓ 顶层只能是 SELECT（含 CTE / UNION / 子查询）
                    ✓ 表名必须在 6 张表白名单内（CTE 名除外）
                    ✓ 不允许跨 schema（information_schema 等）
                    ✓ 拒绝 read_csv() 等表函数 / '文件.csv' 字符串表
                    ✓ 不管模型写没写 LIMIT，统一在外层再包一层 LIMIT 200
  → db.py        只读连接执行；超时 5s 用 duckdb.interrupt() 打断；最多返回 200 行
  → 出错？       把错误信息带回给模型重写（最多 3 轮）；仍然失败就返回错误
```

关键设计：**只读连接 + 语法树校验 + 行数上限 + 超时** 四层是互相独立的，任何一层被绕过还有下一层。

## 评估：执行准确率

`eval/questions.jsonl` 有 20 条问题（18 条可答 + 2 条不可答），每条可答题配一条标准 SQL。

```bash
python eval/run_eval.py     # 结果写到 eval/report.json
```

比较方法：用标准 SQL 和系统生成的 SQL 各执行一次，**比较结果集**（数字四舍五入到 2 位；
列名/列序/多带的 id 列用宽松口径处理）。

| 指标 | 结果 |
|---|---:|
| 严格执行准确率（列完全一致） | **18/18** |
| 宽松准确率（允许多带列 / 四舍五入） | **18/18** |
| 不可答问题拒答率 | **2/2** |
| 平均耗时 | ≈ 1.1 秒/题 |

评估过程中真实出现过的问题（已修）：

1. **第一次 12/18**：翻失败用例发现不是答错，是比法太严——模型多带 `product_id` 列、金额没 `ROUND`。
   → 评估口径改为四舍五入到 2 位 + 宽松比较；提示词补充「回答哪个/谁时同时给数值，不要多余 id 列」。
2. **客户重名**：按 `customers.name` 分组会把两个同名客户算成一个人。
   → 表说明补一句「按客户统计要用 customer_id 区分」。
3. **题目有歧义**：「各品类销售额排名前三」被理解成每个品类内部排名；「订单最多」到底含不含已取消？
   → 问题改成「销售额最高的三个品类」「订单总数最多（包含已取消订单）」。
4. **「平均成交单价」两种算法**：简单平均 `AVG(unit_price)` 与按销量加权
   `SUM(quantity*unit_price)/SUM(quantity)` 都能讲通；业务上加权更有意义。
   → 标准改为加权口径，问题写明「（按销量加权）」。之前简单平均的 gold 是 573.39，加权后 575.5。
5. **加了店名反被当成姓名**：示例问题写「山野优选哪三个品类…」后，模型加了 `c.name='山野优选'`，查出 0 行。
   → 表说明补一句「山野优选是本店名称，不是客户名，不需要过滤」。

> ⚠️ 18/18 只说明这 20 条题（我们自己的数据、自己的措辞）能答对，**不代表泛化能力**。
> 题目在失败后有改清楚措辞，属于「按评估结果迭代」的过程。后续可以加更难的问题（多步计算、时间对比、
> 含糊问题澄清）来测真正上限。

## 目录

```
chat-bi/
├── app/
│   ├── config.py     .env 读取、限额、口令
│   ├── db.py         DuckDB 只读连接 / 表结构描述 / 带超时的查询
│   ├── sqlguard.py   AST 级 SQL 安全校验
│   ├── prompt.py     提示词与输出解析
│   ├── llm.py        DeepSeek 调用（MOCK 模式用于无 key 测试）
│   ├── ask.py        主流程：生成 → 校验 → 执行 → 重试
│   └── main.py       FastAPI 接口 + 访问口令 + 托管前端
├── scripts/
│   ├── generate_data.py   生成样例库
│   └── ask_cli.py         命令行版
├── eval/
│   ├── questions.jsonl    20 条评估集
│   ├── run_eval.py        执行准确率评估
│   └── report.json        最近一次结果
├── tests/                 29 个 pytest 用例
├── web/                   React + TS + Vite 前端
└── .github/workflows/ci.yml
```

## 部署（腾讯云 Ubuntu）

```bash
mkdir -p /home/ubuntu/chat-bi
# 上传项目后：
cd /home/ubuntu/chat-bi
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/generate_data.py
# .env 里设置 DEEPSEEK_API_KEY 和 ACCESS_TOKEN
```

systemd 服务（`/etc/systemd/system/chat-bi.service`）：

```ini
[Unit]
Description=Chat BI
After=network-online.target

[Service]
WorkingDirectory=/home/ubuntu/chat-bi
EnvironmentFile=/home/ubuntu/chat-bi/.env
ExecStart=/home/ubuntu/chat-bi/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

开启访问口令后，用 `http://<服务器IP>:8001/?token=<口令>` 打开（会种 HttpOnly cookie，随后正常使用）。
**不要把口令写进公开的 README。**

## 已知限制

- 只支持单轮问答，没有多轮上下文（追加问题如「那 9 月呢？」需要重说完整问题）
- 没有澄清机制：问题含糊时模型可能自行假设一个口径
- 评估集只有 20 条，且是本项目自造的数据
- 前端图表是简单规则挑的（1 维度 + 数值列 → 柱状/折线），复杂结果只给表格
- 未做用户系统 / 查询历史持久化（刷新页面即丢）
