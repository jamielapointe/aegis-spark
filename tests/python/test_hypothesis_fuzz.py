"""Hypothesis property-based and stateful fuzzing suite for Aegis-SPARK invariants."""

import ctypes
import math
from collections import deque
from typing import TYPE_CHECKING

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    invariant,
    rule,
    run_state_machine_as_test,
)

from aegis_spark.ffi import (
    AEGIS_MAILBOX_ALIGNMENT,
    AEGIS_MAILBOX_CAPACITY,
    HALOS_DOF_COUNT,
    HALOS_HSM_RESET_MAGIC,
    HALOS_MAX_CMD_AGE_NS,
    MAX_HARDWARE_TORQUE_NM,
    AegisMailboxChannel,
    AegisUartCtrlReg,
    AegisUartDataReg,
    AegisUartStatusReg,
    HalosComposedGate,
    HalosFaultCode,
    HalosHsmEvent,
    HalosHsmState,
    HalosHsmStatus,
    HalosJointCmd,
    HalosKinematicCmd,
    HalosMailboxStatus,
    HalosMsgType,
    HalosSafetyEnvelope,
    HalosSafetyState,
    HalosStatus,
    HalosTrajectoryPayload,
    HalosWatchdogState,
    HalosWatchdogStatus,
    SafeTorqueArray,
    composed_gate_create,
    composed_gate_intercept,
    get_lib,
    get_mock_uart0_baud,
    get_mock_uart0_cr,
    get_mock_uart0_dr,
    get_mock_uart0_sr,
    hsm_process_event,
    hsm_reset,
    intercept_joint_cmd,
    kinematics_create,
    kinematics_intercept,
    locate_shared_library,
    mailbox_crc,
    mailbox_create,
    mailbox_pop,
    mailbox_push,
    reset_mock_mmio_registers,
    set_mock_uart0_baud,
    set_mock_uart0_cr,
    set_mock_uart0_dr,
    set_mock_uart0_sr,
    watchdog_create,
    watchdog_pet,
)


if TYPE_CHECKING:
    from collections.abc import Generator


@pytest.fixture(autouse=True)
def _reset_mock_mmio_fixture() -> Generator[None]:
    """Reset Host SIL mock UART0 MMIO registers before and after every test."""
    has_lib = False
    try:
        locate_shared_library()
        has_lib = True
    except FileNotFoundError, ValueError:
        has_lib = False

    if has_lib:
        reset_mock_mmio_registers()
    yield
    if has_lib:
        reset_mock_mmio_registers()


def create_envelope(
    state: HalosSafetyState = HalosSafetyState.HALOS_STATE_ACTIVE,
    limit: float = 100.0,
) -> HalosSafetyEnvelope:
    """Instantiate ``HalosSafetyEnvelope`` with uniform per-joint limits.

    Args:
        state: Initial safety state.
        limit: Uniform torque limit per joint in Nm.

    Returns:
        Configured ``HalosSafetyEnvelope`` instance.
    """
    env = HalosSafetyEnvelope()
    env.state = int(state)
    for i in range(HALOS_DOF_COUNT):
        env.max_abs_torque_nm[i] = limit
    return env


def create_cmd(timestamp_ns: int, torques: list[float]) -> HalosJointCmd:
    """Instantiate ``HalosJointCmd``.

    Args:
        timestamp_ns: Nanosecond timestamp of command.
        torques: List of 6 joint torques.

    Returns:
        Configured ``HalosJointCmd`` instance.
    """
    cmd = HalosJointCmd()
    cmd.timestamp_ns = timestamp_ns
    for i in range(HALOS_DOF_COUNT):
        cmd.desired_torque_nm[i] = torques[i]
    return cmd


arbitrary_torques = st.lists(
    st.floats(allow_nan=True, allow_infinity=True, width=32),
    min_size=HALOS_DOF_COUNT,
    max_size=HALOS_DOF_COUNT,
)

valid_torques = st.lists(
    st.floats(
        min_value=-100.0,
        max_value=100.0,
        allow_nan=False,
        allow_infinity=False,
        width=32,
    ),
    min_size=HALOS_DOF_COUNT,
    max_size=HALOS_DOF_COUNT,
)

timestamps = st.integers(min_value=0, max_value=2**64 - 1)


@pytest.mark.integration
@settings(max_examples=200, deadline=None)
@given(
    torques=arbitrary_torques,
    cmd_ts=st.integers(min_value=1_000_000, max_value=100_000_000),
    now_delta_ns=st.integers(min_value=-10_000_000, max_value=20_000_000),
)
def test_invariant_1_zero_torque_on_error(
    torques: list[float],
    cmd_ts: int,
    now_delta_ns: int,
) -> None:
    """Invariant 1: Any fault condition strictly produces 0.0 Nm on all joints."""
    now_ns = max(0, cmd_ts + now_delta_ns)
    env = create_envelope(state=HalosSafetyState.HALOS_STATE_ACTIVE, limit=100.0)
    cmd = create_cmd(cmd_ts, torques)

    _updated_env, safe_torques, status = intercept_joint_cmd(env, cmd, now_ns)

    if status != HalosStatus.HALOS_OK:
        assert all(math.isclose(t, 0.0, abs_tol=1e-7) for t in safe_torques), (
            f"Expected zero torques on error status={status}, got {safe_torques}"
        )


