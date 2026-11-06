"""Load the single assumptions file."""

from __future__ import annotations

import copy
from pathlib import Path

import yaml

from . import CONFIG_PATH


def load_config(path: Path | str = CONFIG_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def with_overrides(cfg: dict, overrides: dict) -> dict:
    """Return a deep copy of ``cfg`` with dotted-path overrides applied.

    >>> with_overrides({"a": {"b": 1}}, {"a.b": 2})["a"]["b"]
    2
    """
    out = copy.deepcopy(cfg)
    for dotted, value in overrides.items():
        node = out
        keys = dotted.split(".")
        for key in keys[:-1]:
            node = node[key]
        if keys[-1] not in node:
            raise KeyError(f"unknown config key: {dotted}")
        node[keys[-1]] = value
    return out
