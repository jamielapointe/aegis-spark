"""Aegis-SPARK Untrusted AI Trajectory Planner & Safety Supervisor Demonstration.

Package providing Google Antigravity SDK agent integration, 6-DOF trajectory
generation with adversarial fault injection, C23 ABI bridge to libaegis_spark,
and live Rich terminal telemetry.
"""

from simulation.agent_planner_demo.agent import (
    LocalTrajectoryModel,
    TrajectoryPlannerAgent,
    inject_fault_test_pattern,
    inspect_safety_limits,
    plan_trajectory_waypoint,
)
from simulation.agent_planner_demo.runner import SimulationConfig, main, run_simulation
from simulation.agent_planner_demo.safety_bridge import (
    SafetyBridge,
    SafetyInterceptionResult,
)
from simulation.agent_planner_demo.telemetry import TelemetryDashboard
from simulation.agent_planner_demo.trajectory import (
    TrajectoryCommand,
    TrajectoryGenerator,
    TrajectoryLimits,
    TrajectoryMode,
)


__all__ = [
    "LocalTrajectoryModel",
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
]
