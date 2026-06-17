from __future__ import annotations

import argparse
import logging
import sys

from pipeline.config import PipelineConfig
from pipeline.runner import run_pipeline
from pipeline.steps import STEP_ORDER


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="人形跳舞流水线: MP4 -> GVHMR -> GMR -> RL训练 -> 真机部署",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config/pipeline.yaml",
        help="配置文件路径",
    )
    parser.add_argument(
        "--from",
        dest="from_step",
        choices=STEP_ORDER,
        help="从哪一步开始（含）",
    )
    parser.add_argument(
        "--to",
        dest="to_step",
        choices=STEP_ORDER,
        help="执行到哪一步（含）",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        choices=STEP_ORDER,
        help="只执行指定步骤，可多个",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="即使输出已存在也重新执行",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只打印命令，不实际执行",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="输出 DEBUG 日志",
    )
    parser.add_argument(
        "command",
        choices=["run", "status"],
        help="run=执行流水线, status=查看产物状态",
    )
    return parser


def cmd_status(cfg: PipelineConfig) -> None:
    checks = {
        "gvhmr": cfg.gvhmr_output_pt,
        "gmr": cfg.gmr_output_motion,
        "train": cfg.train_output_dir / "train_meta.json",
        "deploy": cfg.deploy_output_dir / "deploy_meta.json",
    }
    print(f"motion_name: {cfg.motion_name}")
    print(f"video:       {cfg.video_path}")
    print(f"artifacts:   {cfg.artifacts_dir}")
    print("-" * 60)
    for step, path in checks.items():
        mark = "OK" if path.exists() else "MISSING"
        print(f"[{mark:7}] {step:8} -> {path}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    cfg = PipelineConfig.load(args.config)
    if args.dry_run:
        cfg.runtime["dry_run"] = True

    if args.command == "status":
        cmd_status(cfg)
        return 0

    try:
        run_pipeline(
            cfg,
            from_step=args.from_step,
            to_step=args.to_step,
            only=args.only,
            force=args.force,
        )
    except Exception:
        logging.exception("流水线执行失败")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
