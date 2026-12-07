"""主窗口：列表、审核、预标注、保存。

线程模型：模型推理只在 BatchWorker(QThread) 里跑，界面线程从不 import torch，
所以哪怕第一张图要跑 3 秒，窗口也只是进度条在动。
"""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..config import (
    APP_NAME,
    DEFAULT_CONF,
    DEFAULT_IMGSZ,
    DEFAULT_MODEL,
    DEVICE_CHOICES,
    IMGSZ_CHOICES,
    MODEL_PRESETS,
)
from ..detector import Detector, model_identity, weights_problem
from ..device import MIN_GPU_MEMORY_BYTES
from ..draft import DraftStore
from ..imageio import ImageLoadError, load_bgr
from ..models import Box, ImageItem, ImageStatus
from ..paths import AnnotationPaths, fallback_for, list_images, resolve
from ..review import save_review
from ..status import derive_status, stats_text
from .image_view import ImageView
from .qtutil import bgr_to_qimage
from .worker import BatchWorker

STATUS_COLORS = {
    ImageStatus.PENDING: QColor("#8a8a8a"),
    ImageStatus.PREDICTED: QColor("#3b82f6"),
    ImageStatus.EDITED: QColor("#d97706"),
    ImageStatus.SAVED: QColor("#16a34a"),
}

