"""Tests that sensors show the values from the API responses."""

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.zonneplan_one.const import current_powerplay_scenario
from custom_components.zonneplan_one.coordinators.electricity_prices_data_coordinator import (
    enrich_quarter_hourly_market_prices,
    get_price_series_from_chart_data,
)

from .common import BATTERY_UUID, CHARGE_POINT_UUID, CONNECTION_UUID, entity_id_for, load_fixture, mock_api, price_chart, refresh_coordinators
from .conftest import NOW

CONNECTION = CONNECTION_UUID
BATTERY = BATTERY_UUID
CHARGE_POINT = CHARGE_POINT_UUID


@pytest.fixture(autouse=True)
async def refreshed_integration(entity_registry_enabled_by_default: None, hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:  # noqa: ARG001
    await refresh_coordinators(hass, setup_integration)


def _state(hass: HomeAssistant, unique_id: str) -> Any:
    state = hass.states.get(entity_id_for(hass, "sensor", unique_id))
    assert state, f"sensor {unique_id} has no state"
    return state


@pytest.mark.parametrize(
    ("unique_id", "expected"),
    [
        pytest.param(f"{CONNECTION}_usage", "2764", id="summary"),
        pytest.param(f"{CONNECTION}_electricity_total_this_year_returned", "12403.891", id="returned_this_year"),
        pytest.param(f"{BATTERY}_state_of_charge", "7.0", id="value_factor"),
        pytest.param(f"{BATTERY}_battery_state", "Operative", id="battery_text"),
        pytest.param(f"{CHARGE_POINT}_state", "Standby", id="charge_point"),
        pytest.param(f"{BATTERY}_total_earned", "3192.7127999", id="battery_total_earned"),
        pytest.param(f"{BATTERY}_average_day", "3.5792744", id="battery_average_day"),
    ],
)
async def test_sensor_values(hass: HomeAssistant, unique_id: str, expected: str) -> None:
    assert _state(hass, unique_id).state == expected


async def test_powerplay_scenario_is_the_latest_started_period(hass: HomeAssistant) -> None:
    # The last period of the fixture ends at 17:45:02, a few minutes before the frozen 18:00.
    state = _state(hass, f"{BATTERY}_powerplay_scenario")
    powerplay = load_fixture("connections_battery_charge_point_control.json")[CONNECTION]["battery_data"]["powerplay"]

    assert state.state == "grid_optimization"
    assert state.attributes["powerplay"] == powerplay


@pytest.mark.parametrize(
    ("powerplay", "expected"),
    [
        pytest.param(None, None, id="no_powerplay"),
        pytest.param([], None, id="empty"),
        pytest.param(
            [
                {"scenario": "GridOptimization", "starts_at": "2025-12-22T16:00:00.000000Z", "ends_at": "2025-12-22T17:45:00.000000Z"},
                {"scenario": "HomeOptimization", "starts_at": "2025-12-22T17:45:00.000000Z", "ends_at": "2025-12-22T18:15:00.000000Z"},
                {"scenario": "GridOptimization", "starts_at": "2025-12-22T18:15:00.000000Z", "ends_at": "2025-12-22T18:30:00.000000Z"},
            ],
            "home_optimization",
            id="period_containing_now",
        ),
        pytest.param(
            [{"scenario": "GridOptimization", "starts_at": "2025-12-22T18:15:00.000000Z", "ends_at": "2025-12-22T18:30:00.000000Z"}],
            None,
            id="only_future_periods",
        ),
    ],
)
async def test_current_powerplay_scenario(powerplay: Any, expected: str | None) -> None:
    assert current_powerplay_scenario(powerplay) == expected


def _captured_price(name: str, start: str) -> int:
    prices = load_fixture(name)["data"]["chart"]["series"]["prices"]
    return next(price["price_tax_included"]["amount"] for price in prices if price["start_date"] == start)


async def test_current_return_and_epex_prices(hass: HomeAssistant) -> None:
    chart = price_chart("prices_electricity_quarter_hourly.json", NOW)
    prices = enrich_quarter_hourly_market_prices(get_price_series_from_chart_data(chart))
    current_index = next(index for index, price in enumerate(prices) if price["start_date"] <= NOW < price["end_date"])
    current, next_quarter = prices[current_index], prices[current_index + 1]

    return_state = _state(hass, f"{CONNECTION}_current_return_price")
    epex_state = _state(hass, f"{CONNECTION}_current_epex_price")

    assert float(return_state.state) == pytest.approx(current["return_price"])
    assert return_state.attributes["bonus_active"] is current["bonus_active"]
    assert return_state.attributes["next_quarter"] == pytest.approx(next_quarter["return_price"])
    assert float(epex_state.state) == pytest.approx(current["epex_price"])
    assert epex_state.attributes["next_quarter"] == pytest.approx(next_quarter["epex_price"])


async def test_current_tariff_is_the_price_of_the_current_hour(hass: HomeAssistant) -> None:
    # The captured chart is moved to the frozen day, so its 18:00 UTC price is the current one.
    state = _state(hass, f"{CONNECTION}_current_electricity_tariff")

    assert float(state.state) == pytest.approx(_captured_price("prices_electricity_hourly.json", "2026-11-08T18:00:00+00:00") * 0.0000001)
    assert len(state.attributes["forecast"]) == len(load_fixture("prices_electricity_hourly.json")["data"]["chart"]["series"]["prices"])


@pytest.mark.parametrize(
    ("fixture_name", "expected"),
    [
        pytest.param("summary_with_usage.json", "662", id="with_usage"),
        pytest.param("summary_without_usage.json", "0", id="without_usage"),
    ],
)
async def test_usage_follows_the_summary_response(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    setup_integration: MockConfigEntry,
    connections: dict[str, Any],
    fixture_name: str,
    expected: str,
) -> None:
    connections[CONNECTION]["summary_data"] = load_fixture(fixture_name)
    aioclient_mock.clear_requests()
    mock_api(aioclient_mock, connections, NOW)

    await setup_integration.runtime_data.coordinators[CONNECTION].electricity.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, f"{CONNECTION}_usage").state == expected


