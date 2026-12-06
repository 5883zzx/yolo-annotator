from __future__ import annotations

from yolo_annotator.classmap import ClassMap


def test_dict_names_from_model():
    names = ClassMap.from_model_names({0: "potted plant", 1: "carrot"})
    assert names.name(1) == "carrot"
    assert len(names) == 2


def test_list_names_are_indexed():
    names = ClassMap.from_model_names(["a", "b"])
    assert names.name(1) == "b"


def test_unknown_id_is_readable():
    assert ClassMap({0: "a"}).name(9) == "class_9"
