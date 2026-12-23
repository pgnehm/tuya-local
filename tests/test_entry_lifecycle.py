"""Regression tests for unloading the platforms which were actually loaded."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.tuya_local import async_setup_entry, async_unload_entry
from custom_components.tuya_local.const import CONF_DEVICE_ID, CONF_TYPE, DOMAIN


@pytest.fixture
def lifecycle(mocker):
    device = Mock(has_returned_state=True)
    device.async_refresh = AsyncMock()
    hass = Mock()
    hass.data = {DOMAIN: {"example-device": {"device": device}}}
    hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    hass.config_entries.async_entries.return_value = []
    entry = SimpleNamespace(
        entry_id="example-entry",
        data={CONF_DEVICE_ID: "example-device", CONF_TYPE: "profile-before-edit"},
        options={},
        title="Example device",
        add_update_listener=Mock(return_value=Mock()),
        async_on_unload=Mock(),
    )
    profile = Mock()
    profile.all_entities.return_value = [
        SimpleNamespace(entity="sensor"),
        SimpleNamespace(entity="sensor"),
        SimpleNamespace(entity="switch"),
    ]
    mocker.patch("custom_components.tuya_local.async_start_discovery", new=AsyncMock())
    mocker.patch("custom_components.tuya_local.async_setup_services", new=AsyncMock())
    mocker.patch("custom_components.tuya_local.async_stop_discovery")
    mocker.patch("custom_components.tuya_local.setup_device", return_value=device)
    get_config = mocker.patch(
        "custom_components.tuya_local.get_config", return_value=profile
    )
    delete = mocker.patch(
        "custom_components.tuya_local.async_delete_device", new=AsyncMock()
    )
    return hass, entry, get_config, delete


async def test_unload_survives_profile_removal_or_renaming(lifecycle):
    hass, entry, get_config, delete = lifecycle
    assert await async_setup_entry(hass, entry)
    entry.async_on_unload.assert_called_once_with(
        entry.add_update_listener.return_value
    )
    get_config.side_effect = AssertionError("Unload must not reload an edited profile")
    assert await async_unload_entry(hass, entry)
    hass.config_entries.async_unload_platforms.assert_awaited_once_with(
        entry, frozenset({"sensor", "switch"})
    )
    delete.assert_awaited_once()
    assert "example-device" not in hass.data[DOMAIN]


async def test_failed_unload_keeps_device_and_platforms(lifecycle):
    hass, entry, _, delete = lifecycle
    assert await async_setup_entry(hass, entry)
    hass.config_entries.async_unload_platforms.return_value = False
    assert not await async_unload_entry(hass, entry)
    delete.assert_not_awaited()
    assert "example-device" in hass.data[DOMAIN]
