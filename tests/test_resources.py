from pathlib import Path

import pytest

from core.resources import resource_path


def test_source_resource_path_uses_repository_root(monkeypatch):
    monkeypatch.delattr("sys._MEIPASS", raising=False)
    result = resource_path("templates/skeletons/sl-bento.json")
    assert result.is_absolute()
    assert result.name == "sl-bento.json"
    assert result.parent.name == "skeletons"


def test_frozen_resource_path_uses_pyinstaller_root(monkeypatch, tmp_path):
    monkeypatch.setattr("sys._MEIPASS", str(tmp_path), raising=False)
    assert resource_path("templates/skeletons/sl-bento.json") == (
        tmp_path / "templates" / "skeletons" / "sl-bento.json"
    )


@pytest.mark.parametrize("relative", ["../outside.json", "templates/../../outside.json"])
def test_resource_path_rejects_parent_traversal(relative):
    with pytest.raises(ValueError, match="escape"):
        resource_path(relative)


def test_resource_path_rejects_absolute_paths(tmp_path):
    with pytest.raises(ValueError, match="relative"):
        resource_path(tmp_path / "file.json")
