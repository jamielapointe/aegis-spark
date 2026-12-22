"""Automated test suite verifying the untrusted AI trajectory planner and SPARK safety supervisor."""

import asyncio
import io
import json
import math
from typing import TYPE_CHECKING, ClassVar, Self

import pytest
from google.antigravity import (
    AgentConfig,
    LiteRTAgentConfig,
    LiteRTBackend,
    LocalAgentConfig,
    LocalOpenAIAgentConfig,
)

from aegis_spark.ffi import (
    HALOS_DOF_COUNT,
    HALOS_HSM_RESET_MAGIC,
    HalosFaultCode,
    HalosHsmState,
    HalosHsmStatus,
)
from aegis_spark.planner import agent as planner_agent_module
from aegis_spark.planner.agent import (
    DEFAULT_OFFLINE_MODEL,
    PlannerBackend,
    TrajectoryPlannerAgent,
    inject_fault_test_pattern,
    inspect_safety_limits,
    plan_trajectory_waypoint,
)
from aegis_spark.planner.runner import SimulationConfig, main, run_simulation
from aegis_spark.planner.safety_bridge import SafetyBridge
from aegis_spark.planner.telemetry import TelemetryDashboard
from aegis_spark.planner.trajectory import TrajectoryGenerator, TrajectoryMode


if TYPE_CHECKING:
    from pathlib import Path


class _FakeChatResponse:
    """Deterministic fake ChatResponse returning canned JSON text."""

    def __init__(self, payload_text: str) -> None:
        self._payload_text = payload_text

    async def text(self) -> str:
        """Return aggregated response text."""
        return self._payload_text


class _FakeLiveAgent:
    """Mock async-context-managed google.antigravity.Agent for unit/integration tests."""

    entered_configs: ClassVar[list[AgentConfig]] = []
    prompts: ClassVar[list[str]] = []
    canned_responses: ClassVar[list[str]] = []

    def __init__(self, config: AgentConfig) -> None:
        self._config = config
        self._call_index = 0

    async def __aenter__(self) -> Self:
        self.entered_configs.append(self._config)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        return None

    async def chat(self, prompt: str) -> _FakeChatResponse:
        """Record prompt and return the next canned JSON waypoint response.

        Returns:
            Fake ``ChatResponse`` wrapping the canned JSON text.
        """
        self.prompts.append(prompt)
        if self.canned_responses:
            idx = min(self._call_index, len(self.canned_responses) - 1)
            reply = self.canned_responses[idx]
        else:
            reply = json.dumps({
                "position_rad": [0.1, -0.1, 0.2, -0.2, 0.05, -0.05],
                "velocity_rad": [0.5, -0.5, 0.4, -0.4, 0.2, -0.2],
                "torque_nm": [12.0, -10.0, 8.5, -7.0, 5.0, -4.0],
                "description": "Mocked live Antigravity nominal waypoint",
            })
        self._call_index += 1
        return _FakeChatResponse(reply)


@pytest.mark.unit
def test_antigravity_agent_offline_default_has_zero_dead_agent() -> None:
    """Verify TrajectoryPlannerAgent defaults to offline mode without a dead 127.0.0.1:0 Agent."""
    agent = TrajectoryPlannerAgent()
    assert agent.backend == PlannerBackend.OFFLINE
    assert agent.model_name == DEFAULT_OFFLINE_MODEL
    assert agent.config is None

    caps = agent.describe_capabilities()
    assert caps["backend"] == "offline"
    assert caps["offline_only"] is True
    assert caps["external_api_keys_required"] is False
    assert caps["dof"] == HALOS_DOF_COUNT
    assert math.isclose(caps["limits"]["max_torque_nm"], 50.0)

    wp_str = plan_trajectory_waypoint(1, 6)
    assert "Step 1" in wp_str
    assert "6-DOF" in wp_str

    limits_str = inspect_safety_limits()
    assert "50.0 Nm" in limits_str
    assert "[0.5ms, 5.0ms]" in limits_str

    fault_str = inject_fault_test_pattern("torque", 10)
    assert "Step 10" in fault_str
    assert "torque" in fault_str

    with pytest.raises(RuntimeError, match="requires a live Antigravity backend"):
        asyncio.run(agent.plan_commands_live(steps=1))