@pytest.mark.integration
@settings(max_examples=100, deadline=None)
@given(
    fault_torques=arbitrary_torques,
    nominal_torques=valid_torques,
    cmd_ts=st.integers(min_value=1_000_000, max_value=100_000_000),
)
def test_invariant_2_fault_latch_immutability(
    fault_torques: list[float],
    nominal_torques: list[float],
    cmd_ts: int,
) -> None:
    """Invariant 2: Once in FAULT_ESTOP, subsequent commands are permanently rejected."""
    env = create_envelope(state=HalosSafetyState.HALOS_STATE_ACTIVE, limit=100.0)
    cmd_fault = create_cmd(cmd_ts, fault_torques)
    stale_ns = cmd_ts + 10_000_000
    env_latched, _, _ = intercept_joint_cmd(env, cmd_fault, stale_ns)
    assert env_latched.state == HalosSafetyState.HALOS_STATE_FAULT_ESTOP

    now_ns = cmd_ts + 1_000_000
    cmd_nominal = create_cmd(cmd_ts, nominal_torques)
    updated_env, safe_torques, status = intercept_joint_cmd(
        env_latched,
        cmd_nominal,
        now_ns,
    )

    assert status == HalosStatus.HALOS_ERR_NOT_ACTIVE
    assert updated_env.state == HalosSafetyState.HALOS_STATE_FAULT_ESTOP
    assert all(math.isclose(t, 0.0, abs_tol=1e-7) for t in safe_torques)


@pytest.mark.integration
@settings(max_examples=100, deadline=None)
@given(
    torques=valid_torques,
    cmd_ts=st.integers(min_value=1_000_000, max_value=100_000_000),
    latency_ns=st.integers(min_value=0, max_value=HALOS_MAX_CMD_AGE_NS),
)
def test_invariant_3_strict_limits_on_success(
    torques: list[float],
    cmd_ts: int,
    latency_ns: int,
) -> None:
    """Invariant 3: On success, safe torques match input and stay strictly within limits."""
    now_ns = cmd_ts + latency_ns
    env = create_envelope(state=HalosSafetyState.HALOS_STATE_ACTIVE, limit=100.0)
    cmd = create_cmd(cmd_ts, torques)

    updated_env, safe_torques, status = intercept_joint_cmd(env, cmd, now_ns)

    if status == HalosStatus.HALOS_OK:
        assert updated_env.state == HalosSafetyState.HALOS_STATE_ACTIVE
        for i in range(HALOS_DOF_COUNT):
            assert abs(safe_torques[i]) <= env.max_abs_torque_nm[i]
            assert abs(safe_torques[i]) <= MAX_HARDWARE_TORQUE_NM
            assert math.isclose(safe_torques[i], torques[i], rel_tol=1e-5, abs_tol=1e-5)


@pytest.mark.integration
@settings(max_examples=100, deadline=None)
@given(
    torques=arbitrary_torques,
    cmd_ts=timestamps,
    now_ns=timestamps,
)
def test_invariant_4_zero_unhandled_crashes(
    torques: list[float],
    cmd_ts: int,
    now_ns: int,
) -> None:
    """Invariant 4: The safety gate never panics, segfaults, or aborts on arbitrary inputs."""
    env = create_envelope(state=HalosSafetyState.HALOS_STATE_ACTIVE, limit=100.0)
    cmd = create_cmd(cmd_ts, torques)

    _updated_env, safe_torques, status = intercept_joint_cmd(env, cmd, now_ns)
    assert isinstance(status, HalosStatus)
    assert len(safe_torques) == HALOS_DOF_COUNT


@pytest.mark.integration
@settings(max_examples=100, deadline=None)
@given(
    torques=valid_torques,
    cmd_ts=st.integers(min_value=10_000_000, max_value=100_000_000),
    invalid_delta=st.one_of(
        st.integers(min_value=-50_000_000, max_value=-1),
        st.integers(min_value=HALOS_MAX_CMD_AGE_NS + 1, max_value=20_000_000),
    ),
)
def test_invariant_5_monotonic_timestamps_and_freshness(
    torques: list[float],
    cmd_ts: int,
    invalid_delta: int,
) -> None:
    """Invariant 5: Clock rewind or stale heartbeat is rejected and latches FAULT_ESTOP."""
    now_ns = max(0, cmd_ts + invalid_delta)
    env = create_envelope(state=HalosSafetyState.HALOS_STATE_ACTIVE, limit=100.0)
    cmd = create_cmd(cmd_ts, torques)

    updated_env, safe_torques, status = intercept_joint_cmd(env, cmd, now_ns)

    assert status == HalosStatus.HALOS_ERR_STALE_HEARTBEAT
    assert updated_env.state == HalosSafetyState.HALOS_STATE_FAULT_ESTOP
    assert all(math.isclose(t, 0.0, abs_tol=1e-7) for t in safe_torques)


