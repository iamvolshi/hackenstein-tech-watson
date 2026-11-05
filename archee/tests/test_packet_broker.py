import pytest

from backend.arche.cartridge_dynamics import (
    CartridgeDynamicsProfile,
    ChannelDynamics,
    ChannelSends,
    brunel_commercial_dynamics,
    brunel_lab_rk_dynamics,
    psyrene_dynamics,
)
from backend.arche.packet_broker import (
    SignalPacket,
    shape_signal_packet,
    shape_value_with_channel_dynamics,
)


def test_signal_below_noise_floor_becomes_zero():
    dynamics = ChannelDynamics(channel="relational", noise_floor=0.25)

    shaped, blocked, reason = shape_value_with_channel_dynamics(0.2, dynamics)

    assert shaped == 0.0
    assert blocked is True
    assert reason == "below_noise_floor"


def test_disabled_channel_blocks_signal():
    dynamics = ChannelDynamics(channel="relational", enabled=False)

    shaped, blocked, reason = shape_value_with_channel_dynamics(0.8, dynamics)

    assert shaped == 0.0
    assert blocked is True
    assert reason == "channel_disabled"


def test_hard_gate_blocks_below_threshold():
    dynamics = ChannelDynamics(channel="relational", threshold=0.6, gate="hard")

    shaped, blocked, reason = shape_value_with_channel_dynamics(0.4, dynamics)

    assert shaped == 0.0
    assert blocked is True
    assert reason == "below_hard_gate_threshold"


def test_ceiling_clamps_shaped_value():
    dynamics = ChannelDynamics(
        channel="relational",
        threshold=0.2,
        compressor_ratio=1.0,
        ceiling=0.5,
    )

    shaped, blocked, reason = shape_value_with_channel_dynamics(0.9, dynamics)

    assert shaped == 0.5
    assert blocked is False
    assert reason is None


def test_limiter_clamps_final_value():
    dynamics = ChannelDynamics(
        channel="relational",
        threshold=0.2,
        compressor_ratio=1.0,
        ceiling=1.0,
        limiter=0.45,
    )

    shaped, blocked, reason = shape_value_with_channel_dynamics(0.9, dynamics)

    assert shaped == 0.45
    assert blocked is False
    assert reason is None


def test_compressor_reduces_signal_above_threshold():
    dynamics = ChannelDynamics(
        channel="relational",
        threshold=0.5,
        compressor_ratio=2.0,
    )

    shaped, blocked, reason = shape_value_with_channel_dynamics(0.9, dynamics)

    assert shaped == pytest.approx(0.7)
    assert blocked is False
    assert reason is None


def test_send_levels_create_shaped_outputs():
    profile = CartridgeDynamicsProfile(
        cartridge_id="test",
        label="Test",
        channel_dynamics={
            "relational": ChannelDynamics(
                channel="relational",
                threshold=0.2,
                compressor_ratio=1.0,
                sends=ChannelSends(
                    expression=0.25,
                    memory=0.5,
                    state=0.75,
                    mode=0.1,
                    governance=1.0,
                ),
            )
        },
    )

    result = shape_signal_packet(SignalPacket(channel="relational", signal_value=0.8), profile)

    assert result.cartridge_id == "test"
    assert result.packet.shaped_value == pytest.approx(0.8)
    assert result.packet.expression_value == pytest.approx(0.2)
    assert result.packet.memory_value == pytest.approx(0.4)
    assert result.packet.state_value == pytest.approx(0.6)
    assert result.packet.mode_value == pytest.approx(0.08)
    assert result.packet.governance_value == pytest.approx(0.8)
    assert result.metadata["runtime_inert"] is True


def test_unknown_channel_uses_neutral_dynamics():
    profile = brunel_commercial_dynamics()

    result = shape_signal_packet(SignalPacket(channel="custom", signal_value=0.7), profile)

    assert result.channel_dynamics.channel == "custom"
    assert result.packet.shaped_value == pytest.approx(0.7)
    assert result.packet.expression_value == 0.0
    assert result.packet.memory_value == 0.0


def test_brunel_commercial_restrains_relational_expression():
    profile = brunel_commercial_dynamics()

    result = shape_signal_packet(SignalPacket(channel="relational", signal_value=0.8), profile)

    assert result.packet.expression_value < result.packet.memory_value
    assert result.packet.expression_value < 0.2


def test_brunel_lab_rk_runs_hotter_relational_than_commercial():
    commercial = brunel_commercial_dynamics()
    lab = brunel_lab_rk_dynamics()
    packet = SignalPacket(channel="relational", signal_value=0.8)

    commercial_result = shape_signal_packet(packet, commercial)
    lab_result = shape_signal_packet(packet, lab)

    assert lab_result.packet.shaped_value > commercial_result.packet.shaped_value
    assert lab_result.packet.expression_value > commercial_result.packet.expression_value
    assert lab_result.packet.memory_value > commercial_result.packet.memory_value


def test_psyrene_has_hot_affect_expression():
    profile = psyrene_dynamics()

    result = shape_signal_packet(SignalPacket(channel="affect", signal_value=0.8), profile)

    assert result.packet.expression_value > 0.6
    assert result.packet.state_value > 0.6
    assert result.packet.memory_value > 0.5
