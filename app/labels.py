"""展示层列名翻译。

模型按 SQL 习惯起英文别名（category / sales_amount …），直接显示给看报表的人不友好。
这里只影响接口返回的 display_columns（前端表头、图表用），不改 SQL 也不改评估。
"""

from __future__ import annotations

COLUMN_LABELS = {
    "category": "品类",
    "product_name": "商品名称",
    "customer_name": "客户名称",
    "name": "名称",
    "region_name": "地区",
    "province": "省份",
    "channel": "渠道",
    "month": "月份",
    "year": "年份",
    "status": "状态",
    "segment": "客户分群",
    "reason": "退款原因",
    "signup_date": "注册日期",
    "order_date": "下单日期",
    "refund_date": "退款日期",
    "sales_amount": "销售额（元）",
    "sales": "销售额（元）",
    "total_sales": "销售额（元）",
    "total_sales_amount": "销售额（元）",
    "amount": "金额（元）",
    "total_amount": "金额（元）",
    "total_spend": "累计消费（元）",
    "total_spent": "累计消费（元）",
    "total_quantity": "销量（件）",
    "avg_order_value": "客单价（元）",
    "avg_price": "平均成交单价（元）",
    "avg_unit_price": "平均成交单价（元）",
    "avg_refund": "平均退款金额（元）",
    "avg_refund_amount": "平均退款金额（元）",
    "total_refund": "退款金额（元）",
    "refund_amount": "退款金额（元）",
    "total_refund_amount": "退款金额（元）",
    "refund_orders": "退款订单数",
    "growth_pct": "环比增长（%）",
    "growth_rate": "环比增长（%）",
    "avg_days": "平均间隔（天）",
    "order_count": "订单数",
    "orders": "订单数",
    "order_cnt": "订单数",
    "order_id": "订单编号",
    "customer_id": "客户编号",
    "product_id": "商品编号",
    "new_customers": "新增客户数",
    "new_customer_count": "新增客户数",
    "n": "数量",
    "cnt": "数量",
    "count": "数量",
    "quantity": "数量",
    "unit_price": "成交单价（元）",
    "price": "售价（元）",
    "cost": "成本（元）",
}


def display_columns(columns: list[str]) -> list[str]:
    """英文字段名 → 中文展示名；不认识的字段原样返回。"""
    return [COLUMN_LABELS.get(c.lower(), c) for c in columns]
