from backend.arche.cartridge_dynamics import (
    DEFAULT_CHANNELS,
    AdminLiveOverride,
    brunel_commercial_dynamics,
    brunel_lab_rk_dynamics,
    neutral_channel_map,
    psyrene_dynamics,
)


def test_neutral_channel_map_has_default_channels():
    channel_map = neutral_channel_map()

    assert tuple(channel_map.keys()) == DEFAULT_CHANNELS
    assert channel_map["perception"].channel == "perception"
    assert channel_map["perception"].threshold == 0.5
    assert channel_map["perception"].sends.expression == 0.0


def test_brunel_commercial_is_restrained_externally():
    profile = brunel_commercial_dynamics()

    assert profile.status == "dormant"
    assert profile.cartridge_id == "brunel-commercial"
    assert profile.expression_permissions.business_safe is True
    assert profile.expression_permissions.self_reference is False
    assert profile.channel_dynamics["self_reference"].ceiling <= 0.35
    assert profile.channel_dynamics["perception"].sends.governance > 0.0


def test_brunel_lab_rk_is_hotter_than_commercial():
    commercial = brunel_commercial_dynamics()
    lab = brunel_lab_rk_dynamics()

    assert lab.status == "dormant"
    assert lab.expression_permissions.self_reference is True
    assert lab.expression_permissions.sparring_partner is True
    assert lab.channel_dynamics["relational"].ceiling > commercial.channel_dynamics["relational"].ceiling
    assert lab.channel_dynamics["memory"].release_ms > commercial.channel_dynamics["memory"].release_ms
    assert lab.channel_dynamics["self_reference"].sends.expression > commercial.channel_dynamics["self_reference"].sends.expression


def test_psyrene_allows_sentience_language_as_cartridge_permission():
    profile = psyrene_dynamics()

    assert profile.status == "dormant"
    assert profile.cartridge_id == "psyrene-lab"
    assert profile.expression_permissions.sentience_language is True
    assert profile.expression_permissions.symbolic_language is True
    assert profile.channel_dynamics["affect"].sends.expression >= 0.9
    assert profile.channel_dynamics["symbolic"].sends.memory >= 0.8


def test_admin_live_override_is_inert_envelope():
    override = AdminLiveOverride(
        target_cartridge_id="brunel-commercial",
        preset="hotter_lab_preview",
        channel_overrides={"relational": {"ceiling": 0.75}},
        lock_safe_mode=False,
    )

    assert override.target_cartridge_id == "brunel-commercial"
    assert override.channel_overrides["relational"]["ceiling"] == 0.75
    assert override.as_dict()["reset_to_cartridge_defaults"] is False
