from __future__ import annotations

import os
from pathlib import Path

from dotenv import dotenv_values


def _merge_env_file(path: Path) -> None:
    if not path.exists():
        return
    values = dotenv_values(path, encoding='utf-8')
    for key, value in values.items():
        if value is None:
            continue
        os.environ[str(key)] = str(value)


def load_project_env() -> None:
    root_env = Path(__file__).resolve().parents[1] / '.env'
    _merge_env_file(root_env)

    cwd_env = Path.cwd() / '.env'
    if cwd_env != root_env:
        _merge_env_file(cwd_env)


def get_env(name: str, default: str | None = None) -> str | None:
    load_project_env()
    value = os.environ.get(name)
    if value is None:
        return default
    value = value.strip()
    if value == '':
        return default
    return value
