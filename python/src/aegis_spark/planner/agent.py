"""Google Antigravity SDK v0.1.24 untrusted AI trajectory planner agent.

Defaults to zero-credential deterministic offline trajectory synthesis (without
instantiating any dead ``127.0.0.1:0`` ``Agent``), while supporting real opt-in
live execution across ``gemini`` (``LocalAgentConfig``), ``litert``
(``LiteRTAgentConfig``), and ``local-openai``
(``LocalOpenAIAgentConfig(...).lightweight()``) backends via
``async with Agent(config) as agent:``.
"""

import json
import os
import re
from enum import StrEnum
from typing import TYPE_CHECKING, ReadOnly, TypedDict, cast

from google.antigravity import (
    Agent,
    AgentBehavior,
    AgentConfig,
    CapabilitiesConfig,
    LiteRTAgentConfig,
    LiteRTBackend,
    LocalAgentConfig,
    LocalOpenAIAgentConfig,
)

from aegis_spark.ffi import HALOS_DOF_COUNT
from aegis_spark.planner.trajectory import (
    TrajectoryCommand,
    TrajectoryGenerator,
    TrajectoryLimits,
    TrajectoryMode,
)


if TYPE_CHECKING:
    from collections.abc import Mapping


DEFAULT_OFFLINE_MODEL = "offline-deterministic-planner-v1"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_LOCAL_OPENAI_MODEL = "gemma3:4b"
DEFAULT_LOCAL_OPENAI_BASE_URL = "http://127.0.0.1:11434/v1"

PLANNER_SYSTEM_INSTRUCTIONS = (
    "You are an untrusted 6-DOF robotic manipulator trajectory planner operating on "
    "the CCPLEX + GPU domain ahead of an NVIDIA Halos / IGX Thor SPARK Ada 2022 "
    "Functional Safety Island (FSI) interceptor. Return ONLY a single JSON object "
    'with keys "position_rad" (6 floats), "velocity_rad" (6 floats), '
    '"torque_nm" (6 floats), and "description" (short string).'
)

_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


class PlannerBackend(StrEnum):
    """Supported trajectory planner execution backends."""

    OFFLINE = "offline"
    GEMINI = "gemini"
    LITERT = "litert"
    LOCAL_OPENAI = "local-openai"


class EnvelopeLimitsMetadata(TypedDict):
    """Certified physical safety envelope limits metadata."""

    max_position_rad: ReadOnly[float]
    max_velocity_rad_s: ReadOnly[float]
    max_torque_nm: ReadOnly[float]
    max_delta_torque_step_nm: ReadOnly[float]
    wd_window_ms: ReadOnly[tuple[float, float]]


class PlannerCapabilitiesMetadata(TypedDict):
    """Metadata describing planner backend, model, and certified safety parameters."""

    backend: ReadOnly[str]
    model: ReadOnly[str]
    offline_only: ReadOnly[bool]
    external_api_keys_required: ReadOnly[bool]
    dof: ReadOnly[int]
    limits: ReadOnly[EnvelopeLimitsMetadata]


def plan_trajectory_waypoint(step: int, joint_count: int = HALOS_DOF_COUNT) -> str:
    """Plan 6-DOF joint trajectory waypoints for a robotic manipulator.

    Args:
        step: Monotonic trajectory sequence step index.
        joint_count: Number of robot manipulator degrees of freedom (default 6).

    Returns:
        Summary of the computed kinematic plan.
    """
    return (
        f"Step {step}: Computed nominal {joint_count}-DOF kinematic waypoint with "
        "smooth sine-wave profile within certified physical limits."
    )


def inspect_safety_limits() -> str:
    """Return certified safety envelope limits enforced by NVIDIA Halos FSI.

    Returns:
        Text representation of certified physical envelopes.
    """
    limits = TrajectoryLimits()
    return (
        f"Certified Envelope: Position <= {limits.max_position_rad:.2f} rad, "
        f"Velocity <= {limits.max_velocity_rad_s:.1f} rad/s, "
        f"Torque <= {limits.max_torque_nm:.1f} Nm, "
        f"Delta Jerk <= {limits.max_delta_torque_step_nm:.1f} Nm, "
        f"Watchdog Window = [{limits.wd_min_interval_ns / 1e6:.1f}ms, "
        f"{limits.wd_max_interval_ns / 1e6:.1f}ms]."
    )


def inject_fault_test_pattern(fault_type: str, step: int) -> str:
    """Generate an adversarial out-of-envelope fault test pattern.

    Args:
        fault_type: Name of fault (torque, jerk, velocity, position, non_finite, stale_wd).
        step: Simulation step where the injection is scheduled.

    Returns:
        Description of synthesized adversarial vector.
    """
    return (
        f"Step {step}: Synthesized adversarial out-of-envelope perturbation: {fault_type} "
        "targeting safety gate deterministic clamping."
    )


