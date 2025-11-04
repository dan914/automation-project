from __future__ import annotations
import pathlib
import yaml

DEFAULT_CFG = pathlib.Path("config/config.yaml")

def load_config(path: str | None = None) -> dict:
    cfg_path = pathlib.Path(path or DEFAULT_CFG)
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
