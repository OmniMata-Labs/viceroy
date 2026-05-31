"""Unit tests for scripts/config_loader.py."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

from config_loader import load_raw, load_string


class TestLoadString:
    def test_load_string_basic(self):
        result = load_string("viceroy:\n  name: test")
        assert result == {"viceroy": {"name": "test"}}

    def test_load_string_empty(self):
        result = load_string("")
        assert result == {}

    def test_load_string_list(self):
        result = load_string("items:\n  - a\n  - b\n  - c")
        assert result == {"items": ["a", "b", "c"]}

    def test_load_string_with_root(self, tmp_path):
        result = load_string("key: value", root=tmp_path)
        assert result == {"key": "value"}


class TestInclude:
    def test_include_resolves_nested_files(self, tmp_path):
        # Create a file to include
        inner = tmp_path / "inner.yml"
        inner.write_text("inner_key: inner_value")

        # Create the main file that includes it
        main = tmp_path / "main.yml"
        main.write_text(f"outer:\n  data: !include inner.yml")

        result = load_raw(main)
        assert result["outer"]["data"] == {"inner_key": "inner_value"}

    def test_include_optional_skips_missing_file(self, tmp_path):
        main = tmp_path / "main.yml"
        main.write_text("data: !include_optional nonexistent.yml\nfallback: ok")

        result = load_raw(main)
        assert result["data"] is None
        assert result["fallback"] == "ok"

    def test_include_dir_merges_dicts_from_directory(self, tmp_path):
        inc_dir = tmp_path / "conf.d"
        inc_dir.mkdir()

        (inc_dir / "a.yml").write_text("alpha: 1")
        (inc_dir / "b.yml").write_text("beta: 2")

        main = tmp_path / "main.yml"
        main.write_text("merged: !include_dir conf.d")

        result = load_raw(main)
        assert result["merged"]["alpha"] == 1
        assert result["merged"]["beta"] == 2

    def test_circular_include_raises_clear_error(self, tmp_path):
        file_a = tmp_path / "a.yml"
        file_b = tmp_path / "b.yml"

        file_a.write_text("data: !include b.yml")
        file_b.write_text("data: !include a.yml")

        with pytest.raises(yaml.YAMLError, match="[Cc]ircular"):
            load_raw(file_a)

    def test_include_path_relative_to_including_file(self, tmp_path):
        sub = tmp_path / "sub"
        sub.mkdir()

        (sub / "nested.yml").write_text("nested: true")

        main = tmp_path / "main.yml"
        main.write_text("data: !include sub/nested.yml")

        result = load_raw(main)
        assert result["data"]["nested"] is True

    def test_include_missing_file_raises_error(self, tmp_path):
        main = tmp_path / "main.yml"
        main.write_text("data: !include nonexistent.yml")

        with pytest.raises(FileNotFoundError):
            load_raw(main)


class TestLoadRaw:
    def test_load_raw_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            load_raw(Path("/nonexistent/config.yml"))

    def test_load_raw_returns_dict(self, tmp_path):
        config = tmp_path / "config.yml"
        config.write_text("key: value\nnested:\n  sub: data")

        result = load_raw(config)
        assert isinstance(result, dict)
        assert result["key"] == "value"
        assert result["nested"]["sub"] == "data"

    def test_load_raw_empty_file(self, tmp_path):
        config = tmp_path / "empty.yml"
        config.write_text("")

        result = load_raw(config)
        assert result == {}
