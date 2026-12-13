"""Tests for the daily energy supply costs: the request, the statistics and the sensors of today."""

import asyncio
import copy
from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.zonneplan_one.const import DOMAIN, ZONNEPLAN_API_TIME_ZONE
from custom_components.zonneplan_one.coordinators.statistics import EnergySupplyCostsStatisticsService, StatisticChannelState

from .common import (
    ADDRESS_ID,
    ADDRESS_UUID,
    CONNECTION_UUID,
    ENERGY_SUPPLY_COSTS_URL,
    ORGANIZATION_UUID,
    accounts_from_connections,
    energy_supply_costs,
    entity_id_for,
    mock_api,
    refresh_coordinators,
)
from .conftest import NOW

MODULE = "custom_components.zonneplan_one.coordinators.statistics"
SUFFIX = ADDRESS_UUID.replace("-", "_")
DELIVERY = f"{DOMAIN}:energy_supply_delivery_costs_{SUFFIX}"
DELIVERY_EXCL_TAX = f"{DOMAIN}:energy_supply_delivery_costs_excl_tax_{SUFFIX}"
COMPENSATION = f"{DOMAIN}:energy_supply_production_compensation_{SUFFIX}"
COMPENSATION_EXCL_TAX = f"{DOMAIN}:energy_supply_production_compensation_excl_tax_{SUFFIX}"
TODAY = NOW.astimezone(ZONNEPLAN_API_TIME_ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
YESTERDAY = TODAY - timedelta(days=1)


def _stamped(day: datetime, name: str = "energy_supply_costs_day.json", **amounts: int) -> dict[str, Any]:
    """Return the payload as the statistics service sees it: with the day it covers."""
    return {**energy_supply_costs(name, **amounts), "date": day.isoformat()}


def _api_days(api: MagicMock, days: dict[datetime, dict[str, Any]]) -> None:
    """Answer the costs of each given day, and zero costs for any other day."""
    payloads = {day.date(): payload for day, payload in days.items()}

    async def get(_organization: str, _address: str, start_date: date, _end_date: date, **_: Any) -> dict[str, Any]:
        return payloads.get(start_date, energy_supply_costs(delivery=0, production=0))

    api.async_get_energy_supply_costs.side_effect = get


def _requested_days(api: MagicMock) -> list[str]:
    return [call.args[2].isoformat() for call in api.async_get_energy_supply_costs.call_args_list]


def _states(
    service: EnergySupplyCostsStatisticsService, last_time: datetime, *, total_sum: float = 0.0, last_value: float | None = None
) -> dict[str, StatisticChannelState]:
    return {
        config.key: StatisticChannelState(config=config, last_time=last_time, total_sum=total_sum, last_state_value=last_value)
        for config in service.channel_configs
    }


def _rows(states: dict[str, StatisticChannelState], key: str) -> list[tuple[datetime, float, float]]:
    return [(row["start"], pytest.approx(row["state"]), pytest.approx(row["sum"])) for row in states[key].pending]


async def _stored_rows(hass: HomeAssistant, statistic_id: str, start: datetime) -> list[tuple[float, float, float]]:
    await async_wait_recording_done(hass)
    stats = await get_instance(hass).async_add_executor_job(statistics_during_period, hass, start, None, {statistic_id}, "hour", None, {"sum", "state"})
    return [(row["start"], pytest.approx(row["state"]), pytest.approx(row["sum"])) for row in stats.get(statistic_id, [])]


@pytest.fixture
def api() -> MagicMock:
    api = MagicMock()
    api.async_get_energy_supply_costs = AsyncMock(return_value=energy_supply_costs(delivery=0, production=0))
    return api


@pytest.fixture
def service(hass: HomeAssistant, api: MagicMock) -> EnergySupplyCostsStatisticsService:
    return EnergySupplyCostsStatisticsService(hass, api, ORGANIZATION_UUID, ADDRESS_ID, ADDRESS_UUID)


@pytest.fixture
def added_statistics() -> Generator[MagicMock]:
    with patch(f"{MODULE}.async_add_external_statistics") as mock:
        yield mock


async def test_today_is_requested_as_a_single_day_in_the_api_time_zone(service: EnergySupplyCostsStatisticsService, api: MagicMock, freezer: Any) -> None:
    # 23:30 UTC is already the next day in the Netherlands.
    freezer.move_to(datetime(2025, 12, 21, 23, 30, tzinfo=UTC))

    payload = await service.async_fetch_today()

    api.async_get_energy_supply_costs.assert_awaited_once_with(ORGANIZATION_UUID, ADDRESS_ID, date(2025, 12, 22), date(2025, 12, 22), ignore_etag=False)
    assert datetime.fromisoformat(payload["date"]) == datetime(2025, 12, 22, tzinfo=ZONNEPLAN_API_TIME_ZONE)


async def test_unchanged_costs_return_nothing(service: EnergySupplyCostsStatisticsService, api: MagicMock) -> None:
    api.async_get_energy_supply_costs.return_value = None

    assert await service.async_fetch_today() is None


def test_a_day_is_one_statistic_at_the_start_of_the_day_with_positive_compensation(service: EnergySupplyCostsStatisticsService) -> None:
    states = _states(service, YESTERDAY)

    service._ingest_measurements(service._extract_measurements(_stamped(TODAY), "test"), states)

    assert _rows(states, "delivery_costs") == [(TODAY, 12.7395811, 12.7395811)]
    assert _rows(states, "delivery_costs_excl_tax") == [(TODAY, 10.921118, 10.921118)]
    assert _rows(states, "production_compensation") == [(TODAY, 0.1602046, 0.1602046)]
    assert _rows(states, "production_compensation_excl_tax") == [(TODAY, 0.1398086, 0.1398086)]


def test_a_later_update_of_the_same_day_only_adds_the_difference(service: EnergySupplyCostsStatisticsService) -> None:
    states = _states(service, TODAY, total_sum=10.0, last_value=0.5)

    service._ingest_measurements(service._extract_measurements(_stamped(TODAY, delivery=6000000), "test"), states)

    assert _rows(states, "delivery_costs") == [(TODAY, 0.6, 10.1)]


def test_a_missing_amount_only_skips_that_statistic(service: EnergySupplyCostsStatisticsService) -> None:
    payload = _stamped(TODAY)
    del payload["usage_costs"]["electricity_costs"]["production_costs"]
    states = _states(service, YESTERDAY)

    service._ingest_measurements(service._extract_measurements(payload, "test"), states)

    assert states["production_compensation"].pending == []
    assert _rows(states, "delivery_costs") == [(TODAY, 12.7395811, 12.7395811)]


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({}, id="empty"),
        pytest.param({"date": TODAY.isoformat()}, id="no_usage_costs"),
        pytest.param({"date": TODAY.isoformat(), "usage_costs": {"electricity_costs": None}}, id="no_electricity_costs"),
    ],
)
def test_payload_without_electricity_costs_has_no_measurements(service: EnergySupplyCostsStatisticsService, payload: dict[str, Any]) -> None:
    assert service._extract_measurements(payload, "test") == []