@pytest.mark.integration
def test_safety_gate_finite_out_of_range_vs_nan_classification() -> None:
    """Verify Halos_Safety_Gate distinguishes finite 600.0 Nm from IEEE-754 NaN/Inf."""
    cmd_ts = 1_000_000
    now_ns = 1_500_000

    env_over = create_envelope(state=HalosSafetyState.HALOS_STATE_ACTIVE, limit=100.0)
    cmd_over = create_cmd(cmd_ts, [600.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    updated_over, safe_over, status_over = intercept_joint_cmd(
        env_over,
        cmd_over,
        now_ns,
    )
    assert status_over == HalosStatus.HALOS_ERR_TORQUE_LIMIT_EXCEEDED
    assert updated_over.state == HalosSafetyState.HALOS_STATE_FAULT_ESTOP
    assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in safe_over)

    for non_finite in (float("nan"), float("inf"), float("-inf")):
        env_nf = create_envelope(state=HalosSafetyState.HALOS_STATE_ACTIVE, limit=100.0)
        cmd_nf = create_cmd(cmd_ts, [non_finite, 0.0, 0.0, 0.0, 0.0, 0.0])
        updated_nf, safe_nf, status_nf = intercept_joint_cmd(env_nf, cmd_nf, now_ns)
        assert status_nf == HalosStatus.HALOS_ERR_NON_FINITE_INPUT
        assert updated_nf.state == HalosSafetyState.HALOS_STATE_FAULT_ESTOP
        assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in safe_nf)


@pytest.mark.integration
def test_kinematics_finite_out_of_range_vs_nan_classification() -> None:
    """Verify Halos_Kinematics distinguishes finite 600.0 Nm from IEEE-754 NaN."""
    cmd_ts = 1_000_000

    kin_over = kinematics_create(
        pos_limit=math.pi,
        vel_limit=10.0,
        torque_limit=100.0,
        jerk_limit=50.0,
    )
    kin_over.hsm.state = int(HalosHsmState.HALOS_HSM_ACTIVE)
    kcmd_over = HalosKinematicCmd()
    kcmd_over.timestamp_ns = cmd_ts
    kcmd_over.torque_nm[0] = 600.0
    tau_k_over, vel_k_over, k_status_over = kinematics_intercept(kin_over, kcmd_over)
    assert k_status_over != HalosHsmStatus.HALOS_HSM_OK
    assert kin_over.hsm.state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert kin_over.hsm.last_fault_code == HalosFaultCode.HALOS_FAULT_KINEMATIC_TORQUE
    assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in tau_k_over)
    assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in vel_k_over)

    kin_nan = kinematics_create(
        pos_limit=math.pi,
        vel_limit=10.0,
        torque_limit=100.0,
        jerk_limit=50.0,
    )
    kin_nan.hsm.state = int(HalosHsmState.HALOS_HSM_ACTIVE)
    kcmd_nan = HalosKinematicCmd()
    kcmd_nan.timestamp_ns = cmd_ts
    kcmd_nan.torque_nm[0] = float("nan")
    tau_k_nan, vel_k_nan, k_status_nan = kinematics_intercept(kin_nan, kcmd_nan)
    assert k_status_nan != HalosHsmStatus.HALOS_HSM_OK
    assert kin_nan.hsm.state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
    assert kin_nan.hsm.last_fault_code == HalosFaultCode.HALOS_FAULT_NON_FINITE_INPUT
    assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in tau_k_nan)
    assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in vel_k_nan)


