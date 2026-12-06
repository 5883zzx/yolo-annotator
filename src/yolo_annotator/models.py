"""审核阶段的数据模型。

Box 是"审核时的框"：允许被删除，与模型原始输出解耦。
坐标一律是原图像素坐标（xyxy）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ImageStatus(str, Enum):
    """一张图在审核流水线里的位置。"""

    PENDING = "pending"      # 待预标注：既没有草稿框也没有 txt
    PREDICTED = "predicted"  # 已预标注：有草稿框，人没动过
    EDITED = "edited"        # 人工修改未保存：删过框但没落 txt
    SAVED = "saved"          # 已保存：labels/ 下有 txt，且与草稿一致

    @property
    def label(self) -> str:
        return _STATUS_LABELS[self]


_STATUS_LABELS = {
    ImageStatus.PENDING: "待预标注",
    ImageStatus.PREDICTED: "已预标注",
    ImageStatus.EDITED: "未保存",
    ImageStatus.SAVED: "已保存",
}


@dataclass
class Box:
    """一个检测框（原图像素坐标）。"""

    cls_id: int
    name: str
    conf: float
    xyxy: tuple[float, float, float, float]

    @property
    def x1(self) -> float:
        return self.xyxy[0]

    @property
    def y1(self) -> float:
        return self.xyxy[1]

    @property
    def x2(self) -> float:
        return self.xyxy[2]

    @property
    def y2(self) -> float:
        return self.xyxy[3]

    @property
    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    @property
    def area(self) -> float:
        return self.width * self.height

    def contains(self, x: float, y: float) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2

    def caption(self) -> str:
        return f"{self.name} {self.conf:.2f}"

    def to_dict(self) -> dict:
        return {
            "cls": self.cls_id,
            "name": self.name,
            "conf": round(float(self.conf), 4),
            "xyxy": [round(float(v), 1) for v in self.xyxy],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Box":
        xyxy = tuple(float(v) for v in data["xyxy"])
        if len(xyxy) != 4:
            # 坐标不足四个数就别收进来：否则要等到画框时才崩，那时人已经在审核了
            raise ValueError(f"框坐标必须是 4 个数，拿到 {len(xyxy)} 个：{xyxy}")
        return cls(
            cls_id=int(data["cls"]),
            name=str(data.get("name", data["cls"])),
            conf=float(data.get("conf", 0.0)),
            xyxy=xyxy,
        )


def hit_test(boxes: list[Box], x: float, y: float) -> int:
    """返回坐标 (x, y) 命中的框序号；没命中返回 -1。

    重叠时选面积最小的那个：审核要删的通常是被大框包住的小误检，
    如果按列表顺序或面积最大的来，大框会把小框彻底挡住。
    """
    best, best_area = -1, float("inf")
    for index, box in enumerate(boxes):
        if box.contains(x, y) and box.area < best_area:
            best, best_area = index, box.area
    return best


@dataclass
class ImageEntry:
    """草稿里一张图的记录。"""

    rel: str
    width: int = 0
    height: int = 0
    boxes: list[Box] = field(default_factory=list)
    edited: bool = False
    saved: bool = False
    model: str = ""
    conf: float = 0.0
    imgsz: int = 0
    # 上一次预标注用的模型；换模型覆盖后保留，让"已被新模型覆盖"在草稿里可见。
    prev_model: str = ""
    prev_conf: float = 0.0

    def to_dict(self) -> dict:
        return {
            "w": self.width,
            "h": self.height,
            "boxes": [b.to_dict() for b in self.boxes],
            "edited": self.edited,
            "saved": self.saved,
            "model": self.model,
            "conf": self.conf,
            "imgsz": self.imgsz,
            "prev_model": self.prev_model,
            "prev_conf": self.prev_conf,
        }

    @classmethod
    def from_dict(cls, rel: str, data: dict) -> "ImageEntry":
        return cls(
            rel=rel,
            width=int(data.get("w", 0)),
            height=int(data.get("h", 0)),
            boxes=[Box.from_dict(b) for b in data.get("boxes", [])],
            edited=bool(data.get("edited", False)),
            saved=bool(data.get("saved", False)),
            model=str(data.get("model", "")),
            conf=float(data.get("conf", 0.0)),
            imgsz=int(data.get("imgsz", 0)),
            prev_model=str(data.get("prev_model", "")),
            prev_conf=float(data.get("prev_conf", 0.0)),
        )


@dataclass
class ImageItem:
    """左侧列表里的一行。"""

    path: Path
    rel: str
    status: ImageStatus = ImageStatus.PENDING
    entry: ImageEntry | None = None
    dirty: bool = False
    error: str | None = None  # 最近一次预标注失败的原因；成功后清空，不进入草稿

    @property
    def name(self) -> str:
        return self.path.name
