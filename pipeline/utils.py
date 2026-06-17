from __future__ import annotations

import logging
import os
import shlex
import subprocess
from pathlib import Path
from typing import Sequence

logger = logging.getLogger(__name__)


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def repo_exists(path: Path, name: str, *, dry_run: bool = False) -> None:
    if path.exists():
        return
    msg = (
        f"未找到 {name} 仓库: {path}\n"
        f"请在 config/pipeline.yaml 的 external_repos.{name} 中配置正确路径"
    )
    if dry_run:
        logger.warning("[dry-run] %s", msg)
        return
    raise FileNotFoundError(msg)


def build_conda_prefix(use_conda: bool, conda_env: str | None) -> list[str]:
    if not use_conda or not conda_env:
        return []
    return ["conda", "run", "--no-capture-output", "-n", conda_env]


def run_command(
    cmd: Sequence[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    dry_run: bool = False,
) -> None:
    display = " ".join(shlex.quote(part) for part in cmd)
    logger.info("执行命令 [%s]: %s", cwd or ".", display)
    if dry_run:
        return

    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=merged_env, check=True)


def symlink_or_copy(src: Path, dst: Path) -> None:
    ensure_dir(dst.parent)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    try:
        dst.symlink_to(src)
    except OSError:
        import shutil

        shutil.copy2(src, dst)
