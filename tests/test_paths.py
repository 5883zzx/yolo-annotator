from __future__ import annotations

from yolo_annotator import paths as paths_mod


def test_resolve_uses_image_folder_when_writable(tmp_path):
    folder = tmp_path / "杂草 图片"
    folder.mkdir()
    resolved = paths_mod.resolve(folder)
    assert resolved.fell_back is False
    assert resolved.labels_dir == folder / "labels"
    assert resolved.draft_file == folder / ".annotator" / "drafts.json"


def test_list_images_filters_and_natural_sorts(tmp_path):
    for name in ["b.jpeg", "a.PNG", "c.txt", "img10.jpg", "img2.jpg"]:
        (tmp_path / name).write_bytes(b"x")
    found = [p.name for p in paths_mod.list_images(tmp_path)]
    assert found == ["a.PNG", "b.jpeg", "img2.jpg", "img10.jpg"]


def test_resolve_falls_back_when_unwritable(tmp_path, monkeypatch):
    folder = tmp_path / "readonly"
    folder.mkdir()
    resolved = paths_mod.resolve(folder)
    monkeypatch.setattr(paths_mod, "_is_writable", lambda _p: False)
    monkeypatch.setattr(paths_mod, "local_app_data_dir", lambda: tmp_path / "local")
    fallback = paths_mod.resolve(folder)
    assert fallback.fell_back is True
    assert fallback.root == (tmp_path / "local" / paths_mod._dir_key(folder))
    assert (fallback.root / "source.txt").exists()
    assert resolved.fell_back is False
