import logging
from datetime import UTC, datetime, time, timedelta
from http import HTTPStatus

import homeassistant.util.dt as dt_util
from aiohttp.client_exceptions import ClientResponseError
from astral import Observer
from astral.sun import elevation
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_track_point_in_utc_time

from ..api import AsyncConfigEntryAuth
from ..const import (
    DOMAIN,
    RETURN_BONUS_FACTOR,
    VAT_FACTOR,
    ZONNEPLAN_API_TIME_ZONE,
    ZONNEPLAN_RETURN_MARKUP_EUR,
)
from ..zonneplan_api.types import ZonneplanContract
from .zonneplan_data_update_coordinator import ZonneplanDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


def get_price_per_hour_by_date(prices: list[dict]) -> dict:
    price_by_hour = {}
    for price_info in prices:
        price_by_hour[price_info["start_date"].strftime("%Y-%m-%d %H")] = price_info
    return price_by_hour


def get_price_per_quarter_hour(price_series: list[dict]) -> dict:
    price_by_quarter_hour = {}
    for price_data in price_series:
        dt = price_data["start_date"]
        quarter_dt = dt.replace(minute=(dt.minute // 15) * 15, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M")
        price_by_quarter_hour[quarter_dt] = price_data
    return price_by_quarter_hour


def get_price_series_from_chart_data(data: dict) -> list[dict]:
    prices = data.get("chart", {}).get("series", {}).get("prices", [])
    date_fields = ["start_date", "end_date"]

    return [
        {
            **price_data,
            **{field: dt_util.parse_datetime(price_data[field]).astimezone(ZONNEPLAN_API_TIME_ZONE) for field in date_fields if price_data.get(field)},
        }
        for price_data in prices
    ]


def filter_and_sort_day(data: list[dict], days_from_today: int) -> list[dict]:
    day = dt_util.now(ZONNEPLAN_API_TIME_ZONE).date() + timedelta(days=days_from_today)

    days_items = [item for item in data if item["start_date"].date() == day]

    return sorted(days_items, key=lambda item: item["price_tax_included"]["amount"])


def covers_tomorrow(price_series: list[dict]) -> bool:
    """
    Return whether the prices run until the end of tomorrow.

    Compares the end of the last price with the end of tomorrow, instead of counting prices,
    because a day with a daylight saving time change has 23 or 25 hours.
    """
    end_dates = [item["end_date"] for item in price_series if item.get("end_date")]
    if not end_dates:
        return False

    today = dt_util.now(ZONNEPLAN_API_TIME_ZONE).date()
    end_of_tomorrow = datetime.combine(today + timedelta(days=2), time.min, ZONNEPLAN_API_TIME_ZONE)

    return max(end_dates) >= end_of_tomorrow


def update_day_dependent_prices(price_data: dict) -> None:
    """Update the values that depend on which day it is, so they also change at midnight between two API calls."""
    tomorrow_available = []
    for series_key, suffix in (("price_per_hour", "hour"), ("price_per_quarter_hour", "quarter_hour")):
        price_series = price_data.get(series_key)
        if price_series is None:
            continue
        price_data[f"todays_prices_per_{suffix}_ordered"] = filter_and_sort_day(price_series, 0)
        price_data[f"tomorrows_prices_per_{suffix}_ordered"] = filter_and_sort_day(price_series, 1)
        tomorrow_available.append(covers_tomorrow(price_series))

    price_data["tomorrow_prices_available"] = bool(tomorrow_available) and all(tomorrow_available)


# KNMI De Bilt reference location; astronomical sunrise/sunset approximation.
_SUNRISE_ELEVATION = -0.833
_BONUS_CHANGE_YEAR = 2027
_MINIMUM_END_YEAR = 2030
_DE_BILT = Observer(latitude=52.10, longitude=5.18)


def _daylight_at_de_bilt(start_date: datetime) -> bool:
    """Approximate whether the sun is up during any part of the delivery quarter."""
    moments = (start_date, start_date + timedelta(minutes=15))
    return any(elevation(_DE_BILT, moment, with_refraction=False) >= _SUNRISE_ELEVATION for moment in moments)


def enrich_quarter_hourly_market_prices(price_series: list[dict]) -> list[dict]:
    """Add estimated VAT-exclusive EPEX and feed-in prices to each quarter."""
    prices = []
    for price_data in price_series:
        amount = (price_data.get("price_tax_excluded") or {}).get("amount")
        epex_price = return_price = return_price_base = None
        bonus_active = False
        if amount is not None:
            start_date = price_data["start_date"]
            year = start_date.year
            # The API's tax-excluded amount excludes energy tax, but includes VAT.
            eligible_price = amount * 0.0000001 / VAT_FACTOR
            epex_price = (amount * 0.0000001 - ZONNEPLAN_RETURN_MARKUP_EUR) / VAT_FACTOR
            daylight = _daylight_at_de_bilt(start_date)
            # Before 2027 the surcharge is refunded even without the bonus.
            return_price_base = eligible_price if year < _BONUS_CHANGE_YEAR else epex_price
            bonus_active = daylight and eligible_price > 0
            return_price = eligible_price if daylight else return_price_base
            if bonus_active:
                return_price *= RETURN_BONUS_FACTOR
            # The statutory floor (50% of the VAT- and energy-tax-exclusive purchase
            # tariff) is applied per quarter. Quarters with a negative market price
            # keep a negative compensation, so the floor does not apply to them.
            if _BONUS_CHANGE_YEAR <= year < _MINIMUM_END_YEAR and epex_price >= 0:
                minimum = eligible_price * 0.5
                return_price_base = max(return_price_base, minimum)
                return_price = max(return_price, minimum)
        prices.append(
            {
                **price_data,
                "epex_price": epex_price,
                "return_price": return_price,
                "return_price_base": return_price_base,
                "bonus_active": bonus_active,
            }
        )
    return prices


def prepare_legacy_prices(price_series: list[dict]) -> list[dict]:
    prices = []
    for price_data in price_series:
        start_date = price_data["start_date"]
        price = price_data["price_tax_included"]["amount"]
        price_excl_tax = price_data["price_tax_excluded"]["amount"]

        price_info = {
            "start_date": start_date,
            "datetime": start_date.astimezone(UTC).isoformat(),
            "electricity_price": price,
            "electricity_price_excl_tax": price_excl_tax,
        }
        sustainability_score = (price_data.get("sustainability_score") or {}).get("permille", 0)
        tariff_group = price_data.get("tariff_group", "")
        price_info["sustainability_score"] = sustainability_score
        price_info["tariff_group"] = tariff_group

        prices.append(price_info)

    return prices


class ElectricityPricesDataUpdateCoordinator(ZonneplanDataUpdateCoordinator):
    """Zonneplan summary data update coordinator."""

    hass: HomeAssistant
    api: AsyncConfigEntryAuth
    contract: ZonneplanContract
    address_uuid: str

    def __init__(
        self,
        hass: HomeAssistant,
        api: AsyncConfigEntryAuth,
        address_uuid: str,
        connection_uuid: str,
        contract: ZonneplanContract,
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=15),
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=60, immediate=False),
        )

        self.api: AsyncConfigEntryAuth = api
        self.address_uuid = address_uuid
        self.connection_uuid = connection_uuid
        self.contract = contract

        self._unsub_quarter_hour_update = None

    async def _async_update_data(self) -> dict:
        """Fetch the latest status."""
        try:
            price_data = self.data or {}

            hourly = await self.api.async_get_consumer_prices(self.connection_uuid, "electricity-hourly") or price_data.get("hourly")
            quarter_hourly = await self.api.async_get_consumer_prices(self.connection_uuid, "electricity-quarter-hourly") or price_data.get("quarter_hourly")

            if hourly:
                price_data["hourly"] = hourly
                price_series = get_price_series_from_chart_data(hourly)
                legacy_hourly_electricity_prices = prepare_legacy_prices(price_series)
                price_data["legacy_price_per_hour"] = legacy_hourly_electricity_prices
                price_data["price_per_date_and_hour"] = get_price_per_hour_by_date(legacy_hourly_electricity_prices)
                price_data["price_per_hour"] = price_series
            if quarter_hourly:
                price_data["quarter_hourly"] = quarter_hourly
                price_series = enrich_quarter_hourly_market_prices(get_price_series_from_chart_data(quarter_hourly))
                price_data["price_per_date_and_quarter_hour"] = get_price_per_quarter_hour(price_series)
                price_data["price_per_quarter_hour"] = price_series

            update_day_dependent_prices(price_data)

            if not self._unsub_quarter_hour_update:
                self._schedule_quarter_hourly_listener_update()

        except ClientResponseError as e:
            if e.status == HTTPStatus.UNAUTHORIZED:
                raise ConfigEntryAuthFailed from e
            raise
        else:
            _LOGGER.debug("Electricity price data: %s", price_data)

            return price_data

    async def async_shutdown(self) -> None:
        """Cancel any scheduled call, and ignore new runs."""
        await super().async_shutdown()
        if self._unsub_quarter_hour_update:
            self._unsub_quarter_hour_update()
            self._unsub_quarter_hour_update = None

    def _schedule_quarter_hourly_listener_update(self) -> None:
        """Schedule quarter hourly sensor (listeners) update."""
        if self._unsub_quarter_hour_update:
            self._unsub_quarter_hour_update()

        now = dt_util.utcnow()
        next_hour = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0) + timedelta(minutes=15)

        @callback
        def _handle(_: datetime) -> None:
            _LOGGER.debug("Next hour: refresh sensor data")

            if self.data:
                update_day_dependent_prices(self.data)
            self.async_update_listeners()
            self._schedule_quarter_hourly_listener_update()

        self._unsub_quarter_hour_update = async_track_point_in_utc_time(self.hass, _handle, next_hour)
