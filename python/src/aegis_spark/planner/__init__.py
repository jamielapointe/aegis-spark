"""Aegis-SPARK Untrusted AI Trajectory Planner & Safety Supervisor Demonstration.

Provides deterministic zero-credential offline trajectory synthesis alongside
opt-in live Google Antigravity SDK v0.1.24 agent backends (``gemini``, ``litert``,
``local-openai``), 6-DOF adversarial fault injection, C23 ABI bridge to
``libaegis_spark``, and Rich terminal telemetry.
"""

from aegis_spark.planner.agent import (
    EnvelopeLimitsMetadata,
    LocalTrajectoryModel,
    PlannerBackend,
    PlannerCapabilitiesMetadata,
    TrajectoryPlannerAgent,
    inject_fault_test_pattern,
    inspect_safety_limits,
    plan_trajectory_waypoint,
)
from aegis_spark.planner.runner import (
    SimulationConfig,
    main,
    run_simulation,
    run_simulation_async,
)
from aegis_spark.planner.safety_bridge import (
    SafetyBridge,
    SafetyInterceptionResult,
)
from aegis_spark.planner.telemetry import TelemetryDashboard
from aegis_spark.planner.trajectory import (
    TrajectoryCommand,
    TrajectoryGenerator,
    TrajectoryLimits,
    TrajectoryMode,
)


__all__ = [
    "EnvelopeLimitsMetadata",
    "LocalTrajectoryModel",
    "PlannerBackend",
    "PlannerCapabilitiesMetadata",
    "SafetyBridge",
    "SafetyInterceptionResult",
    "SimulationConfig",
    "TelemetryDashboard",
    "TrajectoryCommand",
    "TrajectoryGenerator",
    "TrajectoryLimits",
    "TrajectoryMode",
    "TrajectoryPlannerAgent",
    "inject_fault_test_pattern",
    "inspect_safety_limits",
    "main",
    "plan_trajectory_waypoint",
    "run_simulation",
    "run_simulation_async",
]
