"""Zonneplan Sensor."""

import logging
from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import datetime
from typing import Any

import homeassistant.util.dt as dt_util
from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
)

from .const import (
    BATTERY,
    BATTERY_ASSET_COSTS,
    BATTERY_CHARTS,
    BATTERY_CONTROL,
    CHARGE_POINT,
    DOMAIN,
    ELECTRICITY,
    ELECTRICITY_COST_ESTIMATE,
    ELECTRICITY_HOME_CONSUMPTION,
    ELECTRICITY_PRICES,
    ENERGY_SUPPLY_COSTS,
    GAS_PRICES,
    NONE_IS_ZERO,
    NONE_USE_PREVIOUS,
    P1_ELECTRICITY,
    P1_GAS,
    PV_INSTALL,
    SENSOR_TYPES,
    ZONNEPLAN_API_TIME_ZONE,
    ZonneplanSensorEntityDescription,
)
from .coordinators.account_data_coordinator import (
    ConnectionCoordinators,
    ZonneplanConfigEntry,
)
from .coordinators.battery_asset_costs_data_coordinator import (
    BatteryAssetCostsDataUpdateCoordinator,
)
from .coordinators.battery_charts_data_coordinator import (
    BatteryChartsDataUpdateCoordinator,
)
from .coordinators.battery_control_data_coordinator import (
    BatteryControlDataUpdateCoordinator,
)
from .coordinators.battery_data_coordinator import BatteryDataUpdateCoordinator
from .coordinators.charge_point_data_coordinator import ChargePointDataUpdateCoordinator
from .coordinators.cost_estimate_data_coordinator import CostEstimateDataUpdateCoordinator
from .coordinators.electricity_data_coordinator import ElectricityDataUpdateCoordinator
from .coordinators.electricity_home_consumption_data_coordinator import (
    ElectricityHomeConsumptionDataUpdateCoordinator,
)
from .coordinators.electricity_prices_data_coordinator import ElectricityPricesDataUpdateCoordinator
from .coordinators.energy_supply_costs_data_coordinator import (
    EnergySupplyCostsDataUpdateCoordinator,
)
from .coordinators.gas_data_coordinator import GasDataUpdateCoordinator
from .coordinators.gas_prices_data_coordinator import GasPricesDataUpdateCoordinator
from .coordinators.pv_data_coordinator import PvDataUpdateCoordinator
from .coordinators.summary_data_coordinator import SummaryDataUpdateCoordinator
from .coordinators.zonneplan_data_update_coordinator import (
    ZonneplanDataUpdateCoordinator,
)
from .entity import (
    BatteryEntity,
    ChargePointEntity,
    P1Entity,
    PvEntity,
    base_device_info,
)

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


