"""生成 Chat BI 用的电商样例库（DuckDB 文件）。

    python scripts/generate_data.py

特点：固定随机种子，每次生成的数据完全一样，所以评估集里的标准 SQL 和标准结果也稳定。
表共 6 张：regions / customers / products / orders / order_items / refunds。
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "smartshop.duckdb"
SEED = 42

REGIONS = [
    ("R01", "华东", "上海"),
    ("R02", "华东", "江苏"),
    ("R03", "华东", "浙江"),
    ("R04", "华北", "北京"),
    ("R05", "华北", "河北"),
    ("R06", "华南", "广东"),
    ("R07", "华中", "湖北"),
    ("R08", "西南", "四川"),
]

CATEGORIES = {
    "数码": ["蓝牙耳机", "机械键盘", "移动电源", "智能手表", "充电宝", "USB 集线器"],
    "家电": ["空气炸锅", "电饭煲", "吸尘器", "加湿器", "电风扇", "电热水壶"],
    "服饰": ["T 恤", "牛仔裤", "运动鞋", "外套", "卫衣", "帽子"],
    "美妆": ["口红", "面膜", "洁面乳", "防晒霜", "香水", "护手霜"],
    "食品": ["坚果礼盒", "咖啡豆", "曲奇", "绿茶", "巧克力", "燕麦片"],
    "家居": ["台灯", "收纳盒", "床品四件套", "香薰", "抱枕", "置物架"],
}

SURNAMES = "王李张刘陈杨黄赵吴周徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾肖田董袁潘于蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤"
GIVEN = ["伟", "芳", "娜", "敏", "静", "磊", "强", "洋", "艳", "勇", "军", "杰", "娟", "涛", "明", "超", "秀英", "霞", "平", "刚", "桂兰", "文", "辉", "建国", "玲", "鹏", "宇", "晨", "雪", "浩"]

CHANNELS = ["官网", "APP", "小程序", "第三方"]
STATUS_WEIGHTS = [("已完成", 0.85), ("已退款", 0.10), ("已取消", 0.05)]
REASONS = ["质量问题", "尺寸不符", "物流延迟", "7天无理由", "其他"]


def daterange(start: date, end: date) -> date:
    span = (end - start).days
    return start + timedelta(days=random.randint(0, span))


def weighted_choice(pairs):
    r = random.random()
    acc = 0.0
    for value, weight in pairs:
        acc += weight
        if r <= acc:
            return value
    return pairs[-1][0]


def main() -> None:
    random.seed(SEED)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = duckdb.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE regions(
            region_id VARCHAR PRIMARY KEY,
            region_name VARCHAR,
            province VARCHAR
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE customers(
            customer_id VARCHAR PRIMARY KEY,
            name VARCHAR,
            region_id VARCHAR,
            signup_date DATE,
            segment VARCHAR
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE products(
            product_id VARCHAR PRIMARY KEY,
            name VARCHAR,
            category VARCHAR,
            price DECIMAL(10, 2),
            cost DECIMAL(10, 2)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE orders(
            order_id VARCHAR PRIMARY KEY,
            customer_id VARCHAR,
            order_date DATE,
            status VARCHAR,
            channel VARCHAR
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE order_items(
            order_id VARCHAR,
            product_id VARCHAR,
            quantity INTEGER,
            unit_price DECIMAL(10, 2)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE refunds(
            refund_id VARCHAR PRIMARY KEY,
            order_id VARCHAR,
            refund_date DATE,
            refund_amount DECIMAL(10, 2),
            reason VARCHAR
        )
        """
    )

    conn.executemany("INSERT INTO regions VALUES (?, ?, ?)", REGIONS)

    customers = []
    for i in range(1, 401):
        customers.append(
            (
                f"C{i:04d}",
                random.choice(SURNAMES) + random.choice(GIVEN),
                random.choice(REGIONS)[0],
                daterange(date(2024, 6, 1), date(2026, 11, 15)),
                weighted_choice([("新客", 0.35), ("老客", 0.55), ("VIP", 0.10)]),
            )
        )
    conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customers)

    prices = {"数码": (80, 900), "家电": (100, 1200), "服饰": (50, 500),
              "美妆": (30, 600), "食品": (20, 200), "家居": (30, 400)}
    products = []
    pid = 0
    for category, names in CATEGORIES.items():
        for name in names:
            pid += 1
            low, high = prices[category]
            price = random.randint(low, high)
            cost = round(price * random.uniform(0.4, 0.7), 2)
            products.append((f"P{pid:03d}", name, category, float(price), cost))
    conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?)", products)

    orders = []
    items = []
    refunds = []
    product_ids = [p[0] for p in products]
    price_of = {p[0]: p[3] for p in products}

    for i in range(1, 5001):
        order_id = f"O{i:06d}"
        customer = random.choice(customers)[0]
        order_date = daterange(date(2025, 1, 1), date(2026, 11, 30))
        status = weighted_choice(STATUS_WEIGHTS)
        channel = weighted_choice([("官网", 0.30), ("APP", 0.40), ("小程序", 0.20), ("第三方", 0.10)])
        orders.append((order_id, customer, order_date, status, channel))

        total = 0.0
        for product_id in random.sample(product_ids, random.randint(1, 4)):
            quantity = random.randint(1, 3)
            unit_price = round(price_of[product_id] * random.uniform(0.85, 1.0), 2)
            items.append((order_id, product_id, quantity, unit_price))
            total += quantity * unit_price

        if status == "已退款":
            refunds.append(
                (
                    f"RF{i:06d}",
                    order_id,
                    order_date + timedelta(days=random.randint(0, 14)),
                    round(total, 2),
                    weighted_choice([("质量问题", 0.30), ("尺寸不符", 0.20),
                                     ("物流延迟", 0.15), ("7天无理由", 0.25), ("其他", 0.10)]),
                )
            )

    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders)
    conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?)", items)
    conn.executemany("INSERT INTO refunds VALUES (?, ?, ?, ?, ?)", refunds)
    conn.commit()

    for table in ["regions", "customers", "products", "orders", "order_items", "refunds"]:
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {n} 行")
    conn.close()
    print(f"已生成：{DB_PATH}")


if __name__ == "__main__":
    main()