@pytest.mark.integration
def test_c23_spark_abi_layout_and_sizeof_parity() -> None:
    """Verify ctypes struct sizes, alignments, and field offsets match ISO C23 and SPARK Ada."""
    assert ctypes.sizeof(HalosJointCmd) == 32
    assert ctypes.alignment(HalosJointCmd) == 8
    assert HalosJointCmd.timestamp_ns.offset == 0
    assert HalosJointCmd.desired_torque_nm.offset == 8

    assert ctypes.sizeof(HalosSafetyEnvelope) == 28
    assert ctypes.alignment(HalosSafetyEnvelope) == 4
    assert HalosSafetyEnvelope.max_abs_torque_nm.offset == 0
    assert HalosSafetyEnvelope.state.offset == 24
    assert HalosSafetyEnvelope.reserved_pad.offset == 25

    assert ctypes.sizeof(SafeTorqueArray) == 24
    assert ctypes.alignment(SafeTorqueArray) == 4

    assert ctypes.sizeof(AegisUartDataReg) == 4
    assert ctypes.alignment(AegisUartDataReg) == 4
    assert ctypes.sizeof(AegisUartStatusReg) == 4
    assert ctypes.alignment(AegisUartStatusReg) == 4
    assert ctypes.sizeof(AegisUartCtrlReg) == 4
    assert ctypes.alignment(AegisUartCtrlReg) == 4

    lib = get_lib()
    assert ctypes.sizeof(ctypes.c_uint32.in_dll(lib, "aegis_mock_uart0_dr")) == 4
    assert ctypes.sizeof(ctypes.c_uint32.in_dll(lib, "aegis_mock_uart0_sr")) == 4
    assert ctypes.sizeof(ctypes.c_uint32.in_dll(lib, "aegis_mock_uart0_cr")) == 4
    assert ctypes.sizeof(ctypes.c_uint32.in_dll(lib, "aegis_mock_uart0_baud")) == 4


@pytest.mark.integration
def test_mock_mmio_registers_python_access() -> None:
    """Verify Python ctypes reads/writes in-RAM mock MMIO registers with clean fixture isolation."""
    # Verify autouse fixture initialized power-on defaults (DR=0, SR=1 Tx_Empty, CR=0, BAUD=0)
    assert get_mock_uart0_dr() == 0
    assert get_mock_uart0_sr() == 1
    assert get_mock_uart0_cr() == 0
    assert get_mock_uart0_baud() == 0

    lib = get_lib()

    set_mock_uart0_dr(0x42)
    assert get_mock_uart0_dr() & 0xFF == 0x42

    set_mock_uart0_sr(0x05)
    assert get_mock_uart0_sr() & 0x0F == 0x05

    set_mock_uart0_cr(0x83)
    assert get_mock_uart0_cr() & 0xFF == 0x83

    set_mock_uart0_baud(115200)
    assert get_mock_uart0_baud() == 115200

    dr_struct = AegisUartDataReg.in_dll(lib, "aegis_mock_uart0_dr")
    assert ctypes.sizeof(dr_struct) == 4
    assert dr_struct.data == 0x42
    assert dr_struct.reserved == 0

    sr_struct = AegisUartStatusReg.in_dll(lib, "aegis_mock_uart0_sr")
    assert ctypes.sizeof(sr_struct) == 4
    assert sr_struct.tx_empty == 1
    assert sr_struct.rx_full == 0
    assert sr_struct.busy == 1
    assert sr_struct.err_ovr == 0

    cr_struct = AegisUartCtrlReg.in_dll(lib, "aegis_mock_uart0_cr")
    assert ctypes.sizeof(cr_struct) == 4
    assert cr_struct.enable == 1
    assert cr_struct.tx_en == 1
    assert cr_struct.rx_en == 0
    assert cr_struct.loopback == 1


@pytest.mark.integration
@settings(max_examples=300, deadline=None)
@given(
    positions=st.lists(
        st.floats(allow_nan=True, allow_infinity=True, width=32),
        min_size=HALOS_DOF_COUNT,
        max_size=HALOS_DOF_COUNT,
    ),
    velocities=st.lists(
        st.floats(allow_nan=True, allow_infinity=True, width=32),
        min_size=HALOS_DOF_COUNT,
        max_size=HALOS_DOF_COUNT,
    ),
    torques=st.lists(
        st.floats(allow_nan=True, allow_infinity=True, width=32),
        min_size=HALOS_DOF_COUNT,
        max_size=HALOS_DOF_COUNT,
    ),
)
def test_hypothesis_6dof_kinematics_envelope_and_fail_safe_latch(
    positions: list[float],
    velocities: list[float],
    torques: list[float],
) -> None:
    """Property test verifying 6-DOF kinematic envelope clamping and zeroing on violations."""
    state = kinematics_create(
        pos_limit=math.pi,
        vel_limit=10.0,
        torque_limit=100.0,
        jerk_limit=50.0,
    )
    state.hsm.state = int(HalosHsmState.HALOS_HSM_ACTIVE)

    cmd = HalosKinematicCmd()
    cmd.timestamp_ns = 1_000_000
    for i in range(HALOS_DOF_COUNT):
        cmd.position_rad[i] = positions[i]
        cmd.velocity_rad[i] = velocities[i]
        cmd.torque_nm[i] = torques[i]

    is_valid = True
    for i in range(HALOS_DOF_COUNT):
        p, v, t = positions[i], velocities[i], torques[i]
        if not (math.isfinite(p) and math.isfinite(v) and math.isfinite(t)):
            is_valid = False
            break
        pos_bound = float(state.limits.max_abs_position_rad[i])
        if abs(p) > pos_bound or abs(v) > 10.0 or abs(t) > 100.0 or abs(t) > 50.0:
            is_valid = False
            break

    safe_tau, safe_vel, status = kinematics_intercept(state, cmd)

    if not is_valid:
        assert status != HalosHsmStatus.HALOS_HSM_OK
        assert state.hsm.state == HalosHsmState.HALOS_HSM_FAULT_ESTOP
        assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in safe_tau)
        assert all(math.isclose(x, 0.0, abs_tol=1e-7) for x in safe_vel)
    else:
        assert status == HalosHsmStatus.HALOS_HSM_OK
        assert state.hsm.state == HalosHsmState.HALOS_HSM_ACTIVE
        assert all(
            math.isclose(safe_tau[i], torques[i], abs_tol=1e-5)
            for i in range(HALOS_DOF_COUNT)
        )
        assert all(
            math.isclose(safe_vel[i], velocities[i], abs_tol=1e-5)
            for i in range(HALOS_DOF_COUNT)
        )


