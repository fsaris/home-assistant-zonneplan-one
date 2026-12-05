"""Unit tests for the derived EPEX and return prices of the electricity prices coordinator."""

from datetime import datetime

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
        # 1.21 €/kWh: EPEX (1.21 - 0.02) / 1.21, return EPEX + 0.02, bonus x1.1.
        pytest.param(SUMMER_NOON, 12_100_000, 1.19 / 1.21, (1.19 / 1.21 + 0.02) * 1.1, True, id="sun_up"),
        pytest.param(WINTER_EVENING, 12_100_000, 1.19 / 1.21, 1.19 / 1.21 + 0.02, False, id="sun_down"),
        pytest.param(SUMMER_NOON, -1_000_000, -0.12 / 1.21, -0.12 / 1.21 + 0.02, False, id="negative_price_no_bonus"),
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
    # Sun position is computed for the configured location; the test default is San Diego.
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
