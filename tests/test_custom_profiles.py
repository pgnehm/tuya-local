"""Custom profiles survive package replacement and preserve matching behavior."""

from unittest.mock import Mock

import pytest

from custom_components.tuya_local.helpers import device_config


@pytest.fixture
def directories(tmp_path, monkeypatch):
    packaged = tmp_path / "custom_components" / "tuya_local" / "devices"
    packaged.mkdir(parents=True)
    custom = tmp_path / "tuya_local_devices"
    custom.mkdir()
    monkeypatch.setattr(
        device_config.config_dir, "__file__", str(packaged / "__init__.py")
    )
    return packaged, custom


def profile(name):
    return f"name: {name}\nentities:\n  - entity: sensor\n    dps:\n      - id: 1\n        type: integer\n        name: sensor\n"


def test_custom_profile_precedes_package_and_is_listed_once(directories):
    packaged, custom = directories
    (packaged / "meter.yaml").write_text(profile("Packaged meter"))
    (custom / "meter.yaml").write_text(profile("Custom meter"))
    (packaged / "other.yaml").write_text(profile("Other meter"))
    assert list(device_config.available_configs()).count("meter.yaml") == 1
    assert device_config.get_config("meter").name == "Custom meter"
    assert device_config.get_config("other").name == "Other meter"
    (packaged / "meter.yaml").unlink()
    assert device_config.get_config("meter").name == "Custom meter"
    assert next(device_config.possible_matches({"1": 1})).name == "Custom meter"


def test_missing_custom_directory_keeps_stock_profiles(directories):
    packaged, custom = directories
    custom.rmdir()
    (packaged / "meter.yaml").write_text(profile("Packaged meter"))
    assert list(device_config.available_configs()) == ["meter.yaml"]
    assert device_config.get_config("meter").name == "Packaged meter"


@pytest.mark.parametrize("name", ["../secret", "..\\secret", "/absolute/path"])
def test_profile_cannot_escape_config_directory(directories, name):
    with pytest.raises(ValueError, match="filename"):
        device_config.get_config(name)


def test_freshness_applies_only_when_requested():
    config = {
        "entity": "sensor",
        "max_age": 120,
        "dps": [
            {"id": 6, "type": "integer", "name": "sensor"},
            {"id": 7, "type": "integer", "name": "optional", "optional": True},
        ],
    }
    entity = device_config.TuyaEntityConfig(Mock(), config)
    device = Mock(has_returned_state=True)
    device.is_property_fresh.return_value = False
    assert not entity.available(device)
    device.is_property_fresh.assert_called_once_with("6", 120)
    device.is_property_fresh.return_value = True
    assert entity.available(device)
    config.pop("max_age")
    device.is_property_fresh.reset_mock()
    assert entity.available(device)
    device.is_property_fresh.assert_not_called()


def test_optional_sensor_value_must_still_be_fresh():
    """Optional describes profile matching, not permission to show stale power."""
    config = {
        "entity": "sensor",
        "max_age": 120,
        "dps": [{"id": 6, "type": "integer", "name": "sensor", "optional": True}],
    }
    entity = device_config.TuyaEntityConfig(Mock(), config)
    device = Mock(has_returned_state=True)
    device.is_property_fresh.return_value = False
    assert not entity.available(device)
    device.is_property_fresh.assert_called_once_with("6", 120)