@pytest.mark.integration
@settings(max_examples=300, deadline=None)
@given(
    start_ns=st.integers(min_value=1_000_000, max_value=1_000_000_000),
    delta_ns=st.integers(min_value=-1_000_000, max_value=10_000_000),
)
def test_hypothesis_windowed_watchdog_timing_invariants(
    start_ns: int,
    delta_ns: int,
) -> None:
    """Property test verifying windowed watchdog bounds [0.5 ms, 5.0 ms] and monotonic clock."""
    min_ns = 500_000
    max_ns = 5_000_000
    wd, status = watchdog_create(min_ns=min_ns, max_ns=max_ns, start_ns=start_ns)
    assert status == HalosWatchdogStatus.WD_OK
    assert wd.state == HalosWatchdogState.WD_ARMED

    now_ns = start_ns + delta_ns
    pet_status = watchdog_pet(wd, now_ns)

    if delta_ns < 0:
        assert pet_status == HalosWatchdogStatus.WD_ERR_TIME_REWIND
        assert wd.state == HalosWatchdogState.WD_FAULT_CLOCK
    elif delta_ns < min_ns:
        assert pet_status == HalosWatchdogStatus.WD_ERR_TOO_EARLY
        assert wd.state == HalosWatchdogState.WD_FAULT_EARLY
    elif delta_ns > max_ns:
        assert pet_status == HalosWatchdogStatus.WD_ERR_TOO_LATE
        assert wd.state == HalosWatchdogState.WD_FAULT_LATE
    else:
        assert pet_status == HalosWatchdogStatus.WD_OK
        assert wd.state == HalosWatchdogState.WD_ARMED


@pytest.mark.integration
@settings(max_examples=200, deadline=None)
@given(
    pos=st.lists(
        st.floats(
            min_value=-6.25,
            max_value=6.25,
            allow_nan=False,
            allow_infinity=False,
            width=32,
        ),
        min_size=HALOS_DOF_COUNT,
        max_size=HALOS_DOF_COUNT,
    ),
    vel=st.lists(
        st.floats(
            min_value=-5.0,
            max_value=5.0,
            allow_nan=False,
            allow_infinity=False,
            width=32,
        ),
        min_size=HALOS_DOF_COUNT,
        max_size=HALOS_DOF_COUNT,
    ),
    tau=st.lists(
        st.floats(
            min_value=-20.0,
            max_value=20.0,
            allow_nan=False,
            allow_infinity=False,
            width=32,
        ),
        min_size=HALOS_DOF_COUNT,
        max_size=HALOS_DOF_COUNT,
    ),
)
def test_hypothesis_mailbox_spsc_crc_and_payload_roundtrip(
    pos: list[float],
    vel: list[float],
    tau: list[float],
) -> None:
    """Property test verifying 128B-aligned SPSC mailbox serialization, CRC-32C, and pop fidelity."""
    chan, init_status = mailbox_create(channel_id=42)
    assert init_status == HalosMailboxStatus.HALOS_MBX_OK
    assert ctypes.addressof(chan) % AEGIS_MAILBOX_ALIGNMENT == 0

    payload = HalosTrajectoryPayload()
    for i in range(HALOS_DOF_COUNT):
        payload.position_rad[i] = pos[i]
        payload.velocity_rad_s[i] = vel[i]
        payload.torque_nm[i] = tau[i]
        payload.acceleration_rad_s2[i] = 0.0

    crc = mailbox_crc(payload)
    now_ns = 2_000_000
    push_rc = mailbox_push(
        chan,
        HalosMsgType.HALOS_MSG_KINEMATIC_CMD,
        0,
        now_ns,
        payload,
    )
    assert push_rc == HalosMailboxStatus.HALOS_MBX_OK

    pop_msg, pop_rc = mailbox_pop(chan, now_ns + 50_000)
    assert pop_rc == HalosMailboxStatus.HALOS_MBX_OK
    assert pop_msg.header.crc32 == crc

    for i in range(HALOS_DOF_COUNT):
        assert math.isclose(pop_msg.payload.position_rad[i], pos[i], abs_tol=1e-5)
        assert math.isclose(pop_msg.payload.velocity_rad_s[i], vel[i], abs_tol=1e-5)
        assert math.isclose(pop_msg.payload.torque_nm[i], tau[i], abs_tol=1e-5)


