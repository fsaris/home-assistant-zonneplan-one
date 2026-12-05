"""Tests for the costs of this month, from `energy-supply/costs`."""

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.zonneplan_one.const import DOMAIN

from .common import ADDRESS_ID, CONNECTION_UUID, ORGANIZATION_UUID, accounts_from_connections, entity_id_for, mock_api, refresh_coordinators
from .conftest import NOW


@pytest.fixture
async def refreshed_integration(entity_registry_enabled_by_default: None, hass: HomeAssistant, setup_integration: MockConfigEntry) -> MockConfigEntry:  # noqa: ARG001
    await refresh_coordinators(hass, setup_integration)
    return setup_integration


def _state(hass: HomeAssistant, sensor_key: str) -> Any:
    state = hass.states.get(entity_id_for(hass, "sensor", f"{CONNECTION_UUID}_{sensor_key}"))
    assert state, f"sensor {sensor_key} has no state"
    return state


@pytest.mark.usefixtures("refreshed_integration")
@pytest.mark.parametrize(
    ("sensor_key", "expected"),
    [
        pytest.param("energy_costs_this_month", 97.0, id="total"),
        pytest.param("home_battery_flex_costs_this_month", -5.0, id="home_battery"),
        pytest.param("charge_point_flex_costs_this_month", 2.0, id="charge_point"),
    ],
)
async def test_cost_sensors(hass: HomeAssistant, sensor_key: str, expected: float) -> None:
    state = _state(hass, sensor_key)

    assert float(state.state) == pytest.approx(expected)
    assert state.attributes["unit_of_measurement"] == "EUR"
    assert state.attributes["state_class"] == "total"


@pytest.mark.usefixtures("refreshed_integration")
async def test_costs_reset_at_the_start_of_the_month_in_the_api_time_zone(hass: HomeAssistant) -> None:
    entity_id = entity_id_for(hass, "sensor", f"{CONNECTION_UUID}_energy_costs_this_month")
    entity = hass.data["sensor"].get_entity(entity_id)

    assert entity.last_reset.isoformat() == "2025-12-01T00:00:00+01:00"


@pytest.mark.usefixtures("refreshed_integration")
async def test_flex_costs_only_for_assets_of_the_connection(hass: HomeAssistant) -> None:
    # The default connection has a home battery and a charge point, but no solar panels.
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{CONNECTION_UUID}_pv_flex_costs_this_month") is None


async def test_costs_are_requested_from_the_start_of_the_month_until_today(aioclient_mock: AiohttpClientMocker, refreshed_integration: MockConfigEntry) -> None:
    urls = [str(url) for _, url, _, _ in aioclient_mock.mock_calls if "energy-supply/costs" in str(url)]

    assert urls
    assert all(
        url.endswith(f"/api/organizations/{ORGANIZATION_UUID}/addresses/{ADDRESS_ID}/energy-supply/costs?start_date=2025-12-01&end_date=2025-12-22")
        for url in urls
    )
    # The address id holds the postcode, so the diagnostics must not show it.
    assert not [key for key in refreshed_integration.runtime_data.api.diagnostics if ADDRESS_ID in key]


async def test_no_costs_without_an_organization_and_address(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    connections: dict[str, Any],
) -> None:
    accounts = accounts_from_connections(connections)
    del accounts["address_groups"][0]["organization_uuid"]
    mock_api(aioclient_mock, connections, NOW, accounts=accounts)
    config_entry.add_to_hass(hass)

    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    assert config_entry.runtime_data.coordinators[CONNECTION_UUID].energy_supply_costs is None
