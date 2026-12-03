"""calculator 模块的单元测试。"""

import pytest

from calculator import add, average, discount_price, divide, multiply, subtract


def test_basic_arithmetic() -> None:
    """验证加减乘除基础逻辑。"""
    assert add(2, 3) == 5
    assert subtract(10, 4) == 6
    assert multiply(3, 7) == 21
    assert divide(9, 2) == pytest.approx(4.5)


def test_divide_by_zero() -> None:
    """除数为 0 时应抛出 ZeroDivisionError。"""
    with pytest.raises(ZeroDivisionError):
        divide(10, 0)


def test_average_normal() -> None:
    """验证常规列表的平均值计算。"""
    assert average([10, 20, 30]) == pytest.approx(20.0)


def test_discount_price_expected() -> None:
    """演示用例：100 元减免 20% 应为 80.0 元（当前实现存在缺陷，可用于测试 Agent 修复）。"""
    assert discount_price(100.0, 20.0) == pytest.approx(80.0)
