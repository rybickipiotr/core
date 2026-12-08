"""The Flexit Nordic (BACnet) integration."""

import asyncio.exceptions
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import override

import flexit_bacnet
from flexit_bacnet import FlexitBACnet
from flexit_bacnet.bacnet import DecodingError

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import FlexitConfigEntry, FlexitCoordinator
from .entity import FlexitEntity

DEHUMIDIFICATION_SLOPE_CONTROL_MODES: dict[int, str] = {
    flexit_bacnet.DEHUMIDIFICATION_SLOPE_CONTROL_DISABLED: "disabled",
    flexit_bacnet.DEHUMIDIFICATION_SLOPE_CONTROL_EXTRACT_AIR: "extract_air",
    flexit_bacnet.DEHUMIDIFICATION_SLOPE_CONTROL_ROOM_MAX: "room_max",
}


@dataclass(kw_only=True, frozen=True)
class FlexitSelectEntityDescription(SelectEntityDescription):
    """Describes a Flexit select entity."""

    states: dict[int, str]
    current_fn: Callable[[FlexitBACnet], int | None]
    select_fn: Callable[[FlexitBACnet, int], Awaitable[None]]


SELECTS: tuple[FlexitSelectEntityDescription, ...] = (
    FlexitSelectEntityDescription(
        key="dehumidification_slope_control",
        translation_key="dehumidification_slope_control",
        entity_category=EntityCategory.CONFIG,
        options=list(DEHUMIDIFICATION_SLOPE_CONTROL_MODES.values()),
        states=DEHUMIDIFICATION_SLOPE_CONTROL_MODES,
        current_fn=lambda data: data.dehumidification_slope_control,
        select_fn=lambda data, mode: data.set_dehumidification_slope_control(mode),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: FlexitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Flexit (bacnet) select from a config entry."""
    coordinator = config_entry.runtime_data

    async_add_entities(
        FlexitSelect(coordinator, description)
        for description in SELECTS
        if description.current_fn(coordinator.data) is not None
    )


PARALLEL_UPDATES = 1


class FlexitSelect(FlexitEntity, SelectEntity):
    """Representation of a Flexit select."""

    entity_description: FlexitSelectEntityDescription

    def __init__(
        self,
        coordinator: FlexitCoordinator,
        entity_description: FlexitSelectEntityDescription,
    ) -> None:
        """Initialize Flexit (bacnet) select."""
        super().__init__(coordinator)

        self.entity_description = entity_description
        self._attr_unique_id = (
            f"{coordinator.device.serial_number}-{entity_description.key}"
        )

    @property
    @override
    def current_option(self) -> str | None:
        """Return the selected option."""
        value = self.entity_description.current_fn(self.coordinator.data)
        if value is None:
            return None
        return self.entity_description.states.get(value)

    @override
    async def async_select_option(self, option: str) -> None:
        """Change the selected option."""
        value = next(
            value
            for value, name in self.entity_description.states.items()
            if name == option
        )
        try:
            await self.entity_description.select_fn(self.coordinator.data, value)
        except (asyncio.exceptions.TimeoutError, ConnectionError, DecodingError) as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="set_value_error",
                translation_placeholders={
                    "value": option,
                },
            ) from exc
        finally:
            await self.coordinator.async_refresh()