def test_statistics_are_in_euro_without_a_unit_class(service: EnergySupplyCostsStatisticsService, added_statistics: MagicMock) -> None:
    states = _states(service, YESTERDAY)
    service._ingest_measurements(service._extract_measurements(_stamped(TODAY), "test"), states)

    service._flush_pending(states)

    metadata = {call.args[1]["statistic_id"]: call.args[1] for call in added_statistics.call_args_list}
    assert set(metadata) == {DELIVERY, DELIVERY_EXCL_TAX, COMPENSATION, COMPENSATION_EXCL_TAX}
    assert {(meta["unit_of_measurement"], meta["unit_class"], meta["has_sum"]) for meta in metadata.values()} == {("EUR", None, True)}


async def test_first_run_stores_every_day_since_the_first_of_the_month(
    hass: HomeAssistant, service: EnergySupplyCostsStatisticsService, api: MagicMock
) -> None:
    _api_days(api, {YESTERDAY: energy_supply_costs(delivery=2000000, production=-1000000)})

    await service.process_payload(_stamped(TODAY, delivery=1000000, production=0))

    assert _requested_days(api) == [f"2025-12-{day:02d}" for day in range(1, 22)]
    rows = await _stored_rows(hass, DELIVERY, TODAY - timedelta(days=30))
    assert len(rows) == 22  # noqa: PLR2004
    assert rows[0][0] == datetime(2025, 12, 1, tzinfo=ZONNEPLAN_API_TIME_ZONE).timestamp()
    assert rows[-2:] == [(YESTERDAY.timestamp(), 0.2, 0.2), (TODAY.timestamp(), 0.1, 0.3)]
    assert (await _stored_rows(hass, COMPENSATION, YESTERDAY))[0] == (YESTERDAY.timestamp(), 0.1, 0.1)