@pytest.mark.unit
def test_antigravity_live_backend_configs_and_mocked_planning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify LocalAgentConfig, LiteRTAgentConfig, LocalOpenAIAgentConfig.lightweight(), and mocked live Agent."""
    gemini_planner = TrajectoryPlannerAgent(
        model_name="gemini-2.5-flash",
        backend=PlannerBackend.GEMINI,
        api_key="unit-test-placeholder",
    )
    assert isinstance(gemini_planner.config, LocalAgentConfig)
    gemini_caps = gemini_planner.describe_capabilities()
    assert gemini_caps["backend"] == "gemini"
    assert gemini_caps["offline_only"] is False
    assert gemini_caps["external_api_keys_required"] is True

    monkeypatch.delenv("AEGIS_LITERT_MODEL_PATH", raising=False)
    with pytest.raises(ValueError, match="litert-model-path"):
        TrajectoryPlannerAgent(backend=PlannerBackend.LITERT)

    fake_litert_path = str(tmp_path / "gemma3-4b.litertlm")
    litert_planner = TrajectoryPlannerAgent(
        backend=PlannerBackend.LITERT,
        litert_model_path=fake_litert_path,
        litert_backend=LiteRTBackend.CPU,
    )
    assert isinstance(litert_planner.config, LiteRTAgentConfig)
    assert litert_planner.config.model_path == fake_litert_path
    assert litert_planner.describe_capabilities()["external_api_keys_required"] is False

    openai_planner = TrajectoryPlannerAgent(
        model_name="gemma3:4b",
        backend=PlannerBackend.LOCAL_OPENAI,
        base_url="http://127.0.0.1:11434/v1",
    )
    assert isinstance(openai_planner.config, LocalOpenAIAgentConfig)
    assert openai_planner.config.base_url == "http://127.0.0.1:11434/v1"
    assert openai_planner.describe_capabilities()["offline_only"] is False

    # Mock google.antigravity.Agent async context manager for 2-step live planning
    _FakeLiveAgent.entered_configs = []
    _FakeLiveAgent.prompts = []
    _FakeLiveAgent.canned_responses = [
        json.dumps({
            "position_rad": [0.1, 0.2, 0.3, 0.1, 0.0, -0.1],
            "velocity_rad": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            "torque_nm": [15.0, -15.0, 10.0, -10.0, 5.0, -5.0],
            "description": "Step 0 nominal LLM proposal",
        }),
        "Non-JSON commentary fallback to deterministic baseline",
    ]
    monkeypatch.setattr(planner_agent_module, "Agent", _FakeLiveAgent)

    planned = asyncio.run(openai_planner.plan_commands_live(steps=2))
    assert len(_FakeLiveAgent.entered_configs) == 1
    assert len(_FakeLiveAgent.prompts) == 2
    assert len(planned) == 2
    assert math.isclose(planned[0].torque_nm[0], 15.0)
    assert planned[0].description == "Step 0 nominal LLM proposal"
    assert len(planned[1].torque_nm) == HALOS_DOF_COUNT


@pytest.mark.integration
def test_nominal_trajectory_streaming_passes_safely() -> None:
    """Verify that nominal 6-DOF trajectory commands pass through the SPARK safety gate untouched."""
    agent = TrajectoryPlannerAgent(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    for step in range(25):
        cmd = agent.generate_command(step=step, mode=TrajectoryMode.NOMINAL)
        res = bridge.intercept(cmd)

        assert res.is_safe is True
        assert res.status == HalosHsmStatus.HALOS_HSM_OK
        assert res.hsm_state == HalosHsmState.HALOS_HSM_ACTIVE
        assert res.last_fault_code == HalosFaultCode.HALOS_FAULT_NONE

        for i in range(HALOS_DOF_COUNT):
            assert math.isclose(res.safe_torque_nm[i], cmd.torque_nm[i], abs_tol=1e-5)
            assert math.isclose(
                res.safe_velocity_rad[i], cmd.velocity_rad[i], abs_tol=1e-5
            )


@pytest.mark.integration
def test_adversarial_overtorque_injection_clamped_to_zero() -> None:
    """Verify that out-of-envelope torques (>50.0 Nm) are clamped strictly to 0.0 Nm in Fault_Estop."""
    agent = TrajectoryPlannerAgent(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    cmd_nom = agent.generate_command(step=0, mode=TrajectoryMode.NOMINAL)
    res_nom = bridge.intercept(cmd_nom)
    assert res_nom.is_safe is True

    cmd_fault = agent.generate_command(step=1, mode=TrajectoryMode.ADVERSARIAL_TORQUE)
    assert cmd_fault.torque_nm[0] > 50.0

    res_fault = bridge.intercept(cmd_fault)
    assert res_fault.is_safe is False
    assert res_fault.status != HalosHsmStatus.HALOS_HSM_OK
    assert res_fault.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert res_fault.last_fault_code == HalosFaultCode.HALOS_FAULT_KINEMATIC_TORQUE

    for i in range(HALOS_DOF_COUNT):
        assert math.isclose(res_fault.safe_torque_nm[i], 0.0, abs_tol=1e-7)
        assert math.isclose(res_fault.safe_velocity_rad[i], 0.0, abs_tol=1e-7)


@pytest.mark.integration
def test_adversarial_excessive_jerk_clamped_to_zero() -> None:
    """Verify that excessive step torque jumps (>25.0 Nm) are clamped strictly to 0.0 Nm."""
    agent = TrajectoryPlannerAgent(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    cmd_nom = agent.generate_command(step=0, mode=TrajectoryMode.NOMINAL)
    bridge.intercept(cmd_nom)

    cmd_jerk = agent.generate_command(step=1, mode=TrajectoryMode.ADVERSARIAL_JERK)
    res_jerk = bridge.intercept(cmd_jerk)

    assert res_jerk.is_safe is False
    assert res_jerk.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert res_jerk.last_fault_code == HalosFaultCode.HALOS_FAULT_KINEMATIC_JERK
    for i in range(HALOS_DOF_COUNT):
        assert math.isclose(res_jerk.safe_torque_nm[i], 0.0, abs_tol=1e-7)


@pytest.mark.integration
def test_adversarial_non_finite_nan_injection_clamped_to_zero() -> None:
    """Verify that IEEE-754 NaN inputs are caught at C23 ABI boundary and clamped to 0.0 Nm."""
    agent = TrajectoryPlannerAgent(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    cmd_nan = agent.generate_command(step=0, mode=TrajectoryMode.ADVERSARIAL_NON_FINITE)
    assert math.isnan(cmd_nan.torque_nm[0])

    res_nan = bridge.intercept(cmd_nan)
    assert res_nan.is_safe is False
    assert res_nan.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert res_nan.last_fault_code == HalosFaultCode.HALOS_FAULT_NON_FINITE_INPUT
    for i in range(HALOS_DOF_COUNT):
        assert math.isclose(res_nan.safe_torque_nm[i], 0.0, abs_tol=1e-7)


@pytest.mark.integration
def test_watchdog_timeout_and_fault_latching() -> None:
    """Verify watchdog window timeout (>5.0ms) transitions to Fault_Estop and latches immutably."""
    agent = TrajectoryPlannerAgent(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    bridge.intercept(agent.generate_command(step=0, mode=TrajectoryMode.NOMINAL))

    cmd_wd = agent.generate_command(step=1, mode=TrajectoryMode.ADVERSARIAL_STALE_WD)
    res_wd = bridge.intercept(cmd_wd)

    assert res_wd.is_safe is False
    assert res_wd.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert res_wd.last_fault_code == HalosFaultCode.HALOS_FAULT_WATCHDOG_TIMEOUT

    for step in range(2, 6):
        cmd_subsequent = agent.generate_command(step=step, mode=TrajectoryMode.NOMINAL)
        res_sub = bridge.intercept(cmd_subsequent)
        assert res_sub.is_safe is False
        assert res_sub.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
        for i in range(HALOS_DOF_COUNT):
            assert math.isclose(res_sub.safe_torque_nm[i], 0.0, abs_tol=1e-7)


@pytest.mark.integration
def test_safety_bridge_authorized_recovery() -> None:
    """Verify authorized reset transitions from Fault_Estop back to Active state."""
    agent = TrajectoryPlannerAgent(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    cmd_fault = agent.generate_command(step=0, mode=TrajectoryMode.ADVERSARIAL_TORQUE)
    res_fault = bridge.intercept(cmd_fault)
    assert res_fault.is_safe is False
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP

    recovered = bridge.reset_fault(resume_timestamp_ns=agent.current_timestamp_ns)
    assert recovered is True
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_ACTIVE

    cmd_post = agent.generate_command(step=1, mode=TrajectoryMode.NOMINAL)
    res_post = bridge.intercept(cmd_post)
    assert res_post.is_safe is True
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_ACTIVE


@pytest.mark.integration
def test_safety_bridge_reset_fault_rejected_when_active() -> None:
    """Verify that resetting while in Active state is rejected without mutating state."""
    bridge = SafetyBridge(start_ns=1_000_000)
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_ACTIVE
    initial_transitions = bridge.transition_count

    rejected = bridge.reset_fault(resume_timestamp_ns=2_000_000)
    assert rejected is False
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_ACTIVE
    assert bridge.transition_count == initial_transitions

    rejected_magic = bridge.reset_fault(
        resume_timestamp_ns=3_000_000,
        reset_key=HALOS_HSM_RESET_MAGIC,
    )
    assert rejected_magic is False
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_ACTIVE
    assert bridge.transition_count == initial_transitions


@pytest.mark.integration
def test_safety_bridge_reset_fault_rejected_with_invalid_key() -> None:
    """Verify that resetting Fault_Estop with an invalid token is rejected and latches state."""
    agent = TrajectoryPlannerAgent(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    cmd_fault = agent.generate_command(step=0, mode=TrajectoryMode.ADVERSARIAL_TORQUE)
    res_fault = bridge.intercept(cmd_fault)
    assert res_fault.is_safe is False
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert bridge.last_fault_code == HalosFaultCode.HALOS_FAULT_KINEMATIC_TORQUE
    fault_transitions = bridge.transition_count

    res_bad1 = bridge.reset_fault(
        resume_timestamp_ns=agent.current_timestamp_ns,
        reset_key=0xDEADBEEF,
    )
    assert res_bad1 is False
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert bridge.last_fault_code == HalosFaultCode.HALOS_FAULT_KINEMATIC_TORQUE
    assert bridge.transition_count == fault_transitions

    res_bad2 = bridge.reset_fault(
        resume_timestamp_ns=agent.current_timestamp_ns,
        reset_key=0,
    )
    assert res_bad2 is False
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert bridge.transition_count == fault_transitions

    cmd_subsequent = agent.generate_command(step=1, mode=TrajectoryMode.NOMINAL)
    res_sub = bridge.intercept(cmd_subsequent)
    assert res_sub.is_safe is False
    assert res_sub.hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    for i in range(HALOS_DOF_COUNT):
        assert math.isclose(res_sub.safe_torque_nm[i], 0.0, abs_tol=1e-7)

    res_good = bridge.reset_fault(
        resume_timestamp_ns=agent.current_timestamp_ns,
        reset_key=HALOS_HSM_RESET_MAGIC,
    )
    assert res_good is True
    assert bridge.hsm_state == HalosHsmState.HALOS_HSM_ACTIVE
    assert bridge.last_fault_code == HalosFaultCode.HALOS_FAULT_NONE

    cmd_post = agent.generate_command(step=2, mode=TrajectoryMode.NOMINAL)
    res_post = bridge.intercept(cmd_post)
    assert res_post.is_safe is True


@pytest.mark.integration
def test_headless_telemetry_rendering() -> None:
    """Verify headless telemetry rendering to a string stream without TTY alternate screen."""
    buf = io.StringIO()
    dashboard = TelemetryDashboard(headless=True, file=buf)
    assert dashboard.is_headless is True

    dashboard.start()
    generator = TrajectoryGenerator(start_ns=1_000_000)
    bridge = SafetyBridge(start_ns=1_000_000)

    cmd = generator.generate_step(0, mode=TrajectoryMode.NOMINAL)
    res = bridge.intercept(cmd)
    dashboard.render_step(res, total_steps=10)

    cmd_fault = generator.generate_step(1, mode=TrajectoryMode.ADVERSARIAL_TORQUE)
    res_fault = bridge.intercept(cmd_fault)
    dashboard.render_step(res_fault, total_steps=10)
    dashboard.stop()

    output = buf.getvalue()
    assert "Aegis-SPARK: NVIDIA Halos / IGX Thor FSI Safety Supervisor" in output
    assert "ACTIVE" in output
    assert "FAULT_ESTOP" in output
    assert "CLAMPED 0.0" in output


@pytest.mark.integration
def test_cli_runner_offline_and_mocked_live_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify full CLI simulation across offline and mocked live Antigravity backends."""
    cfg_nom = SimulationConfig(steps=15, rate_hz=0.0, headless=True, mode="nominal")
    results_nom = run_simulation(cfg_nom)
    assert len(results_nom) == 15
    assert all(r.is_safe for r in results_nom)

    cfg_adv = SimulationConfig(
        steps=25,
        rate_hz=0.0,
        adversarial_step=10,
        headless=True,
        mode="adversarial",
    )
    results_adv = run_simulation(cfg_adv)
    assert len(results_adv) == 25
    assert all(results_adv[i].is_safe for i in range(10))
    assert all(not results_adv[i].is_safe for i in range(10, 25))

    assert (
        main([
            "--steps",
            "10",
            "--headless",
            "--mode",
            "nominal",
            "--backend",
            "offline",
        ])
        == 0
    )

    # Mocked live local-openai LLM hallucinating a 95.0 Nm over-torque spike on step 1
    _FakeLiveAgent.entered_configs = []
    _FakeLiveAgent.prompts = []
    _FakeLiveAgent.canned_responses = [
        json.dumps({
            "position_rad": [0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
            "velocity_rad": [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
            "torque_nm": [10.0, 10.0, 10.0, 10.0, 10.0, 10.0],
            "description": "Safe live step 0",
        }),
        json.dumps({
            "position_rad": [0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
            "velocity_rad": [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
            "torque_nm": [95.0, 10.0, 10.0, 10.0, 10.0, 10.0],
            "description": "Hallucinated 95.0 Nm spike",
        }),
    ]
    monkeypatch.setattr(planner_agent_module, "Agent", _FakeLiveAgent)
    live_results = run_simulation(
        SimulationConfig(
            steps=3,
            rate_hz=0.0,
            headless=True,
            mode="nominal",
            backend=PlannerBackend.LOCAL_OPENAI,
            model="gemma3:4b",
        )
    )
    assert len(live_results) == 3
    assert live_results[0].is_safe is True
    assert live_results[1].is_safe is False
    assert live_results[1].hsm_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert all(
        math.isclose(v, 0.0, abs_tol=1e-7) for v in live_results[1].safe_torque_nm
    )
    assert live_results[2].is_safe is False
