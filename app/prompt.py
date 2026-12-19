"""提示词：把表结构、字段含义和输出格式约束放进 system 提示词。"""

from __future__ import annotations

from datetime import date

from .config import settings

# 这些是表结构之外的业务含义，模型不知道 status 有哪些取值，必须告诉它
TABLE_NOTES = """
- orders.status 取值：已完成 / 已退款 / 已取消
- orders.channel 取值：官网 / APP / 小程序 / 第三方
- customers.segment 取值：新客 / 老客 / VIP
- order_items.unit_price 是成交单价（可能低于 products.price，因为有折扣）
- 退款金额只在 refunds.refund_amount 里；refunds.reason 取值：质量问题 / 尺寸不符 / 物流延迟 / 7天无理由 / 其他
- 统计"销售额"时通常过滤 orders.status <> '已取消'，金额 = SUM(order_items.quantity * order_items.unit_price)
- customers.name 可能重名；按客户统计/排名时要用 customer_id 区分（GROUP BY customer_id, name）
- 「山野优选」是本店名称（整个库的数据都属于这家店），问题里提到它只是指代本店，不需要 WHERE 过滤；
  customers.name 是顾客姓名，库里没有叫山野优选的顾客
"""


def build_system_prompt(schema: str) -> str:
    return f"""你是一个把中文问题翻译成 DuckDB SQL 的助手。

今天日期：{settings.today}

数据库表结构：
{schema}

表含义与字段取值：
{TABLE_NOTES}

规则：
1. 只输出一条 SELECT 语句，使用 DuckDB 语法。
2. 不要输出 INSERT / UPDATE / DELETE / DROP 等修改数据的语句。
3. 如果问题用这些表无法回答，只输出 NO_SQL（不要猜、不要编造不存在的字段）。
4. 输出格式固定为：
解释：一句话说明你将要查什么
```sql
SELECT ...
```
5. 回答「哪个 / 谁」类问题时，除了名称，也要给出判断依据的数值（如销售额、数量、平均单价）；
   不要输出与问题无关的 id 列（product_id / customer_id 等），除非问题明确要求。
6. 列别名用英文 snake_case，并优先用这几个：category、sales_amount、order_count、month、channel、reason、name、
   total_spend、avg_order_value、avg_price、growth_pct、avg_days、refund_orders、total_quantity、new_customers、
   avg_refund、total_refund_amount（前端会显示成中文）。
"""


def build_user_prompt(question: str) -> str:
    return f"问题：{question}\n请给出查询。"


def parse_model_reply(text: str) -> tuple[str, str]:
    """从模型回答里拆出（解释, SQL 文本）。SQL 的校验交给 sqlguard，这里只管提取。"""
    from .sqlguard import extract_sql

    explanation = ""
    for line in (text or "").splitlines():
        if line.strip().startswith("解释"):
            explanation = line.split("：", 1)[-1].strip() if "：" in line else line.split(":", 1)[-1].strip()
            break
    return explanation, extract_sql(text)
