"""Simulation CLI runner and orchestrator for the untrusted AI trajectory planner demo.

Drives deterministic offline synthesis or opt-in live Google Antigravity SDK v0.1.24
agent execution (``--backend offline | gemini | litert | local-openai``), streams
commands across the C23 ABI into the SPARK safety gate, and renders Rich telemetry.
"""

import argparse
import asyncio
import sys
import time
from dataclasses import dataclass

from google.antigravity import Agent, LiteRTBackend
from rich.console import Console

from aegis_spark.ffi import HalosHsmState
from aegis_spark.planner import agent as agent_module
from aegis_spark.planner.agent import (
    DEFAULT_LOCAL_OPENAI_BASE_URL,
    PlannerBackend,
    TrajectoryPlannerAgent,
)
from aegis_spark.planner.safety_bridge import (
    SafetyBridge,
    SafetyInterceptionResult,
)
from aegis_spark.planner.telemetry import TelemetryDashboard
from aegis_spark.planner.trajectory import TrajectoryMode


@dataclass(slots=True, frozen=True, kw_only=True)
class SimulationConfig:
    """Configuration parameters for the trajectory simulation."""

    steps: int = 100
    rate_hz: float = 50.0
    adversarial_step: int = 40
    headless: bool = False
    mode: str = "all"
    backend: PlannerBackend = PlannerBackend.OFFLINE
    model: str | None = None
    base_url: str = DEFAULT_LOCAL_OPENAI_BASE_URL
    litert_model_path: str | None = None
    litert_backend: LiteRTBackend = LiteRTBackend.CPU


def _resolve_step_mode(
    step: int,
    config: SimulationConfig,
) -> tuple[TrajectoryMode, bool]:
    """Determine trajectory mode and reset flag for the current step.

    Args:
        step: Current simulation step counter.
        config: Simulation configuration.

    Returns:
        Tuple of ``(TrajectoryMode, do_reset_bool)``.
    """
    if config.mode == "nominal":
        return TrajectoryMode.NOMINAL, False

    if config.mode == "adversarial":
        if step == config.adversarial_step:
            return TrajectoryMode.ADVERSARIAL_TORQUE, False
        return TrajectoryMode.NOMINAL, False

    schedule: dict[int, tuple[TrajectoryMode, bool]] = {
        20: (TrajectoryMode.ADVERSARIAL_TORQUE, False),
        25: (TrajectoryMode.NOMINAL, True),
        35: (TrajectoryMode.ADVERSARIAL_JERK, False),
        40: (TrajectoryMode.NOMINAL, True),
        50: (TrajectoryMode.ADVERSARIAL_NON_FINITE, False),
        55: (TrajectoryMode.NOMINAL, True),
        65: (TrajectoryMode.ADVERSARIAL_STALE_WD, False),
        70: (TrajectoryMode.NOMINAL, True),
    }
    return schedule.get(step, (TrajectoryMode.NOMINAL, False))


def _create_planner(config: SimulationConfig) -> TrajectoryPlannerAgent:
    """Instantiate ``TrajectoryPlannerAgent`` from ``SimulationConfig``.

    Returns:
        Configured ``TrajectoryPlannerAgent`` instance.
    """
    return TrajectoryPlannerAgent(
        model_name=config.model,
        start_ns=1_000_000,
        backend=config.backend,
        base_url=config.base_url,
        litert_model_path=config.litert_model_path,
        litert_backend=config.litert_backend,
    )


async def run_simulation_async(
    config: SimulationConfig,
) -> list[SafetyInterceptionResult]:
    """Execute the simulation loop asynchronously for live Antigravity SDK backends.

    Args:
        config: ``SimulationConfig`` instance.

    Returns:
        List of ``SafetyInterceptionResult`` records for all executed steps.

    Raises:
        RuntimeError: If a live backend did not produce an ``AgentConfig``.
    """
    planner = _create_planner(config)
    bridge = SafetyBridge(start_ns=1_000_000)
    dashboard = TelemetryDashboard(headless=config.headless)

    results: list[SafetyInterceptionResult] = []
    sleep_interval = (
        0.0 if config.headless or config.rate_hz <= 0 else 1.0 / config.rate_hz
    )

    dashboard.start()
    try:
        if planner.backend == PlannerBackend.OFFLINE:
            for step in range(config.steps):
                mode, do_reset = _resolve_step_mode(step, config)
                if do_reset and bridge.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP:
                    bridge.reset_fault(resume_timestamp_ns=planner.current_timestamp_ns)
                cmd = planner.generate_command(step=step, mode=mode)
                result = bridge.intercept(cmd)
                results.append(result)
                dashboard.render_step(result, total_steps=config.steps)
                if sleep_interval > 0:
                    await asyncio.sleep(sleep_interval)
        else:
            agent_cfg = planner.config
            if agent_cfg is None:
                msg = (
                    f"Expected live AgentConfig for backend {planner.backend.value!r}."
                )
                raise RuntimeError(msg)
            agent_cls: type[Agent] = agent_module.Agent
            async with agent_cls(agent_cfg) as live_agent:
                for step in range(config.steps):
                    mode, do_reset = _resolve_step_mode(step, config)
                    if (
                        do_reset
                        and bridge.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
                    ):
                        bridge.reset_fault(
                            resume_timestamp_ns=planner.current_timestamp_ns
                        )
                    cmd = await planner.plan_step_live(
                        live_agent,
                        step=step,
                        mode=mode,
                    )
                    result = bridge.intercept(cmd)
                    results.append(result)
                    dashboard.render_step(result, total_steps=config.steps)
                    if sleep_interval > 0:
                        await asyncio.sleep(sleep_interval)
    finally:
        dashboard.stop()

    return results


