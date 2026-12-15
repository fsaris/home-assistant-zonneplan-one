"""Unit tests for the derived EPEX and return prices of the electricity prices coordinator."""

from datetime import UTC, datetime

import pytest
from homeassistant.core import HomeAssistant

from custom_components.zonneplan_one.const import ZONNEPLAN_API_TIME_ZONE
from custom_components.zonneplan_one.coordinators.electricity_prices_data_coordinator import enrich_quarter_hourly_market_prices

SUMMER_NOON = datetime(2026, 6, 21, 12, 0, tzinfo=ZONNEPLAN_API_TIME_ZONE)
WINTER_EVENING = datetime(2026, 12, 22, 19, 0, tzinfo=ZONNEPLAN_API_TIME_ZONE)
UTRECHT = (52.09, 5.12)


@pytest.mark.parametrize(
    ("start_date", "amount", "expected_epex", "expected_return", "expected_bonus"),
    [
        # 1.21 €/kWh: EPEX (1.21 - 0.02) / 1.21, return EPEX + 0.02 / 1.21, bonus x1.1.
        pytest.param(SUMMER_NOON, 12_100_000, 1.19 / 1.21, (1.19 / 1.21 + 0.02 / 1.21) * 1.1, True, id="sun_up"),
        pytest.param(WINTER_EVENING, 12_100_000, 1.19 / 1.21, 1.19 / 1.21 + 0.02 / 1.21, False, id="sun_down"),
        pytest.param(SUMMER_NOON, -1_000_000, -0.12 / 1.21, -0.12 / 1.21 + 0.02 / 1.21, False, id="negative_price_no_bonus"),
    ],
)
async def test_enrich_quarter_hourly_market_prices(
    hass: HomeAssistant,
    start_date: datetime,
    amount: int,
    expected_epex: float,
    expected_return: float,
    expected_bonus: bool,  # noqa: FBT001
) -> None:
    # Daylight is computed at De Bilt, independently of HA location.
    hass.config.latitude, hass.config.longitude = UTRECHT

    enriched = enrich_quarter_hourly_market_prices(hass, [{"start_date": start_date, "price_tax_excluded": {"amount": amount}}])[0]

    assert enriched["epex_price"] == pytest.approx(expected_epex)
    assert enriched["return_price"] == pytest.approx(expected_return)
    assert enriched["bonus_active"] is expected_bonus


async def test_enrich_quarter_hourly_market_prices_without_amount(hass: HomeAssistant) -> None:
    enriched = enrich_quarter_hourly_market_prices(hass, [{"start_date": SUMMER_NOON, "price_tax_excluded": None}])[0]

    assert enriched["epex_price"] is None
    assert enriched["return_price"] is None
    assert enriched["bonus_active"] is False
    assert enriched["return_price_base"] is None


@pytest.mark.parametrize(
    ("start_date", "amount", "base", "estimated", "bonus"),
    [
        pytest.param(datetime(2026, 12, 31, 23, tzinfo=UTC), 1_410_000, 0.10, 0.10, False, id="utc-new-year"),
        pytest.param(datetime(2027, 6, 21, 12, tzinfo=UTC), 0, 0, 0, False, id="zero-no-rounding-bonus"),
        pytest.param(datetime(2027, 6, 21, 12, tzinfo=UTC), -100_000, -0.005 / 1.21, -0.005 / 1.21, False, id="negative-daylight-floor"),
        pytest.param(datetime(2027, 6, 21, 12, tzinfo=UTC), 100_000, 0.005 / 1.21, 0.011 / 1.21, True, id="negative-market-positive-sum"),
        # June solstice sunrise near 05:19 CEST in De Bilt. Use the quarter start.
        pytest.param(datetime(2027, 6, 21, 3, 15, tzinfo=UTC), 1_410_000, 0.10, 0.10, False, id="partial-sunrise"),
        pytest.param(datetime(2027, 6, 21, 3, 30, tzinfo=UTC), 1_410_000, 0.10, 0.1551 / 1.21, True, id="after-sunrise"),
        pytest.param(datetime(2026, 12, 31, 23, 45, tzinfo=ZONNEPLAN_API_TIME_ZONE), 1_410_000, 0.141 / 1.21, 0.141 / 1.21, False, id="before-transition"),
        pytest.param(datetime(2027, 1, 1, 0, 0, tzinfo=ZONNEPLAN_API_TIME_ZONE), 1_410_000, 0.10, 0.10, False, id="after-transition"),
        pytest.param(datetime(2027, 6, 21, 12, 0, tzinfo=ZONNEPLAN_API_TIME_ZONE), 1_410_000, 0.10, 0.141 / 1.21 * 1.1, True, id="daylight"),
        pytest.param(datetime(2027, 1, 1, 0, 0, tzinfo=ZONNEPLAN_API_TIME_ZONE), 200_000, 0.01 / 1.21, 0.01 / 1.21, False, id="minimum-at-zero-epex"),
        pytest.param(datetime(2027, 1, 1, 0, 0, tzinfo=ZONNEPLAN_API_TIME_ZONE), -1_000_000, -0.05 / 1.21, -0.05 / 1.21, False, id="negative-quarter"),
        pytest.param(datetime(2030, 1, 1, 0, 0, tzinfo=ZONNEPLAN_API_TIME_ZONE), 200_000, 0.0, 0.0, False, id="minimum-expired"),
    ],
)
async def test_return_tariff_transition(hass: HomeAssistant, start_date: datetime, amount: int, base: float, estimated: float, bonus: bool) -> None:  # noqa: FBT001
    # Deliberately use a distant HA location; De Bilt determines eligibility.
    hass.config.latitude, hass.config.longitude = -33.86, 151.21
    enriched = enrich_quarter_hourly_market_prices(hass, [{"start_date": start_date, "price_tax_excluded": {"amount": amount}}])[0]
    assert enriched["return_price_base"] == pytest.approx(base)
    assert enriched["return_price"] == pytest.approx(estimated)
    assert enriched["bonus_active"] is bonus
