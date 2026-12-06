"""预置权重名先在本机找：从任何目录启动、或打包成 exe 后，都不该意外联网下载。"""

from __future__ import annotations

import sys

from yolo_annotator import detector


def test_short_name_resolves_to_the_file_next_to_the_program(monkeypatch, tmp_path):
    program_dir = tmp_path / "app"
    program_dir.mkdir()
    weight = program_dir / "yolo11s.pt"
    weight.write_bytes(b"PK\x03\x04fake")

    monkeypatch.setattr(detector, "PROJECT_ROOT", program_dir)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    assert detector.resolve_weights("yolo11s.pt") == str(weight.resolve())


def test_a_missing_short_name_is_left_alone_for_ultralytics_to_download(monkeypatch, tmp_path):
    monkeypatch.setattr(detector, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)

    # 找不到就别自己编路径：原样返回，让 ultralytics 去下载/报错，文案负责指路
    assert detector.resolve_weights("yolo11q.pt") == "yolo11q.pt"


def test_explicit_paths_are_never_second_guessed(monkeypatch, tmp_path):
    monkeypatch.setattr(detector, "PROJECT_ROOT", tmp_path)
    weight = tmp_path / "runs" / "best.pt"
    weight.parent.mkdir()
    weight.write_bytes(b"PK\x03\x04fake")

    explicit = str(weight)
    relative = "runs/best.pt"

    assert detector.resolve_weights(explicit) == explicit
    assert detector.resolve_weights(relative) == relative


def test_frozen_exe_looks_beside_the_executable_first(monkeypatch, tmp_path):
    exe_dir = tmp_path / "dist"
    exe_dir.mkdir()
    (exe_dir / "yolo11n.pt").write_bytes(b"PK\x03\x04fake")
    source_root = tmp_path / "src"
    source_root.mkdir()
    (source_root / "yolo11n.pt").write_bytes(b"PK\x03\x04stale")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "yolo-annotator.exe"))
    monkeypatch.setattr(detector, "PROJECT_ROOT", source_root)
    monkeypatch.chdir(tmp_path)

    # exe 旁边的权重才该被选中；仓库根里的旧文件不应盖过它
    assert detector.resolve_weights("yolo11n.pt") == str((exe_dir / "yolo11n.pt").resolve())


def test_frozen_exe_looks_in_the_unpacked_bundle_too(monkeypatch, tmp_path):
    exe_dir = tmp_path / "dist"
    exe_dir.mkdir()
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "yolo11m.pt").write_bytes(b"PK\x03\x04fake")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "yolo-annotator.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setattr(detector, "PROJECT_ROOT", tmp_path / "nowhere")
    monkeypatch.chdir(tmp_path)

    assert detector.resolve_weights("yolo11m.pt") == str((bundle / "yolo11m.pt").resolve())


def test_weights_search_dirs_has_no_duplicates(monkeypatch, tmp_path):
    monkeypatch.setattr(detector, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)

    dirs = detector.weights_search_dirs()

    assert len(dirs) == len(set(dirs))


def test_the_download_error_tells_where_to_put_the_file(tmp_path):
    message = detector.describe_load_failure(
        "yolo11s.pt", RuntimeError("SSL: certificate verify failed"), project_root=tmp_path
    )

    assert str(tmp_path) in message
