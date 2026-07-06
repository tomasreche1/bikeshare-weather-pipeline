"""Load and expose pipeline configuration from config.yaml."""

from pathlib import Path

import yaml

# Project root = one level above src/
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    """Read config.yaml from the project root and resolve paths to absolute."""
    config_path = PROJECT_ROOT / "config.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    # Resolve relative paths against the project root so the pipeline
    # works no matter which directory it is launched from.
    for key, value in cfg["paths"].items():
        cfg["paths"][key] = str(PROJECT_ROOT / value)

    return cfg