IMAGE_CACHE_SIZE = 4


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 820)

        self._paths: AnnotationPaths | None = None
        self._store: DraftStore | None = None
        self._items: list[ImageItem] = []
        self._index = -1
        self._boxes: list[Box] = []
        self._size: tuple[int, int] = (0, 0)
        self._dirty = False
        self._worker: BatchWorker | None = None
        self._startup_check = None
        self._cache: OrderedDict[str, QImage] = OrderedDict()
        self._row_of: dict[str, int] = {}

        self._build_ui()
        self._bind_shortcuts()
        self._update_actions()

    # ------------------------------------------------------- 启动环境自检
    def start_startup_check(self) -> None:
        """后台做一次轻量自检；失败弹一次提示，不挡主界面。"""
        if self._startup_check is not None:
            return
        from .startup_check import StartupCheck

        check = StartupCheck(self)
        check.problem.connect(self._on_startup_problem)
        check.finished.connect(check.deleteLater)
        self._startup_check = check
        check.start()

    def _on_startup_problem(self, message: str) -> None:
        self._startup_check = None
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle("运行环境自检没有通过")
        box.setText(message)
        export_button = box.addButton("导出诊断信息", QMessageBox.ActionRole)
        box.addButton("关闭", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is export_button:
            self._export_diagnostics()

    def _export_diagnostics(self) -> None:
        from ..diagnostics import export_diagnostics

        default = str(Path.home() / "yolo-annotator-诊断.zip")
        filename, _ = QFileDialog.getSaveFileName(
            self, "导出诊断信息", default, "Zip (*.zip)"
        )
        if not filename:
            return
        try:
            path = export_diagnostics(filename)
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", f"{type(exc).__name__}: {exc}")
            return
        QMessageBox.information(self, "已导出", f"诊断信息已保存到：\n{path}")

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        central = QWidget(self)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(10, 10, 10, 8)
        outer.setSpacing(8)

        outer.addWidget(self._build_settings())

        splitter = QSplitter(Qt.Horizontal, self)
        splitter.addWidget(self._build_sidebar())
        splitter.addWidget(self._build_canvas())
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([330, 950])
        outer.addWidget(splitter, 1)

        self.setCentralWidget(central)
        self._path_label = QLabel("输出：未打开目录")
        self._path_label.setStyleSheet("color: #6b7280;")
        self.statusBar().addPermanentWidget(self._path_label)
        self._stats_label = QLabel("尚未导入图片")
        self.statusBar().addPermanentWidget(self._stats_label)

    def _build_settings(self) -> QWidget:
        box = QGroupBox("预标注设置")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignRight)

        model_row = QWidget()
        model_layout = QHBoxLayout(model_row)
        model_layout.setContentsMargins(0, 0, 0, 0)
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems(list(MODEL_PRESETS))
        self.model_combo.setCurrentText(DEFAULT_MODEL)
        self.model_combo.setToolTip("可以填 ultralytics 的权重名（首次使用会联网下载），也可以点浏览选本地 .pt")
        self.browse_button = QPushButton("浏览…")
        self.browse_button.clicked.connect(self._browse_model)
        model_layout.addWidget(self.model_combo, 1)
        model_layout.addWidget(self.browse_button)
        form.addRow("模型", model_row)

        self.conf_spin = QDoubleSpinBox()
        self.conf_spin.setRange(0.01, 0.99)
        self.conf_spin.setSingleStep(0.05)
        self.conf_spin.setDecimals(2)
        self.conf_spin.setValue(DEFAULT_CONF)
        self.conf_spin.setToolTip("置信度阈值。调低会多出框，调高会漏检；改动后需重新预标注")
        form.addRow("置信度", self.conf_spin)

        self.imgsz_combo = QComboBox()
        self.imgsz_combo.addItems([str(v) for v in IMGSZ_CHOICES])
        self.imgsz_combo.setCurrentText(str(DEFAULT_IMGSZ))
        self.imgsz_combo.setToolTip("推理分辨率。960 对小目标更准，但明显更慢")
        form.addRow("推理尺寸", self.imgsz_combo)

        self.device_combo = QComboBox()
        self.device_combo.addItems(list(DEVICE_CHOICES))
        threshold_gib = MIN_GPU_MEMORY_BYTES / 1024**3
        self.device_combo.setToolTip(
            f"auto：有可用 GPU 且显存不低于 {threshold_gib:.0f} GiB 时用 GPU，否则自动回落到 CPU；"
            "小显存机器也可直接选 cpu，想强制试 GPU 就选 0"
        )
        form.addRow("设备", self.device_combo)

        self.force_check = QCheckBox("强制重跑已人工修改的图")
        self.force_check.setToolTip("默认跳过你动过的图，避免删框的成果被覆盖")
        form.addRow("", self.force_check)

        buttons = QWidget()
        button_layout = QHBoxLayout(buttons)
        button_layout.setContentsMargins(0, 0, 0, 0)
        self.start_button = QPushButton("开始预标注")
        self.start_button.clicked.connect(self._start_batch)
        self.stop_button = QPushButton("停止")
        self.stop_button.clicked.connect(self._stop_batch)
        self.stop_button.setEnabled(False)
        button_layout.addWidget(self.start_button, 1)
        button_layout.addWidget(self.stop_button)
        form.addRow("", buttons)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setFormat("%v / %m")
        self.progress_label = QLabel("空闲")
        form.addRow(self.progress)
        form.addRow(self.progress_label)
        return box

    def _build_sidebar(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        self.import_button = QPushButton("导入图片文件夹…")
        self.import_button.clicked.connect(self._choose_folder)
        layout.addWidget(self.import_button)

        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list_widget.setUniformItemSizes(True)
        self.list_widget.currentRowChanged.connect(self._on_row_changed)
        layout.addWidget(self.list_widget, 1)
        return panel

    def _build_canvas(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.view = ImageView()
        self.view.boxClicked.connect(self._on_box_clicked)
        layout.addWidget(self.view, 1)

        bar = QHBoxLayout()
        self.prev_button = QPushButton("← 上一张")
        self.prev_button.clicked.connect(lambda: self._step(-1))
        self.next_button = QPushButton("下一张 →")
        self.next_button.clicked.connect(lambda: self._step(1))
        self.delete_button = QPushButton("删除选中框 (Delete)")
        self.delete_button.clicked.connect(self._delete_selected)
        self.clear_button = QPushButton("删除本图全部框")
        self.clear_button.clicked.connect(self._delete_all)
        self.save_button = QPushButton("保存并下一张 (S)")
        self.save_button.clicked.connect(lambda: self._save_current(advance=True))
        self.save_button.setDefault(True)

        for widget in (
            self.prev_button,
            self.next_button,
            self.delete_button,
            self.clear_button,
        ):
            bar.addWidget(widget)
        bar.addStretch(1)
        bar.addWidget(self.save_button)
        layout.addLayout(bar)

        self.hint_label = QLabel(
            "点框选中，Delete 删除；S 保存并下一张；滚轮缩放，中键拖动平移，双击回正"
        )
        self.hint_label.setStyleSheet("color: #6b7280;")
        layout.addWidget(self.hint_label)
        return panel

    def _bind_shortcuts(self) -> None:
        self._edit_shortcuts: list[QShortcut] = []
        for keys, slot in (
            ("S", lambda: self._save_current(advance=True)),
            ("Delete", self._delete_selected),
            ("Left", lambda: self._step(-1)),
            ("Right", lambda: self._step(1)),
        ):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.WindowShortcut)
            shortcut.activated.connect(slot)
            if keys in ("S", "Delete"):
                self._edit_shortcuts.append(shortcut)

    # ------------------------------------------------------------- 导入
    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择图片文件夹")
        if not folder:
            return
        self._open_folder(Path(folder))

    def _open_folder(self, folder: Path) -> None:
        images = list_images(folder)
        if not images:
            QMessageBox.information(
                self,
                "没有图片",
                f"{folder}\n\n只导入文件夹顶层的 .jpg / .jpeg / .png。",
            )
            return

        self._paths = resolve(folder)
        self._store = DraftStore.load(self._paths.draft_file)
        self._cache.clear()
        self._index = -1
        self._boxes = []
        self._dirty = False
        self._items = []
        self._row_of = {}

        for path in images:
            rel = self._paths.rel_of(path)
            item = ImageItem(path=path, rel=rel)
            self._apply_status(item)
            self._row_of[rel] = len(self._items)
            self._items.append(item)

        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for item in self._items:
            widget_item = QListWidgetItem(self._format_item(item))
            widget_item.setForeground(STATUS_COLORS[item.status])
            widget_item.setToolTip(self._tooltip(item))
            self.list_widget.addItem(widget_item)
        self.list_widget.blockSignals(False)

        self.setWindowTitle(f"{APP_NAME} — {folder.name}")
        self._update_path_label()
        self._report_open_notes()
        self._refresh_stats()
        self._goto(0)

    def _update_path_label(self) -> None:
        """状态栏常驻的输出落点：回落之后不能只靠一条 15 秒后消失的提示。"""
        if self._paths is None:
            self._path_label.setText("输出：未打开目录")
            self._path_label.setToolTip("")
            return
        if self._paths.fell_back:
            self._path_label.setText(f"输出（回落）：{self._paths.root}")
            self._path_label.setToolTip(
                f"图片目录不可写，标注与草稿回落到：{self._paths.root}\n"
                f"原始图片目录：{self._paths.image_dir}"
            )
            return
        self._path_label.setText("输出：图片目录（labels/ 与 .annotator/）")
        self._path_label.setToolTip(str(self._paths.root))

    def _report_open_notes(self) -> None:
        """打开目录后如实交代：草稿自救过什么、输出是否回落过。"""
        notes: list[str] = []
        if self._store is not None and self._store.recovery is not None:
            notes.append(self._store.recovery.describe())
        if self._paths is not None and self._paths.fell_back:
            notes.append(self._paths.describe_output())
        if self._paths is not None and self._paths.adopt_failed:
            notes.append("上一轮草稿没能搬进回落目录，本轮可能从旧状态开始；原草稿仍在图片目录")
        if notes:
            self.statusBar().showMessage("。".join(notes), 15000)

    # ------------------------------------------------------------- 列表
    @staticmethod
    def _format_item(item: ImageItem) -> str:
        return f"{item.name}   · {item.status.label}"

    @staticmethod
    def _tooltip(item: ImageItem) -> str:
        """列表行的悬停信息：这次预标注用了什么模型、失败原因是什么。"""
        lines = [item.rel]
        entry = item.entry
        if entry is not None and entry.model:
            parts = [entry.model, f"置信度 {entry.conf:.2f}"]
            if entry.imgsz:
                parts.append(f"imgsz {entry.imgsz}")
            lines.append("预标注：" + " · ".join(parts))
            if entry.prev_model:
                lines.append(
                    f"已被 {entry.model} 覆盖"
                    f"（原 {entry.prev_model} · 置信度 {entry.prev_conf:.2f}）"
                )
        if item.error:
            lines.append(f"预标注失败：{item.error}")
        return "\n".join(lines)

    def _format_status_only(self, item: ImageItem) -> None:
        row = self._row_of.get(item.rel, -1)
        if row < 0:
            return
        widget_item = self.list_widget.item(row)
        if widget_item is None:
            return
        widget_item.setText(self._format_item(item))
        widget_item.setForeground(STATUS_COLORS[item.status])
        widget_item.setToolTip(self._tooltip(item))

    def _apply_status(self, item: ImageItem) -> None:
        assert self._store is not None and self._paths is not None
        entry = self._store.get(item.rel)
        item.entry = entry
        item.status = derive_status(entry, self._paths.has_label(item.path))

    def _refresh_stats(self) -> None:
        self._stats_label.setText(stats_text(self._items))

    def _on_row_changed(self, row: int) -> None:
        if row < 0 or row == self._index:
            return
        if not self._confirm_discard():
            self.list_widget.blockSignals(True)
            self.list_widget.setCurrentRow(self._index)
            self.list_widget.blockSignals(False)
            return
        self._goto(row, prompt=False)

    # ------------------------------------------------------------- 切换
    def _step(self, delta: int) -> None:
        if not self._items:
            return
        target = self._index + delta
        if target < 0 or target >= len(self._items):
            return
        if not self._confirm_discard():
            return
        self._goto(target, prompt=False)

    def _confirm_discard(self) -> bool:
        """当前图有未保存的删除操作时拦一下。返回 True 表示可以继续。

        删除发生时已经写进草稿，所以「暂不保存」只是不写 txt，草稿里的框保留；
        「留下」（取消）则图片不切换、草稿保持不变。
        """
        if not self._dirty:
            return True
        if self._worker is not None:
            # 批处理中不写 txt：删除已经即时记进草稿，等批次结束再保存，
            # 免得界面线程和后台线程同时写 drafts.json。
            self._dirty = False
            self.statusBar().showMessage("预标注进行中：删过的框已记入草稿，跑完再保存 txt", 4000)
            return True
        current = self._current_item()
        name = current.name if current is not None else ""
        box = QMessageBox(
            QMessageBox.Question,
            "还有未保存的修改",
            f"{name} 删过框，还没写入 txt。",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            self,
        )
        box.setInformativeText("暂不保存也会保留在草稿里，稍后仍可保存。")
        box.button(QMessageBox.Save).setText("保存并继续")
        box.button(QMessageBox.Discard).setText("暂不保存")
        box.button(QMessageBox.Cancel).setText("留下")
        box.setDefaultButton(QMessageBox.Save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is box.button(QMessageBox.Save):
            return self._save_current(advance=False)
        if clicked is box.button(QMessageBox.Discard):
            self._dirty = False
            return True
        return False

    def _current_item(self) -> ImageItem | None:
        if 0 <= self._index < len(self._items):
            return self._items[self._index]
        return None

    def _goto(self, row: int, prompt: bool = True) -> None:
        if not (0 <= row < len(self._items)):
            return
        self._index = row
        item = self._items[row]
        self._dirty = False

        self.list_widget.blockSignals(True)
        self.list_widget.setCurrentRow(row)
        self.list_widget.blockSignals(False)

        image = self._load_image(item)
        if image is None:
            self.view.clear_image()
            self._boxes = []
            self._size = (0, 0)
            self.view.set_boxes([])
            self._update_actions()
            return

        self.view.set_image(image)
        self._boxes = list(item.entry.boxes) if item.entry else []
        self.view.set_boxes(self._boxes)
        self._update_actions()

    def _load_image(self, item: ImageItem) -> QImage | None:
        key = str(item.path)
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            self._size = (cached.width(), cached.height())
            return cached
        try:
            bgr = load_bgr(item.path)
        except ImageLoadError as exc:
            QMessageBox.warning(self, "读图失败", str(exc))
            return None
        image = bgr_to_qimage(bgr)
        self._cache[key] = image
        self._size = (image.width(), image.height())
        while len(self._cache) > IMAGE_CACHE_SIZE:
            self._cache.popitem(last=False)
        return image

    def _update_actions(self) -> None:
        has_image = self._current_item() is not None
        # 以「线程对象还在」为准：worker.start() 返回后 isRunning() 仍可能是 False，
        # 那一瞬间按 isRunning() 判断会让删除/保存按钮在批处理期间保持可用。
        running = self._worker is not None
        for widget in (self.delete_button, self.clear_button, self.save_button):
            widget.setEnabled(has_image and not running)
        # 快捷键不走按钮的 enabled，必须单独锁；否则批处理中 S/Delete 仍能写盘
        for shortcut in self._edit_shortcuts:
            shortcut.setEnabled(not running)
        # 批处理中重新导入会把 _items/_store 换掉，进度回调用 index 对不上
        self.import_button.setEnabled(not running)
        self.prev_button.setEnabled(has_image and self._index > 0)
        self.next_button.setEnabled(has_image and self._index < len(self._items) - 1)
        self.start_button.setEnabled(bool(self._items) and not running)
        self.stop_button.setEnabled(running)

    # ------------------------------------------------------------- 编辑
    def _on_box_clicked(self, index: int) -> None:
        if index >= 0:
            self.statusBar().showMessage(f"已选中：{self._boxes[index].caption()}", 3000)

    def _delete_selected(self) -> None:
        if not self._boxes or self._index < 0:
            return
        selected = self.view.selected_index()
        if selected < 0 or selected >= len(self._boxes):
            self.statusBar().showMessage("先用鼠标点一个框，再按 Delete", 3000)
            return
        removed = self._boxes.pop(selected)
        self._mark_dirty(f"已删除 {removed.caption()}")
        self.view.set_boxes(self._boxes)

    def _delete_all(self) -> None:
        if not self._boxes:
            return
        answer = QMessageBox.question(
            self,
            "删除本图全部框",
            f"确定删除当前图片的全部 {len(self._boxes)} 个框吗？删除会立刻记为人工修改，不能撤销。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._boxes = []
        self._mark_dirty("已清空本图全部框")
        self.view.set_boxes(self._boxes)

    def _mark_dirty(self, message: str) -> None:
        item = self._current_item()
        if item is None:
            return
        was_fallback = self._paths is not None and self._paths.fell_back
        item.dirty = True
        self._dirty = True
        item.status = ImageStatus.EDITED
        self._persist_edit(item)
        self._format_status_only(item)
        if self._paths is not None and self._paths.fell_back and not was_fallback:
            # _fall_back 的提示会被这条删除反馈覆盖，把落点接在删除文案后面。
            message += f"；{self._paths.describe_output()}"
            self.statusBar().showMessage(message, 15000)
        else:
            self.statusBar().showMessage(message, 3000)
        self._refresh_stats()

    def _persist_edit(self, item: ImageItem) -> None:
        """删除即写草稿：剩余框与 edited 标记必须扛得住退出/断电。

        只写草稿，不写 labels/*.txt；txt 仍然只在「保存」时落盘。
        """
        if self._store is None:
            return
        width, height = self._size
        item.entry = self._store.set_boxes(item.rel, self._boxes, width, height)
        self._store.mark_edited(item.rel)
        item.entry = self._store.get(item.rel)
        self._save_draft()

    def _save_draft(self) -> bool:
        """把草稿写到磁盘；目录不可写时整体切到回落位置再写。

        返回 False 只表示"内存里的改动现在写不出去"，界面会明说。
        """
        if self._store is None:
            return False
        try:
            self._store.save()
        except OSError as exc:
            if self._fall_back():
                return True
            QMessageBox.warning(
                self,
                "草稿写入失败",
                f"这次修改暂时只留在内存里，退出应用会丢失：{exc}",
            )
            return False
        return True

    def _fall_back(self) -> bool:
        """目录写着写着不可写了：整体换到本机回落目录，旧产出仍按只读来源读。

        先把内存里的草稿真正写进新位置，再切 _paths；任何一步失败都保持原状，
        让调用方如实提示"只留在内存里"，而不是让人以为已经保住了。
        """
        if self._paths is None or self._paths.fell_back or self._store is None:
            return False
        try:
            new_paths = fallback_for(self._paths)
        except OSError as exc:
            self._warn_fallback_failed("替代位置也建不出来", exc)
            return False

        old_path = self._store.path
        self._store.path = new_paths.draft_file
        try:
            self._store.save()
        except OSError as exc:
            self._store.path = old_path
            self._warn_fallback_failed(f"草稿写不进 {new_paths.root}", exc)
            return False

        self._paths = new_paths
        # 旧的 labels/ 仍算数，新的写入位置优先；状态按新的落点重新推导。
        for item in self._items:
            self._apply_status(item)
            self._format_status_only(item)
        self._refresh_stats()
        self._update_path_label()
        self.statusBar().showMessage(f"图片目录不可写，已回落到 {new_paths.root}", 15000)
        return True

    def _warn_fallback_failed(self, detail: str, exc: OSError) -> None:
        QMessageBox.warning(
            self,
            "无法回落到本机目录",
            f"图片目录不可写，{detail}，改动暂时只在内存里：{exc}",
        )

    # ------------------------------------------------------------- 保存
    def _save_current(self, advance: bool) -> bool:
        item = self._current_item()
        if item is None or self._store is None or self._paths is None:
            return False
        width, height = self._size
        if width <= 0 or height <= 0:
            QMessageBox.warning(self, "无法保存", "当前图片没有正确加载，先换一张再回来。")
            return False
        was_fallback = self._paths.fell_back
        try:
            label_file = self._write_review(item)
        except OSError as exc:
            if not self._fall_back():
                self._warn_save_failed(exc)
                return False
            try:
                label_file = self._write_review(item)
            except OSError as retry_exc:
                self._warn_save_failed(retry_exc)
                return False
        item.entry = self._store.get(item.rel)
        item.dirty = False
        item.status = ImageStatus.SAVED
        self._format_status_only(item)
        self._dirty = False
        self._refresh_stats()
        message = f"已保存 {label_file.name}（{len(self._boxes)} 个框）"
        if not was_fallback and self._paths.fell_back:
            message += f"；图片目录不可写，已回落到 {self._paths.root}"
        self.statusBar().showMessage(message, 6000)
        if advance:
            if self._index + 1 < len(self._items):
                self._goto(self._index + 1)
            else:
                self.statusBar().showMessage("已经是最后一张", 4000)
        return True

    def _write_review(self, item: ImageItem):
        """把当前图的框写进 txt 与草稿；两条保存路径（回落后重试）共用。"""
        width, height = self._size
        return save_review(
            self._paths, self._store, item.path, item.rel, self._boxes, width, height
        )

    def _warn_save_failed(self, exc: OSError) -> None:
        QMessageBox.warning(
            self,
            "保存失败",
            f"txt 或草稿没写进去，改动暂时只留在内存里：{exc}",
        )

    # ------------------------------------------------------------- 预标注
    def _browse_model(self) -> None:
        current = self.model_combo.currentText().strip()
        start = ""
        if current:
            parent = Path(current).expanduser().parent
            start = str(parent if parent.exists() else Path.cwd())
        filename, _ = QFileDialog.getOpenFileName(
            self, "选择权重文件", start, "PyTorch 权重 (*.pt)"
        )
        if filename:
            self.model_combo.setCurrentText(filename)

    def _detector_settings(self) -> tuple[str, float, int, str]:
        model = self.model_combo.currentText().strip() or DEFAULT_MODEL
        conf = float(self.conf_spin.value())
        imgsz = int(self.imgsz_combo.currentText())
        device = self.device_combo.currentText()
        return model, conf, imgsz, device

    def _start_batch(self) -> None:
        if not self._items or self._store is None:
            QMessageBox.information(self, "还没有图片", "先导入一个图片文件夹。")
            return
        model, conf, imgsz, device = self._detector_settings()

        problem = weights_problem(model)
        if problem:
            QMessageBox.critical(self, "模型路径有问题", problem)
            return

        # 校验只碰文件系统；模型实例由工作线程通过工厂创建、加载、推理，
        # 界面线程连一个 Detector 引用都不持有。
        def make_detector() -> Detector:
            return Detector(model, conf=conf, imgsz=imgsz, device=device)

        # 草稿里记模型身份而不是只记文件名：两个不同目录的 best.pt 是两份权重。
        model_name = model_identity(model)
        items = [(item.path, item.rel) for item in self._items]
        worker = BatchWorker(
            items,
            make_detector,
            self._store,
            force=self.force_check.isChecked(),
            conf=conf,
            imgsz=imgsz,
            model_name=model_name,
            parent=self,
        )
        worker.loading.connect(self._on_model_loading)
        worker.progressed.connect(self._on_progress)
        worker.completed.connect(self._on_batch_completed)
        worker.crashed.connect(self._on_batch_crashed)
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        self.progress.setRange(0, 0)  # 模型加载期间显示忙碌态
        self.progress.setValue(0)
        self.progress_label.setText(f"使用 {model_name} · 共 {len(items)} 张 · 准备中…")
        self._update_actions()
        worker.start()

    def _stop_batch(self) -> None:
        if self._worker is not None:
            self._worker.stop()
            self.progress_label.setText("正在停止…（当前这张跑完就停）")

    def _on_model_loading(self, message: str) -> None:
        self.progress_label.setText(message)

    def _on_progress(self, index: int, total: int, name: str, state: str, message: str) -> None:
        if self.progress.maximum() != total:
            self.progress.setRange(0, total)
        self.progress.setValue(index)
        arrow = {"done": "✓", "skipped": "↷", "failed": "!"}.get(state, "·")
        self.progress_label.setText(f"{arrow} 已处理 {index}/{total} 张 · {name} — {message}")
        item = self._items[index - 1] if 0 <= index - 1 < len(self._items) else None
        if item is None:
            return
        changed = False
        if state == "failed":
            # 记在行上：弹窗关掉之后还能悬停查看，不用记住是哪张
            item.error = message
            changed = True
        elif item.error is not None:
            item.error = None
            changed = True
        if state == "done" and self._store is not None:
            item.entry = self._store.get(item.rel)
            item.status = ImageStatus.PREDICTED
            changed = True
            self._refresh_stats()
            if self._index == index - 1 and not self._dirty:
                self._boxes = list(item.entry.boxes) if item.entry else []
                self.view.set_boxes(self._boxes)
        if changed:
            self._format_status_only(item)

    def _on_batch_completed(self, summary) -> None:
        if self.progress.maximum() == 0:
            self.progress.setRange(0, max(1, summary.total))
        if summary.stopped:
            text = f"已停止：处理 {summary.done} 张，跳过 {summary.skipped} 张，失败 {summary.failed} 张"
        else:
            text = f"预标注完成：处理 {summary.done} 张，跳过 {summary.skipped} 张，失败 {summary.failed} 张"
        details: list[str] = []
        if summary.model_name:
            details.append(summary.model_name)
        if summary.device_note:
            details.append(summary.device_note)
        if details:
            text += f"（{' · '.join(details)}）"
        if summary.overwrites:
            old = "、".join(
                f"{name} {count} 张" for name, count in sorted(summary.overwrites.items())
            )
            text += (
                f"；{summary.overwritten} 张此前的预标注已被新模型覆盖"
                f"（旧模型：{old}）"
            )
        if summary.failures:
            text += "（悬停列表可看失败原因）"
        self.progress_label.setText(text)
        self.statusBar().showMessage(text, 15000)
        if summary.failures:
            preview = "\n".join(f"{name}：{msg}" for name, msg in summary.failures[:8])
            QMessageBox.warning(
                self,
                "部分图片预标注失败",
                f"{len(summary.failures)} 张失败（列表里悬停可查看原因）：\n\n{preview}",
            )
        self._reload_draft()

    def _on_batch_crashed(self, message: str) -> None:
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress_label.setText("预标注中断")
        # 批处理线程刷草稿时目录变只读，会把已经跑完、还没到刷盘点的那几张留在内存里。
        # 先把这份内存草稿搬进回落位置，再从磁盘重载，别让它们随中断一起消失。
        if self._paths is not None and not self._paths.fell_back and not self._paths.is_writable():
            if self._fall_back():
                message += f"\n图片目录已不可写，内存里的预标注进度已存到 {self._paths.root}"
        QMessageBox.critical(self, "预标注失败", message)
        self._reload_draft()

    def _on_worker_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self._update_actions()

    def _reload_draft(self) -> None:
        if self._paths is None or not self._items:
            return
        self._store = DraftStore.load(self._paths.draft_file)
        current = self._current_item()
        for item in self._items:
            self._apply_status(item)
        for item in self._items:
            self._format_status_only(item)
        self._refresh_stats()
        if current is not None and not self._dirty:
            self._boxes = list(current.entry.boxes) if current.entry else []
            self.view.set_boxes(self._boxes)

    # ------------------------------------------------------------- 关闭
    def closeEvent(self, event) -> None:  # noqa: N802
        if self._worker is not None and self._worker.isRunning():
            answer = QMessageBox.question(
                self,
                "预标注还在跑",
                "后台还在预标注，直接退出会丢掉这一张之后的结果（已处理的会留下）。退出吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
            self._worker.stop()
            self._worker.wait(8000)
        if not self._confirm_discard():
            event.ignore()
            return
        if self._store is not None:
            try:
                self._store.save()
            except OSError:
                # 退出前最后一次落盘失败也要救：搬到回落位置；救不了时
                # _fall_back 会明确说"改动只在内存里"，不能静默吞掉。
                self._fall_back()
        event.accept()
