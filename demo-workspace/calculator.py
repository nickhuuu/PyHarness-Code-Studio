"""演示工作区计算工具模块。

提供基础四则运算与简单统计函数，用于演示 Coding Agent 的代码阅读、
缺陷定位、Diff 审批修改与命令测试全流程。
"""

from __future__ import annotations

from collections.abc import Sequence


def add(a: float, b: float) -> float:
    """计算两数之和。"""
    return a + b


def subtract(a: float, b: float) -> float:
    """计算两数之差。"""
    return a - b


def multiply(a: float, b: float) -> float:
    """计算两数之积。"""
    return a * b


def divide(a: float, b: float) -> float:
    """计算两数之商，除数为 0 时抛出 ZeroDivisionError。"""
    if b == 0:
        raise ZeroDivisionError("除数不能为 0")
    return a / b


def average(numbers: Sequence[float]) -> float:
    """计算数值序列的算术平均值。

    注意：此处刻意保留了一个演示缺陷——当序列为空时未抛出清晰的 ValueError，
    且求和逻辑可作为 Agent 演示修改与审批的素材。
    """
    return sum(numbers) / len(numbers)


def discount_price(price: float, discount_percent: float) -> float:
    """根据折扣百分比计算折后价格。

    Args:
        price: 原价（非负）。
        discount_percent: 折扣百分比（0 到 100，例如 20 表示打八折，减免 20%）。
    """
    if price < 0:
        raise ValueError("原价不能为负数")
    if not 0 <= discount_percent <= 100:
        raise ValueError("折扣百分比必须在 0 到 100 之间")
    # 演示用小缺陷：此处错写成了 price * (discount_percent / 100)，而非减免后的价格
    return round(price * (discount_percent / 100), 2)
