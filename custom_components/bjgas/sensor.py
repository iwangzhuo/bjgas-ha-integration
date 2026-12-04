"""北京燃气传感器实体."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import BeijingGasCoordinator


@dataclass(frozen=True)
class BeijingGasSensorDescription(SensorEntityDescription):
    """北京燃气传感器描述."""

    value_fn: Callable[[dict[str, Any]], Any] | None = None
    attributes_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    icon: str = "mdi:fire"


SENSORS: tuple[BeijingGasSensorDescription, ...] = (
    BeijingGasSensorDescription(
        key="balance",
        translation_key="balance",
        native_unit_of_measurement="CNY",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:cash",
        value_fn=lambda d: d.get("balance"),
    ),
    BeijingGasSensorDescription(
        key="year_usage",
        translation_key="year_usage",
        native_unit_of_measurement="m³",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:fire",
        value_fn=lambda d: d.get("year_total"),
        attributes_fn=lambda d: {"monthly": d.get("year_monthly", [])},
    ),
    BeijingGasSensorDescription(
        key="month_usage",
        translation_key="month_usage",
        native_unit_of_measurement="m³",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:calendar-month",
        value_fn=lambda d: d.get("month_usage"),
        attributes_fn=lambda d: {"month": d.get("month_of")},
    ),
    BeijingGasSensorDescription(
        key="month_cost",
        translation_key="month_cost",
        native_unit_of_measurement="CNY",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:cash-register",
        value_fn=lambda d: d.get("month_cost"),
        attributes_fn=lambda d: {
            "usage_m3": d.get("month_usage"),
            "gas_price": d.get("gas_price"),
        },
    ),
    BeijingGasSensorDescription(
        key="week_usage",
        translation_key="week_usage",
        native_unit_of_measurement="m³",
        icon="mdi:chart-bar",
        value_fn=lambda d: d.get("week_total"),
        attributes_fn=lambda d: {
            "daily": d.get("week_daily", []),
            "latest_day": d.get("week_latest_day"),
            "latest_usage": d.get("week_latest"),
        },
    ),
    BeijingGasSensorDescription(
        key="gas_price",
        translation_key="gas_price",
        native_unit_of_measurement="CNY/m³",
        icon="mdi:price-tag",
        value_fn=lambda d: d.get("gas_price"),
        attributes_fn=lambda d: {"step_prices": d.get("step_prices", {})},
    ),
    BeijingGasSensorDescription(
        key="valve_status",
        translation_key="valve_status",
        icon="mdi:valve",
        value_fn=lambda d: d.get("valve_status"),
    ),
    BeijingGasSensorDescription(
        key="battery",
        translation_key="battery",
        native_unit_of_measurement="V",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery",
        value_fn=lambda d: d.get("battery"),
    ),
    BeijingGasSensorDescription(
        key="update_date",
        translation_key="update_date",
        icon="mdi:clock-outline",
        value_fn=lambda d: d.get("update_date"),
    ),
)

# 近七天每日用量:day_1=昨天 ... day_7,拆成独立实体方便画柱状图
for _i in range(1, 8):
    _key = f"day_{_i}"
    SENSORS += (
        BeijingGasSensorDescription(
            key=_key,
            translation_key=_key,
            native_unit_of_measurement="m³",
            icon="mdi:gas-station",
            value_fn=lambda d, k=_key: d.get(k),
            attributes_fn=lambda d, k=_key: {"date": d.get(f"{k}_date")},
        ),
    )


# 近十二个月用量:month_1=上月 ... month_12,拆成独立实体方便画柱状图
for _i in range(1, 13):
    _mkey = f"month_{_i}"
    SENSORS += (
        BeijingGasSensorDescription(
            key=_mkey,
            translation_key=_mkey,
            native_unit_of_measurement="m³",
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:chart-bar",
            value_fn=lambda d, k=_mkey: d.get(k),
            attributes_fn=lambda d, k=_mkey: {
                "month": d.get(f"{k}_label"),
                "amount": d.get(f"{k}_amount"),
            },
        ),
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """设置传感器."""
    coordinator: BeijingGasCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        BeijingGasSensor(coordinator, entry, description) for description in SENSORS
    )


class BeijingGasSensor(CoordinatorEntity[BeijingGasCoordinator], SensorEntity):
    """北京燃气传感器."""

    entity_description: BeijingGasSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: BeijingGasCoordinator,
        entry: ConfigEntry,
        description: BeijingGasSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.data.get("user_code", entry.entry_id))},
            "name": "北京燃气智能表",
            "manufacturer": MANUFACTURER,
            "model": "NB-IoT 智能燃气表",
        }

    @property
    def native_value(self) -> Any:
        if self.coordinator.data is None or self.entity_description.value_fn is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self.coordinator.data is None or self.entity_description.attributes_fn is None:
            return {}
        return self.entity_description.attributes_fn(self.coordinator.data) or {}