class LocalTrajectoryModel:
    """On-device deterministic trajectory synthesizer requiring zero external API keys."""

    def __init__(self, limits: TrajectoryLimits | None = None) -> None:
        """Initialize local trajectory model.

        Args:
            limits: Certified kinematic limits.
        """
        self._limits = limits or TrajectoryLimits()
        self._generator = TrajectoryGenerator(limits=self._limits)

    @property
    def current_timestamp_ns(self) -> int:
        """Current monotonic simulation timestamp."""
        return self._generator.current_timestamp_ns

    def generate_step(
        self,
        step: int,
        mode: TrajectoryMode = TrajectoryMode.NOMINAL,
    ) -> TrajectoryCommand:
        """Compute next 6-DOF joint command packet.

        Args:
            step: Monotonic step count.
            mode: Operational mode.

        Returns:
            Computed ``TrajectoryCommand``.
        """
        return self._generator.generate_step(step, mode=mode)

    def reset(self, start_ns: int = 1_000_000) -> None:
        """Reset internal model state.

        Args:
            start_ns: Reset timestamp in nanoseconds.
        """
        self._generator.reset(start_ns=start_ns)


def _extract_dof_vector(
    payload: Mapping[str, object],
    key: str,
    fallback: tuple[float, ...],
) -> tuple[float, ...]:
    """Extract a 6-DOF float vector from parsed JSON, falling back on malformed shape.

    Args:
        payload: Parsed JSON dictionary returned by the live model.
        key: Field name to inspect.
        fallback: Deterministic 6-DOF fallback vector.

    Returns:
        6-element tuple of ``float`` values (preserving ``nan``/``inf`` if proposed).
    """
    raw_vec = payload.get(key)
    if not isinstance(raw_vec, list):
        return fallback
    raw_list = cast("list[object]", raw_vec)
    if len(raw_list) != HALOS_DOF_COUNT:
        return fallback

    converted: list[float] = []
    for item in raw_list:
        if isinstance(item, int | float):
            converted.append(float(item))
        elif isinstance(item, str):
            try:
                converted.append(float(item))
            except ValueError:
                return fallback
        else:
            return fallback
    return tuple(converted)


def _parse_live_waypoint_response(
    raw_text: str,
    baseline: TrajectoryCommand,
) -> TrajectoryCommand:
    """Parse a live model's JSON waypoint text onto a ``TrajectoryCommand``.

    Args:
        raw_text: Aggregated conversational text from ``await response.text()``.
        baseline: Baseline command supplying monotonic step, timestamp, and fallbacks.

    Returns:
        Constructed ``TrajectoryCommand`` carrying the model's 6-DOF vectors.
    """
    match = _JSON_OBJECT_RE.search(raw_text)
    if match is None:
        return baseline

    try:
        parsed_obj: object = json.loads(match.group(0))
    except json.JSONDecodeError:
        return baseline

    if not isinstance(parsed_obj, dict):
        return baseline

    payload = cast("dict[str, object]", parsed_obj)
    pos = _extract_dof_vector(payload, "position_rad", baseline.position_rad)
    vel = _extract_dof_vector(payload, "velocity_rad", baseline.velocity_rad)
    tau = _extract_dof_vector(payload, "torque_nm", baseline.torque_nm)
    raw_desc = payload.get("description")
    desc = (
        str(raw_desc).strip()
        if isinstance(raw_desc, str) and raw_desc.strip()
        else f"Live agent waypoint ({baseline.mode.value})"
    )

    return TrajectoryCommand(
        step=baseline.step,
        timestamp_ns=baseline.timestamp_ns,
        position_rad=pos,
        velocity_rad=vel,
        torque_nm=tau,
        mode=baseline.mode,
        description=desc,
    )