# The connection coordinator that has to exist for the asset costs sensor of that asset.
_ENERGY_SUPPLY_ASSET_SENSORS = {
    "pv_flex_costs_today": PV_INSTALL,
    "battery_flex_costs_today": BATTERY,
    "charge_point_flex_costs_today": CHARGE_POINT,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZonneplanConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    entities = []

    connection_uuids: list[str] = list(entry.runtime_data.coordinators.keys())

    for uuid, connection in entry.runtime_data.coordinators.items():
        _LOGGER.debug("Setup sensors for connection %s", uuid)

        """Other connection uuids for possible migration of unique_ids"""
        other_connection_uuids = [u for u in connection_uuids if u != uuid]
        _LOGGER.debug("Other connections: %s", other_connection_uuids)

        await add_electricity_sensors(entities, connection, uuid, hass, other_connection_uuids)

        await add_gas_sensors(entities, connection, uuid, hass, other_connection_uuids)

        await add_pv_installation_sensors(entities, connection, uuid)

        await add_p1_electricity_sensors(entities, connection, uuid)

        await add_p1_gas_sensors(entities, connection, uuid)

        if connection.charge_point_installation:
            entities.extend(
                ZonneplanChargePointSensor(
                    uuid,
                    sensor_key,
                    connection.charge_point_installation,
                    0,
                    SENSOR_TYPES[CHARGE_POINT][sensor_key],
                )
                for sensor_key in SENSOR_TYPES[CHARGE_POINT]
            )

        if connection.home_battery_installation:
            entities.extend(
                ZonneplanBatterySensor(
                    uuid,
                    sensor_key,
                    connection.home_battery_installation,
                    0,
                    SENSOR_TYPES[BATTERY][sensor_key],
                )
                for sensor_key in SENSOR_TYPES[BATTERY]
            )

        if connection.battery_control:
            entities.extend(
                ZonneplanBatterySensor(
                    uuid,
                    sensor_key,
                    connection.battery_control,
                    -1,
                    SENSOR_TYPES[BATTERY_CONTROL][sensor_key],
                )
                for sensor_key in SENSOR_TYPES[BATTERY_CONTROL]
            )

        if connection.battery_asset_costs:
            entities.extend(
                ZonneplanBatterySensor(
                    uuid,
                    sensor_key,
                    connection.battery_asset_costs,
                    -1,
                    SENSOR_TYPES[BATTERY_ASSET_COSTS][sensor_key],
                )
                for sensor_key in SENSOR_TYPES[BATTERY_ASSET_COSTS]
            )

        if connection.battery_charts:
            entities.extend(
                ZonneplanBatterySensor(
                    uuid,
                    sensor_key,
                    connection.battery_charts,
                    -1,
                    SENSOR_TYPES[BATTERY_CHARTS][sensor_key],
                )
                for sensor_key in SENSOR_TYPES[BATTERY_CHARTS]
            )

        if connection.energy_supply_costs:
            entities.extend(
                ZonneplanEnergySupplyCostsSensor(
                    uuid,
                    sensor_key,
                    connection.energy_supply_costs,
                    -1,
                    SENSOR_TYPES[ENERGY_SUPPLY_COSTS][sensor_key],
                )
                for sensor_key in SENSOR_TYPES[ENERGY_SUPPLY_COSTS]
                if sensor_key not in _ENERGY_SUPPLY_ASSET_SENSORS or getattr(connection, _ENERGY_SUPPLY_ASSET_SENSORS[sensor_key])
            )

        if connection.electricity_home_consumption:
            entities.extend(
                ZonneplanElectricityHomeConsumptionSensor(
                    uuid,
                    sensor_key,
                    connection.electricity_home_consumption,
                    -1,
                    SENSOR_TYPES[ELECTRICITY_HOME_CONSUMPTION][sensor_key],
                )
                for sensor_key in SENSOR_TYPES[ELECTRICITY_HOME_CONSUMPTION]
            )

    async_add_entities(entities)


async def add_electricity_sensors(
    entities: list[Any], connection: ConnectionCoordinators, uuid: str, hass: HomeAssistant, other_connection_uuids: list[str]
) -> None:
    if not connection.electricity or not connection.electricity_prices:
        return

    entities.extend(
        ZonneplanElectricitySensor(
            uuid,
            sensor_key,
            connection.electricity,
            -1,
            SENSOR_TYPES[ELECTRICITY][sensor_key],
        )
        for sensor_key in SENSOR_TYPES[ELECTRICITY]
    )

    entities.extend(
        ZonneplanElectricitySensor(
            uuid,
            sensor_key,
            connection.electricity_prices,
            -1,
            SENSOR_TYPES[ELECTRICITY_PRICES][sensor_key],
        )
        for sensor_key in SENSOR_TYPES[ELECTRICITY_PRICES]
    )

    if connection.electricity_cost_estimate:
        entities.extend(
            ZonneplanElectricitySensor(
                uuid,
                sensor_key,
                connection.electricity_cost_estimate,
                -1,
                SENSOR_TYPES[ELECTRICITY_COST_ESTIMATE][sensor_key],
            )
            for sensor_key in SENSOR_TYPES[ELECTRICITY_COST_ESTIMATE]
        )

    """Migrate typo in forecast_ sensor keys."""
    for sensor_key in SENSOR_TYPES[ELECTRICITY_PRICES]:
        if sensor_key.startswith("forecast_"):
            _migrate_to_new_unique_id(hass, f"{uuid}_{sensor_key}", f"{uuid}_{sensor_key.replace('forecast_', 'forcast_')}")

    """Migrate old unique ids to new unique ids."""
    for other_connection_uud in other_connection_uuids:
        for sensor_key in SENSOR_TYPES[ELECTRICITY_PRICES]:
            _migrate_to_new_unique_id(hass, f"{uuid}_{sensor_key}", f"{other_connection_uud}_{sensor_key}")

    """Migrate current_tariff to current_electricity_tariff"""
    _migrate_to_new_unique_id(hass, f"{uuid}_current_electricity_tariff", f"{uuid}_current_tariff")


async def add_gas_sensors(entities: list[Any], connection: ConnectionCoordinators, uuid: str, hass: HomeAssistant, other_connection_uuids: list[str]) -> None:
    if not connection.gas_prices:
        return

    entities.extend(
        ZonneplanGasSensor(
            uuid,
            sensor_key,
            connection.gas_prices,
            -1,
            SENSOR_TYPES[GAS_PRICES][sensor_key],
        )
        for sensor_key in SENSOR_TYPES[GAS_PRICES]
    )

    """Migrate old unique ids to new unique ids."""
    for other_connection_uud in other_connection_uuids:
        for sensor_key in SENSOR_TYPES[GAS_PRICES]:
            _migrate_to_new_unique_id(hass, f"{uuid}_{sensor_key}", f"{other_connection_uud}_{sensor_key}")


async def add_p1_gas_sensors(entities: list[Any], connection: ConnectionCoordinators, uuid: str) -> None:
    if not connection.p1_gas:
        return

    entities.extend(
        ZonneplanP1Sensor(
            uuid,
            sensor_key,
            connection.p1_gas,
            -1,
            SENSOR_TYPES[P1_GAS]["totals"][sensor_key],
        )
        for sensor_key in SENSOR_TYPES[P1_GAS]["totals"]
    )
    for install_index in range(len(connection.p1_gas.contracts)):
        entities.extend(
            ZonneplanP1Sensor(
                uuid,
                sensor_key,
                connection.p1_gas,
                install_index,
                SENSOR_TYPES[P1_GAS]["install"][sensor_key],
            )
            for sensor_key in SENSOR_TYPES[P1_GAS]["install"]
        )


async def add_p1_electricity_sensors(entities: list[Any], connection: ConnectionCoordinators, uuid: str) -> None:
    if not connection.p1_electricity:
        return
    entities.extend(
        ZonneplanP1Sensor(
            uuid,
            sensor_key,
            connection.p1_electricity,
            -1,
            SENSOR_TYPES[P1_ELECTRICITY]["totals"][sensor_key],
        )
        for sensor_key in SENSOR_TYPES[P1_ELECTRICITY]["totals"]
    )

    for install_index in range(len(connection.p1_electricity.contracts)):
        entities.extend(
            ZonneplanP1Sensor(
                uuid,
                sensor_key,
                connection.p1_electricity,
                install_index,
                SENSOR_TYPES[P1_ELECTRICITY]["install"][sensor_key],
            )
            for sensor_key in SENSOR_TYPES[P1_ELECTRICITY]["install"]
        )


async def add_pv_installation_sensors(entities: list[Any], connection: ConnectionCoordinators, uuid: str) -> None:
    if not connection.pv_installation:
        return
    entities.extend(
        ZonneplanPvSensor(
            uuid,
            sensor_key,
            connection.pv_installation,
            -1,
            SENSOR_TYPES[PV_INSTALL]["totals"][sensor_key],
        )
        for sensor_key in SENSOR_TYPES[PV_INSTALL]["totals"]
    )

    for install_index in range(len(connection.pv_installation.contracts)):
        entities.extend(
            ZonneplanPvSensor(
                uuid,
                sensor_key,
                connection.pv_installation,
                install_index,
                SENSOR_TYPES[PV_INSTALL]["install"][sensor_key],
            )
            for sensor_key in SENSOR_TYPES[PV_INSTALL]["install"]
        )


def _migrate_to_new_unique_id(hass: HomeAssistant, new_unique_id: str, old_unique_id: str) -> None:
    """Migrate old unique ids to new unique ids."""
    ent_reg = entity_registry.async_get(hass)
    entity_id = ent_reg.async_get_entity_id(Platform.SENSOR, DOMAIN, new_unique_id)
    _LOGGER.debug("Migrate old unique_id [%s] to [%s]", old_unique_id, new_unique_id)
    if entity_id is not None:
        _LOGGER.debug("New entity already exists")
        return

    old_entity_id = ent_reg.async_get_entity_id(Platform.SENSOR, DOMAIN, old_unique_id)

    if old_entity_id is not None:
        try:
            ent_reg.async_update_entity(old_entity_id, new_unique_id=new_unique_id)
        except ValueError:
            _LOGGER.warning(
                "Skip migration of id [%s] to [%s] because it already exists",
                old_unique_id,
                new_unique_id,
            )
        else:
            _LOGGER.info(
                "Migrated unique_id from [%s] to [%s]",
                old_unique_id,
                new_unique_id,
            )
    else:
        _LOGGER.debug("No old entity found to migrate")


class ZonneplanSensor(CoordinatorEntity, RestoreSensor, ABC):
    """Abstract class for a zonneplan sensor."""

    coordinator: ZonneplanDataUpdateCoordinator
    entity_description: ZonneplanSensorEntityDescription
    _install_index: int

    def __init__(
        self,
        connection_uuid: str,
        sensor_key: str,
        coordinator: ZonneplanDataUpdateCoordinator,
        install_index: int,
        description: ZonneplanSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._connection_uuid = connection_uuid
        self._sensor_key = sensor_key
        self._install_index = install_index
        self.entity_description = description

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        if restored_data := await self.async_get_last_sensor_data():
            self._attr_native_value = restored_data.native_value

    @property
    @abstractmethod
    def install_uuid(self) -> str:
        pass

    @property
    def unique_id(self) -> str | None:
        """Return a unique ID."""
        return self.install_uuid + "_" + self._sensor_key

    @property
    def last_reset(self) -> datetime | None:
        if not self.entity_description.last_reset_key:
            return None

        value = self.coordinator.get_data_value(
            self.entity_description.last_reset_key.format(install_index=self._install_index),
        )

        if value:
            value = dt_util.parse_datetime(value)

        _LOGGER.debug("Last update %s: %s", self.unique_id, value)

        return value

    @callback
    def _handle_coordinator_update(self) -> None:
        value = self._value_from_coordinator()

        if value is None and self.entity_description.none_value_behaviour == NONE_USE_PREVIOUS:
            return

        _LOGGER.debug("Update %s: %s", self.unique_id, value)

        self._attr_native_value = value
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        if not self.entity_description.attributes:
            return None

        attrs = {}
        for attribute in self.entity_description.attributes:
            key = attribute.key_lambda() if attribute.key_lambda else attribute.key.format(install_index=self._install_index)
            value = self.coordinator.get_data_value(key)
            _LOGGER.debug("Update %s.attribute[%s]: %s", self.unique_id, attribute.label, value)
            attrs[attribute.label] = value

        return attrs

    def _value_from_coordinator(self) -> datetime | str | float | int | None:
        key = (
            self.entity_description.key_lambda()
            if self.entity_description.key_lambda
            else self.entity_description.key.format(install_index=self._install_index)
        )
        _LOGGER.debug("Key %s: %s", self.unique_id, key)
        raw_value = value = self.coordinator.get_data_value(key)

        if self.entity_description.value_fn:
            value = self.entity_description.value_fn(value)

        if value is None and self.entity_description.none_value_behaviour == NONE_IS_ZERO:
            value = 0

        # Converting value is only needed when value isn't None or 0
        if value:
            if self.entity_description.device_class == SensorDeviceClass.TIMESTAMP:
                if isinstance(value, str):
                    value = dt_util.parse_datetime(value)
                elif value > 100000000000000:  # noqa: PLR2004
                    value = datetime.fromtimestamp(value / 1000000, ZONNEPLAN_API_TIME_ZONE)
                else:
                    value = datetime.fromtimestamp(value / 1000, ZONNEPLAN_API_TIME_ZONE)

            if self.entity_description.value_factor:
                value = value * self.entity_description.value_factor

        _LOGGER.debug("Value %s: %s [%s]", self.unique_id, value, raw_value)

        return value


class ZonneplanElectricitySensor(ZonneplanSensor):
    coordinator: SummaryDataUpdateCoordinator | ElectricityPricesDataUpdateCoordinator | CostEstimateDataUpdateCoordinator
    _unrecorded_attributes = frozenset({"forecast", "bonus_active", "next_quarter"})

    def __init__(
        self,
        connection_uuid: str,
        sensor_key: str,
        coordinator: ZonneplanDataUpdateCoordinator | ElectricityPricesDataUpdateCoordinator | CostEstimateDataUpdateCoordinator,
        install_index: int,
        description: ZonneplanSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(connection_uuid, sensor_key, coordinator, install_index, description)

        self.entity_id = f"sensor.zonneplan_{sensor_key}"

    @property
    def install_uuid(self) -> str:
        """Return install ID."""
        return self._connection_uuid

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.contract["uuid"])},
            "manufacturer": "Zonneplan",
            "name": self.coordinator.contract["label"],
        }


