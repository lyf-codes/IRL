from __future__ import annotations

from pipeline.config import PipelineConfig
from pipeline.steps.base import BaseStep
from pipeline.steps.deploy import DeployStep
from pipeline.steps.gmr import GmrRetargetStep
from pipeline.steps.gvhmr import GvhmrStep
from pipeline.steps.train import TrainStep

STEP_ORDER = ["gvhmr", "gmr", "train", "deploy"]

STEP_CLASSES: dict[str, type[BaseStep]] = {
    "gvhmr": GvhmrStep,
    "gmr": GmrRetargetStep,
    "train": TrainStep,
    "deploy": DeployStep,
}


def build_step(name: str, cfg: PipelineConfig) -> BaseStep:
    try:
        cls = STEP_CLASSES[name]
    except KeyError as exc:
        raise ValueError(f"未知步骤: {name}") from exc
    return cls(cfg)
