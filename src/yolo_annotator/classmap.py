"""类别表：把模型的类别输出翻译成可显示的类别名。

当前策略（Q1=A）：直接采用模型自带的 names，class_id 就是模型输出索引。
换成自定义杂草权重时，这里不需要任何改动。

扩展点（Q1=B）：以后若要用仓库里的 classes.txt 做"按名字映射"，
只改这个文件：实现 from_names_file()，把映射失败（名字不在表里）的框丢弃即可，
detector 与 UI 都只依赖 ClassMap.name()。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClassMap:
    """class_id -> 类别名。"""

    names: dict[int, str]

    @classmethod
    def from_model_names(cls, names) -> "ClassMap":
        """ultralytics 的 model.names 是 dict[int, str]（偶尔是 list）。"""
        if isinstance(names, dict):
            return cls({int(k): str(v) for k, v in names.items()})
        return cls({i: str(v) for i, v in enumerate(names)})

    @classmethod
    def from_list(cls, names: list[str]) -> "ClassMap":
        return cls({i: str(v) for i, v in enumerate(names)})

    def name(self, cls_id: int) -> str:
        return self.names.get(int(cls_id), f"class_{int(cls_id)}")

    def __len__(self) -> int:
        return len(self.names)