class ZonneplanGasSensor(ZonneplanSensor):
    coordinator: GasPricesDataUpdateCoordinator
    _unrecorded_attributes = frozenset({"forecast"})

    def __init__(
        self,
        connection_uuid: str,
        sensor_key: str,
        coordinator: ZonneplanDataUpdateCoordinator,
        install_index: int,
        description: ZonneplanSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(connection_uuid, sensor_key, coordinator, install_index, description)

        self.entity_id = f"sensor.zonneplan_{sensor_key}"

    @property
    def install_uuid(self) -> str:
        """Return install ID."""
        return self._connection_uuid

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.contract["uuid"])},
            "manufacturer": "Zonneplan",
            "name": self.coordinator.contract["label"],
        }


class ZonneplanElectricityHomeConsumptionSensor(ZonneplanSensor):
    coordinator: ElectricityHomeConsumptionDataUpdateCoordinator

    def __init__(
        self,
        connection_uuid: str,
        sensor_key: str,
        coordinator: ElectricityHomeConsumptionDataUpdateCoordinator,
        install_index: int,
        description: ZonneplanSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(connection_uuid, sensor_key, coordinator, install_index, description)

        self.entity_id = f"sensor.zonneplan_{sensor_key}"

    @property
    def install_uuid(self) -> str:
        """Return install ID."""
        return self._connection_uuid

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information."""
        return base_device_info(self.coordinator.address_uuid)


class ZonneplanEnergySupplyCostsSensor(ZonneplanSensor):
    coordinator: EnergySupplyCostsDataUpdateCoordinator

    def __init__(
        self,
        connection_uuid: str,
        sensor_key: str,
        coordinator: EnergySupplyCostsDataUpdateCoordinator,
        install_index: int,
        description: ZonneplanSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(connection_uuid, sensor_key, coordinator, install_index, description)

        self.entity_id = f"sensor.zonneplan_{sensor_key}"

    @property
    def install_uuid(self) -> str:
        """Return install ID."""
        return self.coordinator.address_uuid

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information."""
        return base_device_info(self.coordinator.address_uuid)


class ZonneplanPvSensor(PvEntity, ZonneplanSensor):
    coordinator: PvDataUpdateCoordinator


class ZonneplanP1Sensor(P1Entity, ZonneplanSensor):
    coordinator: ElectricityDataUpdateCoordinator | GasDataUpdateCoordinator


class ZonneplanChargePointSensor(ChargePointEntity, ZonneplanSensor):
    coordinator: ChargePointDataUpdateCoordinator


class ZonneplanBatterySensor(BatteryEntity, ZonneplanSensor):
    coordinator: (
        BatteryDataUpdateCoordinator | BatteryAssetCostsDataUpdateCoordinator | BatteryChartsDataUpdateCoordinator | BatteryControlDataUpdateCoordinator
    )
    _unrecorded_attributes = frozenset({"powerplay"})