async def test_an_overlapping_update_does_not_reset_the_sum(hass: HomeAssistant, service: EnergySupplyCostsStatisticsService, api: MagicMock) -> None:
    """The second update starts during the backfill of the first, for example while the first refresh is still busy."""
    await asyncio.gather(service.process_payload(_stamped(TODAY)), service.process_payload(_stamped(TODAY)))

    rows = await _stored_rows(hass, DELIVERY, YESTERDAY)
    assert rows == [(YESTERDAY.timestamp(), 0.0, 0.0), (TODAY.timestamp(), 12.7395811, 12.7395811)]
    assert len(api.async_get_energy_supply_costs.call_args_list) == 21  # noqa: PLR2004


async def test_the_final_costs_of_yesterday_are_stored_after_midnight(
    hass: HomeAssistant, service: EnergySupplyCostsStatisticsService, api: MagicMock, freezer: Any
) -> None:
    """
    The reason these costs are statistics: the last update of a day only arrives after midnight.

    A sensor of today has moved on to the new day by then, the refetch of yesterday corrects its statistic.
    """
    freezer.move_to(TODAY - timedelta(minutes=5))
    await service.process_payload(_stamped(YESTERDAY, "energy_supply_costs_today.json"))
    assert (await _stored_rows(hass, DELIVERY, YESTERDAY)) == [(YESTERDAY.timestamp(), 4.3255789, 4.3255789)]

    _api_days(api, {YESTERDAY: energy_supply_costs()})
    freezer.move_to(TODAY + timedelta(minutes=25))
    await service.process_payload(_stamped(TODAY, delivery=100000))

    assert (await _stored_rows(hass, DELIVERY, YESTERDAY)) == [(YESTERDAY.timestamp(), 12.7395811, 12.7395811), (TODAY.timestamp(), 0.01, 12.7495811)]


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_sensors_show_the_running_costs_of_today(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    await refresh_coordinators(hass, setup_integration)

    def state(key: str) -> float:
        return float(hass.states.get(entity_id_for(hass, "sensor", f"{ADDRESS_UUID}_{key}")).state)

    # The API reports production as negative costs, the sensors show it positive like the month/year sensors.
    assert state("delivery_costs_today") == pytest.approx(12.7395811)
    assert state("delivery_costs_excl_tax_today") == pytest.approx(10.921118)
    assert state("production_costs_today") == pytest.approx(0.1602046)
    assert state("production_costs_excl_tax_today") == pytest.approx(0.1398086)
    assert state("net_electricity_costs_today") == pytest.approx(12.5793765)
    assert state("net_electricity_costs_excl_tax_today") == pytest.approx(10.7813094)
    # Electricity 12.5793765 plus gas 7.4628791: no flex or handling costs on this day.
    assert state("total_costs_today") == pytest.approx(20.0422556)


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_flex_costs_sensors_only_exist_for_the_assets_of_the_connection(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    connections: dict[str, dict[str, Any]],
) -> None:
    payload = energy_supply_costs()
    for asset, amount in (("pv_system", 1000000), ("home_battery", -2000000), ("charge_point", 3000000)):
        payload["asset_costs"][asset]["aggregate"]["flex_costs"]["amount"] = amount
    # Registered first, so it wins over the default response of mock_api.
    aioclient_mock.get(ENERGY_SUPPLY_COSTS_URL, json={"data": payload})
    mock_api(aioclient_mock, connections, NOW)
    config_entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    await refresh_coordinators(hass, config_entry)

    def state(key: str) -> float:
        return float(hass.states.get(entity_id_for(hass, "sensor", f"{ADDRESS_UUID}_{key}")).state)

    # The default connection has a battery and a charge point, but no solar panels.
    assert state("battery_flex_costs_today") == pytest.approx(-0.2)
    assert state("charge_point_flex_costs_today") == pytest.approx(0.3)
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{ADDRESS_UUID}_pv_flex_costs_today") is None


async def test_total_costs_and_statistics_are_there_by_default(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    # Like the next regular update: after the statistics of the first one are committed.
    await async_wait_recording_done(hass)
    await refresh_coordinators(hass, setup_integration)

    assert setup_integration.runtime_data.coordinators[CONNECTION_UUID].energy_supply_costs.data is not None
    assert float(hass.states.get(entity_id_for(hass, "sensor", f"{ADDRESS_UUID}_total_costs_today")).state) == pytest.approx(20.0422556)
    assert (await _stored_rows(hass, DELIVERY, YESTERDAY))[-1] == (TODAY.timestamp(), 12.7395811, pytest.approx(12.7395811 * 22))


async def test_costs_are_not_fetched_while_the_sensors_are_disabled(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    connections: dict[str, dict[str, Any]],
) -> None:
    """By design: only endpoints with an enabled sensor are called, which also keeps the statistics empty."""
    er.async_get(hass).async_get_or_create("sensor", DOMAIN, f"{ADDRESS_UUID}_total_costs_today", disabled_by=er.RegistryEntryDisabler.USER)
    mock_api(aioclient_mock, connections, NOW)
    config_entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    assert config_entry.runtime_data.coordinators[CONNECTION_UUID].energy_supply_costs.data is None
    assert not any(ENERGY_SUPPLY_COSTS_URL.match(str(url)) for _, url, _, _ in aioclient_mock.mock_calls)
    assert await _stored_rows(hass, DELIVERY, YESTERDAY) == []


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_an_address_with_two_electricity_connections_fetches_its_costs_once(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    connections: dict[str, dict[str, Any]],
) -> None:
    connections["second-connection"] = {"electricity": copy.deepcopy(connections[CONNECTION_UUID]["electricity"])}
    mock_api(aioclient_mock, connections, NOW)
    config_entry.add_to_hass(hass)

    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    coordinators = config_entry.runtime_data.coordinators
    assert [uuid for uuid, connection in coordinators.items() if connection.energy_supply_costs] == [CONNECTION_UUID]
    assert entity_id_for(hass, "sensor", f"{ADDRESS_UUID}_delivery_costs_today") == "sensor.zonneplan_delivery_costs_today"


async def test_no_costs_without_an_organization(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    connections: dict[str, dict[str, Any]],
) -> None:
    accounts = accounts_from_connections(connections)
    del accounts["address_groups"][0]["organization_uuid"]
    mock_api(aioclient_mock, connections, NOW, accounts)
    config_entry.add_to_hass(hass)

    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    assert config_entry.runtime_data.coordinators[CONNECTION_UUID].energy_supply_costs is None
    assert not any(ENERGY_SUPPLY_COSTS_URL.match(str(url)) for _, url, _, _ in aioclient_mock.mock_calls)


@pytest.mark.usefixtures("setup_integration")
async def test_fetch_statistics_action_stores_the_costs(hass: HomeAssistant) -> None:
    # The setup already stored every day since the first of the month; the action continues from the sum before its start date.
    await async_wait_recording_done(hass)

    await hass.services.async_call(DOMAIN, "fetch_statistics", {"endpoint": "energy_supply_costs", "start_date": "2025-12-21"}, blocking=True)
    await hass.async_block_till_done()

    assert await _stored_rows(hass, DELIVERY, YESTERDAY) == [
        (YESTERDAY.timestamp(), 12.7395811, pytest.approx(12.7395811 * 21)),
        (TODAY.timestamp(), 12.7395811, pytest.approx(12.7395811 * 22)),
    ]
    assert (await _stored_rows(hass, COMPENSATION, YESTERDAY))[-1] == (TODAY.timestamp(), 0.1602046, pytest.approx(0.1602046 * 22))