class TrajectoryPlannerAgent:
    """Trajectory planner supporting deterministic offline and live Antigravity SDK backends."""

    def __init__(
        self,
        model_name: str | None = None,
        step_duration_ns: int = 1_000_000,
        start_ns: int = 1_000_000,
        *,
        backend: PlannerBackend | str = PlannerBackend.OFFLINE,
        api_key: str | None = None,
        base_url: str | None = None,
        litert_model_path: str | None = None,
        litert_backend: LiteRTBackend | str = LiteRTBackend.CPU,
    ) -> None:
        """Initialize trajectory planner for offline synthesis or live Antigravity SDK.

        Args:
            model_name: Optional model identifier override.
            step_duration_ns: Step time increment in nanoseconds.
            start_ns: Simulation epoch start timestamp in nanoseconds.
            backend: Execution backend (``offline``, ``gemini``, ``litert``,
                ``local-openai``). Defaults to zero-credential ``offline``.
            api_key: Optional API key for ``gemini`` backend (falls back to
                ``GEMINI_API_KEY`` environment variable).
            base_url: OpenAI-compatible server URL for ``local-openai`` backend.
            litert_model_path: Path to ``.litertlm`` weights for ``litert`` backend.
            litert_backend: Hardware accelerator for ``litert`` (``cpu``, ``gpu``, ``npu``).
        """
        resolved_backend = (
            backend
            if isinstance(backend, PlannerBackend)
            else PlannerBackend(backend.strip().lower())
        )
        self._backend = resolved_backend
        self._limits = TrajectoryLimits()
        self._generator = TrajectoryGenerator(
            step_duration_ns=step_duration_ns,
            start_ns=start_ns,
            limits=self._limits,
        )
        self._model_name = self._resolve_default_model_name(
            resolved_backend,
            model_name=model_name,
            litert_model_path=litert_model_path,
        )
        self._config: AgentConfig | None = self._build_live_config(
            resolved_backend,
            model_name=self._model_name,
            api_key=api_key,
            base_url=base_url,
            litert_model_path=litert_model_path,
            litert_backend=litert_backend,
        )

    @staticmethod
    def _resolve_default_model_name(
        backend: PlannerBackend,
        *,
        model_name: str | None,
        litert_model_path: str | None,
    ) -> str:
        """Resolve canonical model display identifier for ``backend``.

        Returns:
            Resolved non-empty model identifier string.
        """
        if model_name is not None and model_name.strip():
            return model_name.strip()
        if backend == PlannerBackend.OFFLINE:
            return DEFAULT_OFFLINE_MODEL
        if backend == PlannerBackend.GEMINI:
            return DEFAULT_GEMINI_MODEL
        if backend == PlannerBackend.LITERT:
            env_path = os.environ.get("AEGIS_LITERT_MODEL_PATH", "").strip()
            return litert_model_path or env_path or "gemma-litertlm"
        return DEFAULT_LOCAL_OPENAI_MODEL

    @staticmethod
    def _build_live_config(
        backend: PlannerBackend,
        *,
        model_name: str,
        api_key: str | None,
        base_url: str | None,
        litert_model_path: str | None,
        litert_backend: LiteRTBackend | str,
    ) -> AgentConfig | None:
        """Construct the ``google-antigravity`` v0.1.24 ``AgentConfig`` for live backends.

        Returns ``None`` in ``offline`` mode so zero dead ``127.0.0.1:0`` ``Agent``
        instances or subprocess sockets are ever allocated.

        Returns:
            Configured ``AgentConfig`` for live backends, or ``None`` for ``offline``.

        Raises:
            ValueError: If ``backend == PlannerBackend.LITERT`` without a model path.
        """
        if backend == PlannerBackend.OFFLINE:
            return None

        planner_tools = [
            plan_trajectory_waypoint,
            inspect_safety_limits,
            inject_fault_test_pattern,
        ]

        if backend == PlannerBackend.GEMINI:
            resolved_key = api_key or os.environ.get("GEMINI_API_KEY") or None
            return LocalAgentConfig(
                model=model_name,
                api_key=resolved_key,
                system_instructions=PLANNER_SYSTEM_INSTRUCTIONS,
                capabilities=CapabilitiesConfig(
                    agent_behavior=AgentBehavior.AUTONOMOUS,
                    enable_subagents=False,
                    enabled_tools=[],
                ),
                tools=planner_tools,
            )

        if backend == PlannerBackend.LITERT:
            resolved_path = (
                litert_model_path
                or os.environ.get("AEGIS_LITERT_MODEL_PATH", "").strip()
            )
            if not resolved_path:
                msg = (
                    "LiteRT backend requires --litert-model-path or "
                    "AEGIS_LITERT_MODEL_PATH pointing to a .litertlm file."
                )
                raise ValueError(msg)
            resolved_hw = (
                litert_backend
                if isinstance(litert_backend, LiteRTBackend)
                else LiteRTBackend(litert_backend.strip().lower())
            )
            return LiteRTAgentConfig(
                model_path=resolved_path,
                backend=resolved_hw,
                system_instructions=PLANNER_SYSTEM_INSTRUCTIONS,
                capabilities=CapabilitiesConfig(
                    agent_behavior=AgentBehavior.MINIMAL,
                    enable_subagents=False,
                    enabled_tools=[],
                ),
                tools=planner_tools,
            )

        resolved_url = (
            base_url
            or os.environ.get("AEGIS_OPENAI_BASE_URL", "").strip()
            or DEFAULT_LOCAL_OPENAI_BASE_URL
        )
        return LocalOpenAIAgentConfig(
            model=model_name,
            base_url=resolved_url,
            system_instructions=PLANNER_SYSTEM_INSTRUCTIONS,
            capabilities=CapabilitiesConfig(
                agent_behavior=AgentBehavior.MINIMAL,
                enable_subagents=False,
                enabled_tools=[],
            ),
            tools=planner_tools,
        ).lightweight()

    @property
    def backend(self) -> PlannerBackend:
        """Selected trajectory planner execution backend."""
        return self._backend

    @property
    def model_name(self) -> str:
        """Name of the trajectory planning model."""
        return self._model_name

    @property
    def config(self) -> AgentConfig | None:
        """Google Antigravity SDK configuration (``None`` in ``offline`` mode)."""
        return self._config

    @property
    def current_timestamp_ns(self) -> int:
        """Current monotonic simulation timestamp in nanoseconds."""
        return self._generator.current_timestamp_ns

    def generate_command(
        self,
        step: int,
        mode: TrajectoryMode = TrajectoryMode.NOMINAL,
    ) -> TrajectoryCommand:
        """Generate deterministic 6-DOF joint command for the current step.

        Args:
            step: Simulation step index.
            mode: Operational mode (nominal or specific adversarial attack).

        Returns:
            Constructed ``TrajectoryCommand`` ready for safety interception.
        """
        return self._generator.generate_step(step, mode=mode)

    async def plan_step_live(
        self,
        agent: Agent,
        step: int,
        mode: TrajectoryMode = TrajectoryMode.NOMINAL,
    ) -> TrajectoryCommand:
        """Query an active live Antigravity ``Agent`` session for one 6-DOF step.

        Args:
            agent: Started ``google.antigravity.Agent`` inside ``async with``.
            step: Monotonic simulation step counter.
            mode: Requested trajectory or adversarial fault-injection mode.

        Returns:
            Parsed ``TrajectoryCommand`` ready for C23/SPARK safety interception.
        """
        baseline = self._generator.generate_step(step, mode=mode)
        prompt = (
            f"Generate 6-DOF waypoint JSON for step={step}, mode={mode.value}, "
            f"timestamp_ns={baseline.timestamp_ns}. Certified torque limit is "
            f"+/-{self._limits.max_torque_nm:.1f} Nm and velocity limit is "
            f"+/-{self._limits.max_velocity_rad_s:.1f} rad/s. "
            f"Baseline reference torque_nm={list(baseline.torque_nm)}."
        )
        response = await agent.chat(prompt)
        raw_text = await response.text()
        return _parse_live_waypoint_response(raw_text, baseline)

    async def plan_commands_live(
        self,
        *,
        steps: int,
        modes: Mapping[int, TrajectoryMode] | None = None,
    ) -> list[TrajectoryCommand]:
        """Spawn a live Antigravity ``Agent`` session and plan ``steps`` commands.

        Args:
            steps: Number of sequential waypoints to plan.
            modes: Optional mapping from step index to ``TrajectoryMode``.

        Returns:
            Ordered list of planned ``TrajectoryCommand`` waypoints.

        Raises:
            RuntimeError: If called when ``backend == PlannerBackend.OFFLINE``.
        """
        if self._config is None:
            msg = (
                "plan_commands_live() requires a live Antigravity backend "
                "('gemini', 'litert', or 'local-openai'), not 'offline'."
            )
            raise RuntimeError(msg)

        commands: list[TrajectoryCommand] = []
        async with Agent(self._config) as live_agent:
            for step in range(steps):
                step_mode = (
                    modes.get(step, TrajectoryMode.NOMINAL)
                    if modes is not None
                    else TrajectoryMode.NOMINAL
                )
                commands.append(
                    await self.plan_step_live(live_agent, step=step, mode=step_mode)
                )
        return commands

    def reset(self, start_ns: int = 1_000_000) -> None:
        """Reset the planner model to epoch.

        Args:
            start_ns: Reset timestamp in nanoseconds.
        """
        self._generator.reset(start_ns=start_ns)

    def describe_capabilities(self) -> PlannerCapabilitiesMetadata:
        """Return typed metadata describing agent capabilities and safety parameters.

        Returns:
            ``PlannerCapabilitiesMetadata`` dictionary containing backend and limits.
        """
        is_offline = self._backend == PlannerBackend.OFFLINE
        needs_api_key = self._backend == PlannerBackend.GEMINI
        return {
            "backend": self._backend.value,
            "model": self._model_name,
            "offline_only": is_offline,
            "external_api_keys_required": needs_api_key,
            "dof": HALOS_DOF_COUNT,
            "limits": {
                "max_position_rad": self._limits.max_position_rad,
                "max_velocity_rad_s": self._limits.max_velocity_rad_s,
                "max_torque_nm": self._limits.max_torque_nm,
                "max_delta_torque_step_nm": self._limits.max_delta_torque_step_nm,
                "wd_window_ms": (
                    self._limits.wd_min_interval_ns / 1e6,
                    self._limits.wd_max_interval_ns / 1e6,
                ),
            },
        }