@pytest.mark.parametrize(
    "measured_at",
    [
        pytest.param("2025-12-22T18:00:00.000000Z", id="iso_string"),
        pytest.param(1766426400000, id="milliseconds"),
        pytest.param(1766426400000000, id="microseconds"),
    ],
)
async def test_timestamps_are_read_in_every_format(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    setup_integration: MockConfigEntry,
    connections: dict[str, Any],
    measured_at: str | int,
) -> None:
    summary = connections[CONNECTION]["summary_data"]
    summary["usage"]["measured_at"] = measured_at
    aioclient_mock.clear_requests()
    mock_api(aioclient_mock, connections, NOW)

    await setup_integration.runtime_data.coordinators[CONNECTION].electricity.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, f"{CONNECTION}_usage_measured_at").state == "2025-12-22T18:00:00+00:00"


@pytest.mark.parametrize(
    "meta",
    [
        pytest.param({"energy_produced_sum": None}, id="null"),
        pytest.param({}, id="missing"),
    ],
)
async def test_returned_this_year_is_unknown_without_a_yearly_total(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    setup_integration: MockConfigEntry,
    connections: dict[str, Any],
    meta: dict[str, Any],
) -> None:
    unique_id = f"{CONNECTION}_electricity_total_this_year_returned"
    assert _state(hass, unique_id).attributes["last_reset"] == "2024-12-31T23:00:00+00:00"

    connections[CONNECTION]["electricity_data"]["measurement_groups"][3]["meta"] = meta
    aioclient_mock.clear_requests()
    mock_api(aioclient_mock, connections, NOW)

    await setup_integration.runtime_data.coordinators[CONNECTION].p1_electricity.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, unique_id).state == "unknown"
