from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from pipeline.config import PipelineConfig
from pipeline.utils import build_conda_prefix, run_command


class BaseStep(ABC):
    name: str

    def __init__(self, cfg: PipelineConfig) -> None:
        self.cfg = cfg
        self.runtime = cfg.runtime
        self.step_cfg = cfg.step_cfg(self.name)

    @property
    def dry_run(self) -> bool:
        return bool(self.runtime.get("dry_run", False))

    @property
    def use_conda(self) -> bool:
        return bool(self.runtime.get("use_conda", True))

    @property
    def conda_env(self) -> str | None:
        return self.step_cfg.get("conda_env")

    @property
    @abstractmethod
    def primary_output(self) -> Path:
        ...

    def is_done(self) -> bool:
        return self.primary_output.exists()

    def validate_inputs(self) -> None:
        return

    def validate_outputs(self) -> None:
        if self.dry_run:
            return
        if not self.primary_output.exists():
            raise FileNotFoundError(
                f"步骤 {self.name} 执行后未找到输出: {self.primary_output}"
            )

    @abstractmethod
    def run(self) -> None:
        ...

    def _exec(
        self,
        cmd: list[str],
        *,
        cwd: Path | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> None:
        prefix = build_conda_prefix(self.use_conda, self.conda_env)
        full_cmd = [*prefix, *cmd] if prefix else cmd
        env = dict(extra_env or {})
        cuda_device = self.runtime.get("cuda_device")
        if cuda_device is not None:
            env.setdefault("CUDA_VISIBLE_DEVICES", str(cuda_device))
        run_command(full_cmd, cwd=cwd, env=env or None, dry_run=self.dry_run)
