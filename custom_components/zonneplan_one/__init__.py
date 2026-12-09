"""The Zonneplan integration."""

import logging
from datetime import timedelta

import homeassistant.helpers.config_validation as cv
import homeassistant.util.dt as dt_util
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    aiohttp_client,
    config_entry_oauth2_flow,
)
from homeassistant.helpers import (
    device_registry as dr,
)
from homeassistant.helpers import (
    entity_registry as er,
)

from . import api, config_flow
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
    GAS,
    GAS_PRICES,
    P1_ELECTRICITY,
    P1_GAS,
    P1_INSTALL,
    PV_INSTALL,
)
from .coordinators.account_data_coordinator import (
    AccountDataUpdateCoordinator,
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
from .services import async_setup_fetch_statistics_service

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.DATETIME,
    Platform.NUMBER,
    Platform.SELECT,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


_LOGGER = logging.getLogger(__name__)


async def async_setup(
    hass: HomeAssistant,
    config: dict,  # noqa: ARG001
) -> bool:
    """Set up the Zonneplan component."""
    hass.data.setdefault(DOMAIN, {})

    config_flow.ZonneplanLoginFlowHandler.async_register_implementation(
        hass,
        api.ZonneplanOAuth2Implementation(api.AsyncConfigEntryAuth(aiohttp_client.async_get_clientsession(hass))),
    )

    async_setup_fetch_statistics_service(hass)

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ZonneplanConfigEntry) -> bool:  # noqa: PLR0912 PLR0915
    """Set up Zonneplan from a config entry."""
    implementation = await config_entry_oauth2_flow.async_get_config_entry_implementation(hass, entry)

    session = config_entry_oauth2_flow.OAuth2Session(hass, entry, implementation)
    zonneplan_api = api.AsyncConfigEntryAuth(aiohttp_client.async_get_clientsession(hass), session)

    account_coordinator = AccountDataUpdateCoordinator(hass, zonneplan_api)
    await account_coordinator.async_config_entry_first_refresh()

    entry.runtime_data = account_coordinator

    for address_group in account_coordinator.address_groups:
        # The costs endpoint is address scoped, so only the first electricity connection gets it.
        energy_supply_costs_added = False
        for connection in address_group.get("connections") or []:
            if len(connection["contracts"]) == 0:
                continue

            contracts = {}
            for contract in connection["contracts"]:
                # Filter out ended contracts
                try:
                    end_data = contract["end_date"] and dt_util.parse_datetime(contract["end_date"])
                    if end_data and end_data < dt_util.now():
                        _LOGGER.info("Skipping ended contract %s (ended at %s)", contract["type"], end_data)
                        continue
                except ValueError:
                    _LOGGER.warning("Could not parse end_date: %s", contract["end_date"])

                if contract["type"] not in contracts:
                    contracts[contract["type"]] = []
                contracts[contract["type"]].append(contract)

            if ELECTRICITY in contracts:
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    ELECTRICITY_PRICES,
                    ElectricityPricesDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[ELECTRICITY][0],
                    ),
                )
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    ELECTRICITY,
                    SummaryDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[ELECTRICITY][0],
                    ),
                )
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    ELECTRICITY_COST_ESTIMATE,
                    CostEstimateDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[ELECTRICITY][0],
                    ),
                )

                organization_uuid = address_group.get("organization_uuid")
                if organization_uuid and not energy_supply_costs_added:
                    account_coordinator.add_coordinator(
                        connection["uuid"],
                        ENERGY_SUPPLY_COSTS,
                        EnergySupplyCostsDataUpdateCoordinator(
                            hass,
                            zonneplan_api,
                            organization_uuid,
                            address_group["address"]["id"],
                            address_group["uuid"],
                        ),
                    )
                    energy_supply_costs_added = True
                elif not organization_uuid:
                    _LOGGER.info("Skipped ENERGY_SUPPLY_COSTS because the address group has no organization_uuid")

            if GAS in contracts:
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    GAS_PRICES,
                    GasPricesDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[GAS][0],
                    ),
                )

            if PV_INSTALL in contracts:
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    PV_INSTALL,
                    PvDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[PV_INSTALL],
                    ),
                )

            if P1_INSTALL in contracts:
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    P1_ELECTRICITY,
                    ElectricityDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[P1_INSTALL],
                    ),
                )

                gas_meter_registered = False
                for contract in contracts[P1_INSTALL]:
                    gas_last_measured_at = contract.get("meta", {}).get("gas_last_measured_at")
                    if gas_last_measured_at:
                        # Check if gas_last_measured_at is not older than 1 week
                        try:
                            last_measured_dt = dt_util.parse_datetime(gas_last_measured_at)
                            if last_measured_dt and (dt_util.now() - last_measured_dt <= timedelta(weeks=1)):
                                gas_meter_registered = True
                                break
                            if last_measured_dt:
                                _LOGGER.info("Skipped GAS because last measured value (%s) is older than 1 week", gas_last_measured_at)
                        except ValueError:
                            _LOGGER.warning("Could not parse gas_last_measured_at: %s", gas_last_measured_at)

                if gas_meter_registered:
                    account_coordinator.add_coordinator(
                        connection["uuid"],
                        P1_GAS,
                        GasDataUpdateCoordinator(
                            hass,
                            zonneplan_api,
                            address_group["uuid"],
                            connection["uuid"],
                            contracts[P1_INSTALL],
                        ),
                    )

            if CHARGE_POINT in contracts:
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    CHARGE_POINT,
                    ChargePointDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[CHARGE_POINT][0],
                    ),
                )

            if BATTERY in contracts:
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    BATTERY,
                    BatteryDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[BATTERY][0],
                    ),
                )
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    BATTERY_ASSET_COSTS,
                    BatteryAssetCostsDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[BATTERY][0],
                    ),
                )
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    BATTERY_CHARTS,
                    BatteryChartsDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[BATTERY][0],
                    ),
                )
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    BATTERY_CONTROL,
                    BatteryControlDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[BATTERY][0],
                    ),
                )
                account_coordinator.add_coordinator(
                    connection["uuid"],
                    ELECTRICITY_HOME_CONSUMPTION,
                    ElectricityHomeConsumptionDataUpdateCoordinator(
                        hass,
                        zonneplan_api,
                        address_group["uuid"],
                        connection["uuid"],
                        contracts[BATTERY][0],
                    ),
                )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Clean up unused device entries with no entities
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    device_entries = dr.async_entries_for_config_entry(device_registry, config_entry_id=entry.entry_id)
    for dev in device_entries:
        dev_entities = er.async_entries_for_device(entity_registry, dev.id, include_disabled_entities=True)
        if not dev_entities:
            _LOGGER.info("Removing obsolete device entry %s", dev.name)
            device_registry.async_remove_device(dev.id)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZonneplanConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entry.runtime_data.coordinators.clear()

    return unload_ok
