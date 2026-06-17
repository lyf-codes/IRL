from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import yaml

from pipeline.config import PipelineConfig
from pipeline.steps import STEP_ORDER, build_step

logger = logging.getLogger(__name__)


def _write_manifest(cfg: PipelineConfig, completed: list[str], status: str) -> None:
    manifest = {
        "motion_name": cfg.motion_name,
        "video": str(cfg.video_path),
        "status": status,
        "completed_steps": completed,
        "artifacts": {
            "gvhmr_pt": str(cfg.gvhmr_output_pt),
            "retarget_motion": str(cfg.gmr_output_motion),
            "train_dir": str(cfg.train_output_dir),
            "deploy_dir": str(cfg.deploy_output_dir),
        },
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    path = cfg.manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(manifest, f, allow_unicode=True, sort_keys=False)


def resolve_steps(
    cfg: PipelineConfig,
    from_step: str | None,
    to_step: str | None,
    only: Iterable[str] | None,
) -> list[str]:
    if only:
        selected = list(only)
    else:
        start = STEP_ORDER.index(from_step) if from_step else 0
        end = STEP_ORDER.index(to_step) if to_step else len(STEP_ORDER) - 1
        if start > end:
            raise ValueError(f"from_step({from_step}) 不能晚于 to_step({to_step})")
        selected = STEP_ORDER[start : end + 1]

    invalid = [s for s in selected if s not in STEP_ORDER]
    if invalid:
        raise ValueError(f"未知步骤: {invalid}，可选: {STEP_ORDER}")
    return selected


def run_pipeline(
    cfg: PipelineConfig,
    *,
    from_step: str | None = None,
    to_step: str | None = None,
    only: Iterable[str] | None = None,
    force: bool = False,
) -> None:
    selected = resolve_steps(cfg, from_step, to_step, only)
    completed: list[str] = []
    logger.info("执行步骤: %s", " -> ".join(selected))

    for name in selected:
        if not cfg.step_enabled(name):
            logger.info("跳过已禁用步骤: %s", name)
            continue

        step = build_step(name, cfg)
        if step.is_done() and not force:
            logger.info("步骤已完成，跳过: %s -> %s", name, step.primary_output)
            completed.append(name)
            continue

        step.validate_inputs()
        logger.info("开始步骤: %s", name)
        step.run()
        step.validate_outputs()
        completed.append(name)
        _write_manifest(cfg, completed, status="running" if name != selected[-1] else "done")

    logger.info("流水线完成: %s", cfg.motion_name)
