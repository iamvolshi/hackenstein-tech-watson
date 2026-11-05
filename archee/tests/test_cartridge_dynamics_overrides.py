import pytest

from backend.arche.cartridge_dynamics import (
    AdminLiveOverride,
    ChannelDynamics,
    ChannelSends,
    brunel_lab_rk_dynamics,
    psyrene_dynamics,
)
from backend.arche.cartridge_dynamics_overrides import (
    SAFE_MODE_EXPRESSION_SEND_CEILING,
    apply_admin_live_override,
)


def test_admin_override_does_not_mutate_original_profile():
    profile = brunel_lab_rk_dynamics()
    before_expression = profile.channel_dynamics["relational"].sends.expression

    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        channel_overrides={"relational": {"expression_send": 0.1}},
    )

    resolution = apply_admin_live_override(profile, override)

    assert profile.channel_dynamics["relational"].sends.expression == before_expression
    assert resolution.adjusted_profile.channel_dynamics["relational"].sends.expression == 0.1
    assert resolution.adjusted_profile is not profile
    assert resolution.metadata["runtime_inert"] is True


def test_reset_to_cartridge_defaults_returns_clean_copy_without_applying_override():
    profile = brunel_lab_rk_dynamics()
    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        reset_to_cartridge_defaults=True,
        channel_overrides={"relational": {"expression_send": 0.1}},
    )

    resolution = apply_admin_live_override(profile, override)

    assert resolution.applied is False
    assert resolution.reset_to_defaults is True
    assert resolution.adjusted_profile.channel_dynamics["relational"].sends.expression == profile.channel_dynamics["relational"].sends.expression
    assert resolution.adjusted_profile is not profile


def test_mismatched_override_target_is_rejected():
    profile = brunel_lab_rk_dynamics()
    override = AdminLiveOverride(target_cartridge_id="psyrene-lab")

    with pytest.raises(ValueError):
        apply_admin_live_override(profile, override)


def test_global_volume_multiplier_adjusts_send_levels_on_copy():
    profile = brunel_lab_rk_dynamics()
    before = profile.channel_dynamics["memory"].sends.memory
    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        metadata={"global_volume_multiplier": 0.5},
    )

    resolution = apply_admin_live_override(profile, override)

    assert resolution.adjusted_profile.channel_dynamics["memory"].sends.memory == pytest.approx(before * 0.5)
    assert profile.channel_dynamics["memory"].sends.memory == before
    assert "global_volume_multiplier" in resolution.notes


def test_global_expression_ceiling_clamps_outward_expression_only():
    profile = brunel_lab_rk_dynamics()
    before_memory = profile.channel_dynamics["relational"].sends.memory
    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        metadata={"expression_ceiling": 0.2},
    )

    resolution = apply_admin_live_override(profile, override)
    relational = resolution.adjusted_profile.channel_dynamics["relational"]

    assert relational.sends.expression == 0.2
    assert relational.sends.memory == before_memory


def test_channel_override_can_adjust_specific_channel_values():
    profile = brunel_lab_rk_dynamics()
    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        channel_overrides={
            "relational": {
                "threshold": 0.4,
                "ceiling": 0.55,
                "expression_send": 0.15,
                "memory_send": 0.9,
            }
        },
    )

    resolution = apply_admin_live_override(profile, override)
    relational = resolution.adjusted_profile.channel_dynamics["relational"]

    assert relational.threshold == 0.4
    assert relational.ceiling == 0.55
    assert relational.sends.expression == 0.15
    assert relational.sends.memory == 0.9
    assert "channel:relational" in resolution.notes


def test_unknown_channel_override_creates_neutral_channel_shape():
    profile = brunel_lab_rk_dynamics()
    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        channel_overrides={
            "new_channel": {
                "enabled": False,
                "expression_send": 0.9,
            }
        },
    )

    resolution = apply_admin_live_override(profile, override)
    channel = resolution.adjusted_profile.channel_dynamics["new_channel"]

    assert isinstance(channel, ChannelDynamics)
    assert channel.channel == "new_channel"
    assert channel.enabled is False
    assert channel.sends.expression == 0.9


def test_safe_mode_clamps_expression_without_reducing_memory_pressure():
    profile = brunel_lab_rk_dynamics()
    before_memory = profile.channel_dynamics["relational"].sends.memory
    before_expression = profile.channel_dynamics["relational"].sends.expression

    override = AdminLiveOverride(
        target_cartridge_id="brunel-lab-rk",
        lock_safe_mode=True,
    )

    resolution = apply_admin_live_override(profile, override)
    relational = resolution.adjusted_profile.channel_dynamics["relational"]

    assert before_expression > SAFE_MODE_EXPRESSION_SEND_CEILING
    assert relational.sends.expression == SAFE_MODE_EXPRESSION_SEND_CEILING
    assert relational.sends.memory == before_memory
    assert resolution.safe_mode_locked is True
    assert resolution.adjusted_profile.expression_permissions.self_reference is False
    assert resolution.adjusted_profile.expression_permissions.sentience_language is False
    assert resolution.adjusted_profile.expression_permissions.business_safe is True


def test_safe_mode_clamps_self_reference_channel_ceiling_and_limiter():
    profile = psyrene_dynamics()
    override = AdminLiveOverride(
        target_cartridge_id="psyrene-lab",
        lock_safe_mode=True,
    )

    resolution = apply_admin_live_override(profile, override)
    self_reference = resolution.adjusted_profile.channel_dynamics["self_reference"]

    assert self_reference.ceiling <= 0.25
    assert self_reference.limiter <= 0.25
    assert self_reference.sends.expression <= SAFE_MODE_EXPRESSION_SEND_CEILING


def test_wildcard_target_can_apply_to_any_profile():
    profile = brunel_lab_rk_dynamics()
    override = AdminLiveOverride(
        target_cartridge_id="*",
        channel_overrides={"relational": {"expression_send": 0.05}},
    )

    resolution = apply_admin_live_override(profile, override)

    assert resolution.adjusted_profile.channel_dynamics["relational"].sends.expression == 0.05