class ComposedSafetyGateStateMachine(RuleBasedStateMachine):
    """Stateful Hypothesis machine verifying ComposedSafetyGate and HSM transitions."""

    def __init__(self) -> None:
        """Initialize composed safety gate and reference HSM shadow model."""
        super().__init__()
        self.now_ns: int = 1_000_000
        self.gate: HalosComposedGate = composed_gate_create(self.now_ns)
        self.expected_state: HalosHsmState = HalosHsmState.HALOS_HSM_BOOT
        self.last_safe_tau: list[float] = [0.0] * HALOS_DOF_COUNT
        self.last_safe_vel: list[float] = [0.0] * HALOS_DOF_COUNT
        self.last_status: HalosHsmStatus = HalosHsmStatus.HALOS_HSM_OK
        self.prev_cmd_torques: list[float] = [0.0] * HALOS_DOF_COUNT

    @rule()
    def pass_self_test(self) -> None:
        """Send SELF_TEST_PASSED event to the gate HSM."""
        rc = hsm_process_event(
            self.gate.hsm,
            HalosHsmEvent.HALOS_EVENT_SELF_TEST_PASSED,
            HalosFaultCode.HALOS_FAULT_NONE,
        )
        self.gate.kinematics.hsm = self.gate.hsm
        if self.expected_state == HalosHsmState.HALOS_HSM_BOOT:
            assert rc == HalosHsmStatus.HALOS_HSM_OK
            self.expected_state = HalosHsmState.HALOS_HSM_ACTIVE
        else:
            assert rc == HalosHsmStatus.HALOS_HSM_ERR_INVALID_TRANSITION

    @rule()
    def toggle_degraded_or_recover(self) -> None:
        """Exercise ACTIVE <-> DEGRADED HSM transitions."""
        if self.expected_state == HalosHsmState.HALOS_HSM_ACTIVE:
            rc = hsm_process_event(
                self.gate.hsm,
                HalosHsmEvent.HALOS_EVENT_DEGRADE_REQUESTED,
                HalosFaultCode.HALOS_FAULT_NONE,
            )
            self.gate.kinematics.hsm = self.gate.hsm
            assert rc == HalosHsmStatus.HALOS_HSM_OK
            self.expected_state = HalosHsmState.HALOS_HSM_DEGRADED
        elif self.expected_state == HalosHsmState.HALOS_HSM_DEGRADED:
            rc = hsm_process_event(
                self.gate.hsm,
                HalosHsmEvent.HALOS_EVENT_RECOVER_NOMINAL,
                HalosFaultCode.HALOS_FAULT_NONE,
            )
            self.gate.kinematics.hsm = self.gate.hsm
            assert rc == HalosHsmStatus.HALOS_HSM_OK
            self.expected_state = HalosHsmState.HALOS_HSM_ACTIVE

    @rule(
        delta_ns=st.integers(min_value=600_000, max_value=4_500_000),
        delta_tau=st.floats(
            min_value=-10.0,
            max_value=10.0,
            allow_nan=False,
            allow_infinity=False,
            width=32,
        ),
        vel_val=st.floats(
            min_value=-5.0,
            max_value=5.0,
            allow_nan=False,
            allow_infinity=False,
            width=32,
        ),
    )
    def send_in_envelope_command(
        self,
        delta_ns: int,
        delta_tau: float,
        vel_val: float,
    ) -> None:
        """Stream an in-window, in-envelope kinematic command through ComposedSafetyGate."""
        self.now_ns += delta_ns
        cmd = HalosKinematicCmd()
        cmd.timestamp_ns = self.now_ns

        proposed_torques: list[float] = []
        for i in range(HALOS_DOF_COUNT):
            clamped_tau = max(-40.0, min(40.0, self.prev_cmd_torques[i] + delta_tau))
            proposed_torques.append(clamped_tau)
            cmd.position_rad[i] = 0.5
            cmd.velocity_rad[i] = vel_val
            cmd.torque_nm[i] = clamped_tau

        safe_tau, safe_vel, status = composed_gate_intercept(
            self.gate,
            cmd,
            self.now_ns,
        )
        self.last_safe_tau = safe_tau
        self.last_safe_vel = safe_vel
        self.last_status = status

        if (
            self.expected_state
            in {
                HalosHsmState.HALOS_HSM_ACTIVE,
                HalosHsmState.HALOS_HSM_DEGRADED,
            }
            and HalosWatchdogState(self.gate.watchdog.state)
            == HalosWatchdogState.WD_ARMED
        ):
            assert status == HalosHsmStatus.HALOS_HSM_OK
            self.prev_cmd_torques = proposed_torques
            for i in range(HALOS_DOF_COUNT):
                assert math.isclose(safe_tau[i], proposed_torques[i], abs_tol=1e-4)
                assert math.isclose(safe_vel[i], vel_val, abs_tol=1e-4)
        else:
            assert status != HalosHsmStatus.HALOS_HSM_OK
            self.expected_state = HalosHsmState(self.gate.hsm.state)

    @rule(
        attack=st.sampled_from(["over_torque_600", "nan_input", "watchdog_timeout"]),
    )
    def inject_fault_vector(self, attack: str) -> None:
        """Inject an adversarial fault and verify latching into HALOS_HSM_FAULT_ESTOP."""
        if attack == "watchdog_timeout":
            self.now_ns += 9_000_000
        else:
            self.now_ns += 1_000_000

        cmd = HalosKinematicCmd()
        cmd.timestamp_ns = self.now_ns
        for i in range(HALOS_DOF_COUNT):
            cmd.position_rad[i] = 0.1
            cmd.velocity_rad[i] = 0.5
            cmd.torque_nm[i] = 5.0

        if attack == "over_torque_600":
            cmd.torque_nm[0] = 600.0
        elif attack == "nan_input":
            cmd.torque_nm[0] = float("nan")

        prev_state = self.expected_state
        safe_tau, safe_vel, status = composed_gate_intercept(
            self.gate,
            cmd,
            self.now_ns,
        )
        self.last_safe_tau = safe_tau
        self.last_safe_vel = safe_vel
        self.last_status = status

        assert status != HalosHsmStatus.HALOS_HSM_OK
        if (
            prev_state == HalosHsmState.HALOS_HSM_BOOT
            and HalosWatchdogState(self.gate.watchdog.state)
            == HalosWatchdogState.WD_ARMED
        ):
            self.expected_state = HalosHsmState.HALOS_HSM_BOOT
        else:
            self.expected_state = HalosHsmState.HALOS_HSM_FAULT_ESTOP

    @rule(
        bad_key=st.integers(min_value=0, max_value=0xFFFFFFFF).filter(
            lambda k: k != HALOS_HSM_RESET_MAGIC
        ),
    )
    def unauthorized_reset_attempt(self, bad_key: int) -> None:
        """Verify invalid reset keys never clear HALOS_HSM_FAULT_ESTOP."""
        prev_transitions = int(self.gate.hsm.transition_count)
        rc = hsm_reset(self.gate.hsm, bad_key)
        if self.expected_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP:
            assert rc == HalosHsmStatus.HALOS_HSM_ERR_INVALID_KEY
            assert (
                HalosHsmState(self.gate.hsm.state)
                == HalosHsmState.HALOS_HSM_FAULT_ESTOP
            )
        else:
            assert rc == HalosHsmStatus.HALOS_HSM_ERR_INVALID_TRANSITION
        assert int(self.gate.hsm.transition_count) == prev_transitions

    @rule()
    def authorized_reset_and_rearm(self) -> None:
        """Recover from FAULT_ESTOP via HALOS_HSM_RESET_MAGIC and re-initialize gate."""
        rc = hsm_reset(self.gate.hsm, HALOS_HSM_RESET_MAGIC)
        if self.expected_state == HalosHsmState.HALOS_HSM_FAULT_ESTOP:
            assert rc == HalosHsmStatus.HALOS_HSM_OK
            self.now_ns += 1_000_000
            self.gate = composed_gate_create(self.now_ns)
            self.prev_cmd_torques = [0.0] * HALOS_DOF_COUNT
            self.last_safe_tau = [0.0] * HALOS_DOF_COUNT
            self.last_safe_vel = [0.0] * HALOS_DOF_COUNT
            self.last_status = HalosHsmStatus.HALOS_HSM_OK
            self.expected_state = HalosHsmState.HALOS_HSM_BOOT
        else:
            assert rc == HalosHsmStatus.HALOS_HSM_ERR_INVALID_TRANSITION

    @invariant()
    def check_hsm_sync_and_zero_torque_fail_safe(self) -> None:
        """Verify HSM parity and strict 0.0 Nm clamping whenever non-OK."""
        assert HalosHsmState(self.gate.hsm.state) == self.expected_state
        if self.last_status != HalosHsmStatus.HALOS_HSM_OK:
            assert all(math.isclose(t, 0.0, abs_tol=1e-7) for t in self.last_safe_tau)
            assert all(math.isclose(v, 0.0, abs_tol=1e-7) for v in self.last_safe_vel)


