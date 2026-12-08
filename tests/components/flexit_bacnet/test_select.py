"""Tests for the Flexit Nordic (BACnet) select entities."""

from unittest.mock import AsyncMock

from flexit_bacnet import DecodingError
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.flexit_bacnet.const import DOMAIN
from homeassistant.components.select import (
    DOMAIN as SELECT_DOMAIN,
    SelectService,
    SelectServiceArgument,
)
from homeassistant.const import STATE_UNKNOWN, Platform, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from . import setup_with_selected_platforms

ENTITY_ID = "select.device_name_humidity_rise_control"


async def test_selects(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    entity_registry: er.EntityRegistry,
    mock_flexit_bacnet: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test select states are correctly collected from library."""
    await setup_with_selected_platforms(hass, mock_config_entry, [Platform.SELECT])

    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


async def test_select_option(
    hass: HomeAssistant,
    mock_flexit_bacnet: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test changing the humidity rise control mode."""
    await setup_with_selected_platforms(hass, mock_config_entry, [Platform.SELECT])

    mock_flexit_bacnet.dehumidification_slope_control = 1

    await hass.services.async_call(
        SELECT_DOMAIN,
        SelectService.SELECT_OPTION,
        {TargetKey.ENTITY_ID: ENTITY_ID, SelectServiceArgument.OPTION: "disabled"},
        blocking=True,
    )

    mock_flexit_bacnet.set_dehumidification_slope_control.assert_awaited_once_with(1)
    assert hass.states.get(ENTITY_ID).state == "disabled"


async def test_select_option_error(
    hass: HomeAssistant,
    mock_flexit_bacnet: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test a failed write raises an error."""
    await setup_with_selected_platforms(hass, mock_config_entry, [Platform.SELECT])

    mock_flexit_bacnet.set_dehumidification_slope_control.side_effect = DecodingError

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            SELECT_DOMAIN,
            SelectService.SELECT_OPTION,
            {TargetKey.ENTITY_ID: ENTITY_ID, SelectServiceArgument.OPTION: "room_max"},
            blocking=True,
        )

    assert hass.states.get(ENTITY_ID).state == "extract_air"


async def test_select_unknown_value(
    hass: HomeAssistant,
    mock_flexit_bacnet: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test a value outside the known modes is reported as unknown."""
    mock_flexit_bacnet.dehumidification_slope_control = 9

    await setup_with_selected_platforms(hass, mock_config_entry, [Platform.SELECT])

    assert hass.states.get(ENTITY_ID).state == STATE_UNKNOWN


async def test_select_not_supported(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_flexit_bacnet: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the select is not created on units without humidity rise control."""
    mock_flexit_bacnet.dehumidification_slope_control = None

    await setup_with_selected_platforms(hass, mock_config_entry, [Platform.SELECT])

    assert not entity_registry.async_get_entity_id(
        Platform.SELECT, DOMAIN, "0000-0001-dehumidification_slope_control"
    )
