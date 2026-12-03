# Pytest 边界用例编写模板

## 1. 参数化多组输入
```python
import pytest

@pytest.mark.parametrize(
    ("price", "discount", "expected"),
    [
        (100.0, 0.0, 100.0),
        (100.0, 20.0, 80.0),
        (100.0, 100.0, 0.0),
    ],
)
def test_discount_boundaries(price: float, discount: float, expected: float) -> None:
    assert discount_price(price, discount) == pytest.approx(expected)
```

## 2. 异常分支断言
```python
def test_empty_input_raises_value_error() -> None:
    with pytest.raises(ValueError, match="不能为空"):
        average([])
```