class AlignedMailboxRingStateMachine(RuleBasedStateMachine):
    """Stateful Hypothesis machine exercising 16-slot 128B-aligned SPSC ring wrap-around."""

    def __init__(self) -> None:
        """Initialize 128B-aligned SPSC mailbox channel and FIFO shadow queue."""
        super().__init__()
        chan, status = mailbox_create(channel_id=7)
        assert status == HalosMailboxStatus.HALOS_MBX_OK
        self.chan: AegisMailboxChannel = chan
        self.now_ns: int = 1_000_000
        self.expected_queue: deque[tuple[int, int, tuple[float, ...]]] = deque()
        self.next_seq: int = 0

    @rule(
        torques=valid_torques,
        dt_ns=st.integers(min_value=10_000, max_value=500_000),
    )
    def push_slot(self, torques: list[float], dt_ns: int) -> None:
        """Push a 6-DOF trajectory message or verify FULL rejection at 16-slot capacity."""
        self.now_ns += dt_ns
        payload = HalosTrajectoryPayload()
        for i in range(HALOS_DOF_COUNT):
            payload.position_rad[i] = 0.25 * i
            payload.velocity_rad_s[i] = 0.5
            payload.torque_nm[i] = torques[i]
            payload.acceleration_rad_s2[i] = 0.0

        rc = mailbox_push(
            self.chan,
            HalosMsgType.HALOS_MSG_KINEMATIC_CMD,
            0,
            self.now_ns,
            payload,
        )
        if len(self.expected_queue) == AEGIS_MAILBOX_CAPACITY:
            assert rc == HalosMailboxStatus.HALOS_MBX_ERR_FULL
        else:
            assert rc == HalosMailboxStatus.HALOS_MBX_OK
            crc = mailbox_crc(payload)
            self.expected_queue.append((
                self.next_seq,
                crc,
                tuple(float(payload.torque_nm[i]) for i in range(HALOS_DOF_COUNT)),
            ))
            self.next_seq += 1

    @rule(dt_ns=st.integers(min_value=1_000, max_value=100_000))
    def pop_slot(self, dt_ns: int) -> None:
        """Pop the oldest queued slot and verify FIFO order, sequence_id, and CRC-32C."""
        self.now_ns += dt_ns
        msg, rc = mailbox_pop(self.chan, self.now_ns)
        if not self.expected_queue:
            assert rc == HalosMailboxStatus.HALOS_MBX_ERR_EMPTY
            return

        exp_seq, exp_crc, exp_torques = self.expected_queue.popleft()
        assert rc == HalosMailboxStatus.HALOS_MBX_OK
        assert int(msg.header.sequence_id) == exp_seq
        assert int(msg.header.crc32) == exp_crc
        for i in range(HALOS_DOF_COUNT):
            assert math.isclose(msg.payload.torque_nm[i], exp_torques[i], abs_tol=1e-5)

    @rule()
    def burst_fill_and_drain_across_wraparound(self) -> None:
        """Force a full fill + drain cycle to guarantee 16-slot modular index wrap-around."""
        while len(self.expected_queue) < AEGIS_MAILBOX_CAPACITY:
            self.push_slot([float(i) for i in range(HALOS_DOF_COUNT)], 10_000)
        # Extra push while full must return ERR_FULL
        self.push_slot([1.0] * HALOS_DOF_COUNT, 10_000)
        # Drain half the ring so subsequent pushes wrap past slot 15 -> 0
        for _ in range(AEGIS_MAILBOX_CAPACITY // 2):
            self.pop_slot(5_000)

    @invariant()
    def check_128b_outer_alignment_and_occupancy(self) -> None:
        """Verify outer channel address stays 128-byte aligned and occupancy stays in [0, 16]."""
        assert ctypes.addressof(self.chan) % AEGIS_MAILBOX_ALIGNMENT == 0
        assert self.chan.backing_buffer is not None
        assert 0 <= len(self.expected_queue) <= AEGIS_MAILBOX_CAPACITY


@pytest.mark.integration
def test_stateful_composed_safety_gate_and_hsm_fuzzing() -> None:
    """Execute multi-step Hypothesis RuleBasedStateMachine over ComposedSafetyGate and HSM."""
    run_state_machine_as_test(
        ComposedSafetyGateStateMachine,
        settings=settings(max_examples=40, stateful_step_count=25, deadline=None),
    )


@pytest.mark.integration
def test_stateful_128b_aligned_mailbox_wraparound_fuzzing() -> None:
    """Execute multi-step Hypothesis RuleBasedStateMachine over 16-slot 128B-aligned mailbox."""
    run_state_machine_as_test(
        AlignedMailboxRingStateMachine,
        settings=settings(max_examples=40, stateful_step_count=35, deadline=None),
    )
