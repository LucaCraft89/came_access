"""Self-check for the two discovery shapes.

Run directly (`python3 tests/test_discovery.py`) or under pytest.
Only needs aiohttp, which the api module imports.
"""
import importlib.util
import sys
import types
from pathlib import Path

# Load api.py without importing the package __init__, which pulls in Home Assistant.
_PKG_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "came_access"
_pkg = types.ModuleType("came_access_pkg")
_pkg.__path__ = [str(_PKG_DIR)]
sys.modules["came_access_pkg"] = _pkg
_spec = importlib.util.spec_from_file_location("came_access_pkg.api", _PKG_DIR / "api.py")
api = importlib.util.module_from_spec(_spec)
sys.modules["came_access_pkg.api"] = api
_spec.loader.exec_module(api)

CameAccessDiscoveryError = api.CameAccessDiscoveryError
_extract_door_config = api._extract_door_config
_extract_plant_config = api._extract_plant_config

# A legacy /sites/{id}/devices device whose SipAccounts entry has no
# SipPassword — what newer CAME accounts get back.
LEGACY_DEVICE = {
    "Id": 42,
    "Keycode": "7FDF0BAD03DB7B0A",
    "Modules": [
        {
            "ModuleId": 1,
            "Settings": [
                {"SettingId": 3, "Value": "00800000001"},
                {"SettingId": 4, "Value": "00e00001"},
            ],
        },
        {
            "ModuleId": 2,
            "Features": [
                {
                    "FeatureId": 4,
                    "AliasName": "Mobile App 4",
                    "Settings": [
                        {"SettingId": 1, "Value": "00700100003"},
                        {"SettingId": 2, "Value": "00e70003"},
                        {"SettingId": 5, "Value": "true"},
                    ],
                }
            ],
            "SipAccounts": [{"SipUsername": "00700100003", "SipPassword": ""}],
        },
    ],
}

# One plant from /sites/{id}/plants, with an AUX output on the entry panel.
PLANT = {
    "Id": 7,
    "Keycode": "7FDF0BAD03DB7B0A",
    "Modules": [
        {
            "ModuleId": 1,
            "Settings": [{"SettingId": 4, "Value": "00e00002"}],
            "Features": [
                {
                    "FeatureId": 8,
                    "AliasName": "Driveway gate",
                    "Settings": [{"SettingId": 6, "Value": "slidinggate.png"}],
                }
            ],
        },
        {
            "ModuleId": 2,
            "Features": [
                {
                    "FeatureId": 4,
                    "AliasName": "Mobile App 1",
                    "Settings": [
                        {"SettingId": 1, "Value": "00700100003"},
                        {"SettingId": 2, "Value": "00e70003"},
                    ],
                    "SipAccount": {"UserEmail": "me@example.com"},
                }
            ],
        },
    ],
}


def test_legacy_uses_typed_password_when_api_omits_it():
    cfg = _extract_door_config(
        LEGACY_DEVICE,
        keycode="",
        device_token="tok",
        sip_password_override="typed-by-user",
    )
    assert cfg.sip_password == "typed-by-user"
    assert cfg.sip_user == "00700100003"
    assert cfg.panel_addr == "00e00001"       # from the entry-panel module
    assert cfg.target_user == "00800000001"


def test_legacy_without_password_anywhere_fails_loudly():
    try:
        _extract_door_config(LEGACY_DEVICE, keycode="", device_token="tok")
    except CameAccessDiscoveryError as exc:
        assert "sip_password" in str(exc)
    else:
        raise AssertionError("expected CameAccessDiscoveryError")


def test_legacy_keeps_api_password_over_the_typed_one():
    dev = {
        **LEGACY_DEVICE,
        "Modules": [
            LEGACY_DEVICE["Modules"][0],
            {
                **LEGACY_DEVICE["Modules"][1],
                "SipAccounts": [
                    {"SipUsername": "00700100003", "SipPassword": "from-api"}
                ],
            },
        ],
    }
    cfg = _extract_door_config(
        dev, keycode="", device_token="tok", sip_password_override="typed-by-user"
    )
    assert cfg.sip_password == "from-api"


def test_plants_path_still_yields_aux_outputs():
    cfg, aux = _extract_plant_config(
        PLANT, login_email="me@example.com", sip_password="typed-by-user"
    )
    assert cfg.sip_user == "00700100003"
    assert cfg.panel_addr == "00e00002"
    assert aux == [{"code": 1, "label": "Driveway gate", "icon": "slidinggate.png"}]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all discovery checks passed")
