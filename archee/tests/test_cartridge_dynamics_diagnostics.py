from __future__ import annotations

from backend.arche.cartridge_dynamics import AdminLiveOverride, brunel_lab_rk_dynamics
from backend.arche.cartridge_dynamics_diagnostics import dynamics_profile_snapshot, dynamics_runtime_diagnostic
from backend.arche.cartridge_dynamics_loader import load_cartridge_dynamics
from backend.arche.cartridge_dynamics_overrides import apply_admin_live_override
from backend.arche.packet_broker import SignalPacket, shape_signal_packet


def test_profile_snapshot_summarizes_channels_without_mutating_profile():
    profile = brunel_lab_rk_dynamics()
    before_expression = profile.channel_dynamics["relational"].sends.expression

    snapshot = dynamics_profile_snapshot(profile)

    assert snapshot.cartridge_id == "brunel-lab-rk"
    assert snapshot.label == "BRUNEL Lab / RK"
    assert snapshot.channel_count == len(profile.channel_dynamics)
    assert "relational" in snapshot.enabled_channels
    assert snapshot.channel_summary["relational"]["sends"]["expression"] == before_expression
    assert profile.channel_dynamics["relational"].sends.expression == before_expression


def test_runtime_diagnostic_marks_internal_not_public_safe():
    resolution = load_cartridge_dynamics("brunel-lab-rk")

    diagnostic = dynamics_runtime_diagnostic(resolution)

    assert diagnostic.cartridge_id == "brunel-lab-rk"
    assert diagnostic.resolved_cartridge_id == "brunel-lab-rk"
    assert diagnostic.fallback_used is False
    assert diagnostic.public_safe is False
    assert diagnostic.runtime_inert is True
    assert diagnostic.metadata == {"cd": "CD7", "diagnostic_only": True}


def test_runtime_diagnostic_can_include_override_resolution():
    resolution = load_cartridge_dynamics("brunel-lab-rk")
    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        lock_safe_mode=True,
    )
    override_resolution = apply_admin_live_override(resolution.profile, override)

    diagnostic = dynamics_runtime_diagnostic(resolution, override_resolution=override_resolution)

    assert diagnostic.override is not None
    assert diagnostic.override["safe_mode_locked"] is True
    assert diagnostic.profile.channel_summary["relational"]["sends"]["expression"] <= 0.2
    assert diagnostic.profile.channel_summary["relational"]["sends"]["memory"] > 0.2


def test_runtime_diagnostic_can_include_last_packet_result():
    resolution = load_cartridge_dynamics("brunel-lab-rk")
    packet_result = shape_signal_packet(
        SignalPacket(channel="relational", signal_value=0.8, source="test", confidence=0.9),
        resolution.profile,
    )

    diagnostic = dynamics_runtime_diagnostic(resolution, packet_result=packet_result)

    assert diagnostic.last_packet_result is not None
    assert diagnostic.last_packet_result["packet"]["channel"] == "relational"
    assert diagnostic.last_packet_result["shaped_packet"]["expression_value"] > 0
    assert diagnostic.last_packet_result["runtime_inert"] is True


def test_fallback_resolution_is_visible_in_diagnostics():
    resolution = load_cartridge_dynamics("unknown-cartridge")

    diagnostic = dynamics_runtime_diagnostic(resolution)

    assert diagnostic.fallback_used is True
    assert diagnostic.source == "neutral_fallback"
    assert diagnostic.cartridge_id == "neutral"
