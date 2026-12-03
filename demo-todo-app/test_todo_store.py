"""todo_store 单元测试。"""

import pytest

from todo_store import TodoStore


def test_add_and_complete_todo() -> None:
    """应支持添加任务并按 ID 标记完成。"""
    store = TodoStore()
    task = store.add("完善 Skill 技能包", priority=1)
    assert task.id == 1
    assert task.done is False

    completed = store.complete(task.id)
    assert completed.done is True
    assert store.list_pending() == []


def test_empty_title_rejected() -> None:
    """空白任务标题应抛出 ValueError。"""
    store = TodoStore()
    with pytest.raises(ValueError):
        store.add("   ")


def test_pending_sorted_by_priority() -> None:
    """演示用例：未完成任务应按优先级从高到低（1 -> 2 -> 3）排序。"""
    store = TodoStore()
    store.add("低优先级杂项", priority=3)
    store.add("高优先级修复", priority=1)
    store.add("中优先级评审", priority=2)

    priorities = [item.priority for item in store.list_pending()]
    assert priorities == [1, 2, 3]
