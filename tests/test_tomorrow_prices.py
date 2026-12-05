"""Tests for tomorrow's electricity prices: the cheapest and most expensive (quarter) hour, and whether they are known yet."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.zonneplan_one.const import ZONNEPLAN_API_TIME_ZONE
from custom_components.zonneplan_one.coordinators.electricity_prices_data_coordinator import covers_tomorrow

from .common import CONNECTION_UUID, entity_id_for, price_chart, refresh_coordinators
from .conftest import NOW

# The price charts run until the end of the day after the frozen day, so tomorrow is complete.
TOMORROW = NOW.astimezone(ZONNEPLAN_API_TIME_ZONE).date() + timedelta(days=1)
MIDNIGHT = datetime.combine(TOMORROW, datetime.min.time(), ZONNEPLAN_API_TIME_ZONE)


@pytest.fixture
async def refreshed_integration(entity_registry_enabled_by_default: None, hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:  # noqa: ARG001
    await refresh_coordinators(hass, setup_integration)


def _state(hass: HomeAssistant, platform: str, key: str) -> Any:
    state = hass.states.get(entity_id_for(hass, platform, f"{CONNECTION_UUID}_{key}"))
    assert state, f"{platform} {key} has no state"
    return state


def _prices_on(name: str, day: Any) -> list[int]:
    prices = price_chart(name, NOW)["chart"]["series"]["prices"]
    return [
        price["price_tax_included"]["amount"]
        for price in prices
        if datetime.fromisoformat(price["start_date"]).astimezone(ZONNEPLAN_API_TIME_ZONE).date() == day
    ]


@pytest.mark.usefixtures("refreshed_integration")
async def test_tomorrow_prices_are_available(hass: HomeAssistant) -> None:
    assert _state(hass, "binary_sensor", "tomorrow_prices_available").state == "on"


@pytest.mark.usefixtures("refreshed_integration")
@pytest.mark.parametrize(
    ("key", "fixture_name", "pick"),
    [
        pytest.param("cheapest_hour_tomorrow", "prices_electricity_hourly.json", min, id="cheapest_hour"),
        pytest.param("most_expensive_hour_tomorrow", "prices_electricity_hourly.json", max, id="most_expensive_hour"),
        pytest.param("cheapest_quarter_hour_tomorrow", "prices_electricity_quarter_hourly.json", min, id="cheapest_quarter_hour"),
        pytest.param("most_expensive_quarter_hour_tomorrow", "prices_electricity_quarter_hourly.json", max, id="most_expensive_quarter_hour"),
    ],
)
async def test_tomorrow_sensors_pick_from_tomorrows_prices(hass: HomeAssistant, key: str, fixture_name: str, pick: Any) -> None:
    state = _state(hass, "sensor", key)

    assert float(state.state) == pytest.approx(pick(_prices_on(fixture_name, TOMORROW)) * 0.0000001)
    assert state.attributes["details"]["start_date"].astimezone(ZONNEPLAN_API_TIME_ZONE).date() == TOMORROW


@pytest.mark.usefixtures("refreshed_integration")
async def test_at_midnight_tomorrow_becomes_today_without_an_api_call(hass: HomeAssistant, setup_integration: MockConfigEntry, freezer: Any) -> None:
    coordinator = setup_integration.runtime_data.coordinators[CONNECTION_UUID].electricity_prices
    # Stop polling, so only the quarter-hourly update can change the sensors.
    coordinator.update_interval = None
    coordinator._unschedule_refresh()
    cheapest_tomorrow = _state(hass, "sensor", "cheapest_hour_tomorrow").state

    freezer.move_to(MIDNIGHT)
    async_fire_time_changed(hass, MIDNIGHT)
    await hass.async_block_till_done()

    assert _state(hass, "sensor", "cheapest_hour_today").state == cheapest_tomorrow
    # The charts end with the day that has just become today.
    assert _state(hass, "sensor", "cheapest_hour_tomorrow").state == "unknown"
    assert _state(hass, "binary_sensor", "tomorrow_prices_available").state == "off"


def _hourly_prices(start: datetime, end: datetime) -> list[dict]:
    prices = []
    moment = start.astimezone(UTC)
    while moment < end:
        prices.append({"start_date": moment, "end_date": moment + timedelta(hours=1)})
        moment += timedelta(hours=1)
    return prices


@pytest.mark.parametrize(
    ("now", "hours_tomorrow"),
    [
        pytest.param("2026-03-28T12:00:00+01:00", 23, id="summer_time_starts"),
        pytest.param("2026-10-24T12:00:00+02:00", 25, id="summer_time_ends"),
        pytest.param("2026-11-08T12:00:00+01:00", 24, id="normal_day"),
    ],
)
def test_tomorrow_is_complete_when_the_prices_reach_its_end(freezer: Any, now: str, hours_tomorrow: int) -> None:
    freezer.move_to(now)
    today = datetime.fromisoformat(now).date()
    start_of_today = datetime.combine(today, datetime.min.time(), ZONNEPLAN_API_TIME_ZONE)
    end_of_tomorrow = datetime.combine(today + timedelta(days=2), datetime.min.time(), ZONNEPLAN_API_TIME_ZONE)
    prices = _hourly_prices(start_of_today, end_of_tomorrow)

    assert sum(price["start_date"].astimezone(ZONNEPLAN_API_TIME_ZONE).date() != today for price in prices) == hours_tomorrow
    assert covers_tomorrow(prices)
    assert not covers_tomorrow(prices[:-1])


def test_no_prices_means_tomorrow_is_not_available() -> None:
    assert not covers_tomorrow([])
