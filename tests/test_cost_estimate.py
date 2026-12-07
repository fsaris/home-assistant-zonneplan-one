"""Tests for the estimated costs per month, from `profile-fractions`."""

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.zonneplan_one.coordinators.cost_estimate_data_coordinator import parse_profile_fractions

from .common import CONNECTION_UUID, entity_id_for, load_fixture, mock_api, refresh_coordinators
from .conftest import NOW

# The fixture starts the month after NOW (December 2025), like the API does.
FRACTIONS = load_fixture("profile_fractions.json")["data"]["profile_fractions"]
PRICES = {fraction["date"][:7]: fraction["price"] for fraction in FRACTIONS}


@pytest.fixture(autouse=True)
async def refreshed_integration(entity_registry_enabled_by_default: None, hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:  # noqa: ARG001
    await refresh_coordinators(hass, setup_integration)


def _state(hass: HomeAssistant, sensor_key: str) -> Any:
    state = hass.states.get(entity_id_for(hass, "sensor", f"{CONNECTION_UUID}_{sensor_key}"))
    assert state, f"sensor {sensor_key} has no state"
    return state


@pytest.mark.parametrize(
    ("sensor_key", "expected"),
    [
        # There is no estimate for the current month itself, so it is the one of the same month next year.
        pytest.param("estimated_costs_this_month", PRICES["2026-12"], id="this_month"),
        pytest.param("estimated_costs_next_month", PRICES["2026-01"], id="next_month"),
        pytest.param("estimated_yearly_costs", sum(PRICES.values()), id="yearly"),
        # EUR x 1e7, unlike the estimates.
        pytest.param("monthly_deposit_amount", 150.0, id="monthly_advance"),
    ],
)
async def test_cost_estimate_sensors(hass: HomeAssistant, sensor_key: str, expected: float) -> None:
    state = _state(hass, sensor_key)

    assert float(state.state) == pytest.approx(expected)
    assert state.attributes["unit_of_measurement"] == "EUR"
    assert state.attributes["device_class"] == "monetary"
    assert "state_class" not in state.attributes


async def test_this_month_has_the_estimates_as_forecast(hass: HomeAssistant) -> None:
    forecast = _state(hass, "estimated_costs_this_month").attributes["forecast"]

    assert forecast[0] == {"month": "2026-01", "estimated_costs": PRICES["2026-01"]}
    assert [estimate["month"] for estimate in forecast] == list(PRICES)


async def test_without_estimates_the_sensors_are_unknown(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    setup_integration: MockConfigEntry,
    connections: dict[str, Any],
) -> None:
    connections[CONNECTION_UUID]["electricity_cost_estimate_data"] = {"profile_fractions": [], "fixed_deposit_total_amount": None}
    aioclient_mock.clear_requests()
    mock_api(aioclient_mock, connections, NOW)

    await setup_integration.runtime_data.coordinators[CONNECTION_UUID].electricity_cost_estimate.async_refresh()
    await hass.async_block_till_done()

    for sensor_key in ("estimated_costs_this_month", "estimated_costs_next_month", "estimated_yearly_costs", "monthly_deposit_amount"):
        assert _state(hass, sensor_key).state == "unknown"


def test_entries_without_a_month_or_price_are_skipped() -> None:
    parsed = parse_profile_fractions(
        {
            "profile_fractions": [
                {"date": "2026-01-01T10:00:00.000000Z", "price": 100.5},
                {"date": "2026-02-01T10:00:00.000000Z", "price": None},
                {"date": None, "price": 50},
                {"date": "garbage", "price": 50},
            ]
        }
    )

    assert parsed["estimates"] == [{"month": "2026-01", "estimated_costs": 100.5}]
    assert parsed["estimated_costs_per_month"] == {"month_01": 100.5}
    assert parsed["estimated_yearly_costs"] == pytest.approx(100.5)