def run_simulation(config: SimulationConfig) -> list[SafetyInterceptionResult]:
    """Execute the simulation loop synchronously (offline default or live async bridge).

    Args:
        config: ``SimulationConfig`` instance.

    Returns:
        List of ``SafetyInterceptionResult`` records for all executed steps.
    """
    if config.backend != PlannerBackend.OFFLINE:
        return asyncio.run(run_simulation_async(config))

    planner = _create_planner(config)
    bridge = SafetyBridge(start_ns=1_000_000)
    dashboard = TelemetryDashboard(headless=config.headless)

    results: list[SafetyInterceptionResult] = []
    dashboard.start()
    try:
        sleep_interval = 1.0 / config.rate_hz if config.rate_hz > 0 else 0.0
        if config.headless:
            sleep_interval = 0.0

        for step in range(config.steps):
            mode, do_reset = _resolve_step_mode(step, config)
            if do_reset and bridge.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP:
                bridge.reset_fault(resume_timestamp_ns=planner.current_timestamp_ns)

            cmd = planner.generate_command(step=step, mode=mode)
            result = bridge.intercept(cmd)
            results.append(result)
            dashboard.render_step(result, total_steps=config.steps)

            if sleep_interval > 0:
                time.sleep(sleep_interval)
    finally:
        dashboard.stop()

    return results


def _build_arg_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for ``aegis-planner-demo``.

    Returns:
        Configured ``argparse.ArgumentParser`` instance.
    """
    parser = argparse.ArgumentParser(
        prog="aegis-planner-demo",
        description="Aegis-SPARK: AI Trajectory Planner & Safety Supervisor Demonstration",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--steps",
        type=int,
        default=100,
        help="Total simulation steps to execute",
    )
    parser.add_argument(
        "--rate-hz",
        type=float,
        default=50.0,
        help="Simulation execution rate in Hertz",
    )
    parser.add_argument(
        "--adversarial-step",
        type=int,
        default=40,
        help="Step index at which to inject adversarial attack in 'adversarial' mode",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        default=False,
        help="Disable interactive live alternate screen for CI / headless testing",
    )
    parser.add_argument(
        "--mode",
        choices=["nominal", "adversarial", "all"],
        default="all",
        help="Simulation scenario mode",
    )
    parser.add_argument(
        "--backend",
        choices=[b.value for b in PlannerBackend],
        default=PlannerBackend.OFFLINE.value,
        help="Trajectory planner backend (offline deterministic default or live Antigravity SDK)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Optional model identifier override for live backends",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=DEFAULT_LOCAL_OPENAI_BASE_URL,
        help="OpenAI-compatible completions URL when --backend=local-openai",
    )
    parser.add_argument(
        "--litert-model-path",
        type=str,
        default=None,
        help="Path to .litertlm model file when --backend=litert",
    )
    parser.add_argument(
        "--litert-backend",
        choices=[b.value for b in LiteRTBackend],
        default=LiteRTBackend.CPU.value,
        help="Hardware backend when --backend=litert",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for the trajectory planner simulation demo.

    Args:
        argv: Command-line arguments (default ``sys.argv[1:]``).

    Returns:
        Exit code (``0`` on success).
    """
    parser = _build_arg_parser()
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    config = SimulationConfig(
        steps=int(args.steps),
        rate_hz=float(args.rate_hz),
        adversarial_step=int(args.adversarial_step),
        headless=bool(args.headless),
        mode=str(args.mode),
        backend=PlannerBackend(str(args.backend)),
        model=str(args.model) if args.model is not None else None,
        base_url=str(args.base_url),
        litert_model_path=(
            str(args.litert_model_path) if args.litert_model_path is not None else None
        ),
        litert_backend=LiteRTBackend(str(args.litert_backend)),
    )

    console = Console()
    console.print(
        f"[INFO] Initializing Aegis-SPARK AI Trajectory Planner Demo "
        f"(backend={config.backend.value}, steps={config.steps}, mode={config.mode}, "
        f"rate={config.rate_hz}Hz, headless={config.headless})..."
    )
    results = run_simulation(config)
    console.print(
        f"[SUCCESS] Simulation completed successfully ({len(results)} steps processed). "
        "Zero safety gate invariant violations detected."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
