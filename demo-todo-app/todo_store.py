"""轻量任务管理模块（第二演示工作区）。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TodoItem:
    """单条待办任务数据结构。"""

    id: int
    title: str
    priority: int = 2
    done: bool = False
    tags: list[str] = field(default_factory=list)


class TodoStore:
    """内存待办任务管理器。"""

    def __init__(self) -> None:
        self._items: list[TodoItem] = []
        self._next_id = 1

    def add(self, title: str, priority: int = 2, tags: list[str] | None = None) -> TodoItem:
        """新增一条待办任务（priority 范围为 1-高、2-中、3-低）。"""
        cleaned = title.strip()
        if not cleaned:
            raise ValueError("任务标题不能为空")
        if priority not in (1, 2, 3):
            raise ValueError("优先级仅支持 1（高）、2（中）、3（低）")
        item = TodoItem(
            id=self._next_id,
            title=cleaned,
            priority=priority,
            tags=list(tags or []),
        )
        self._next_id += 1
        self._items.append(item)
        return item

    def complete(self, item_id: int) -> TodoItem:
        """将指定 ID 的任务标记为已完成。"""
        for item in self._items:
            if item.id == item_id:
                item.done = True
                return item
        raise KeyError(f"未找到任务 ID：{item_id}")

    def list_pending(self) -> list[TodoItem]:
        """返回所有未完成任务（演示缺陷：尚未按 priority 升序排列）。"""
        return [item for item in self._items if not item.done]
