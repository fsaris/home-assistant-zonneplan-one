import logging
from datetime import datetime, timedelta
from http import HTTPStatus

import homeassistant.util.dt as dt_util
from aiohttp.client_exceptions import ClientResponseError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer

from ..api import AsyncConfigEntryAuth
from ..const import DOMAIN
from ..zonneplan_api.types import ZonneplanContract
from .zonneplan_data_update_coordinator import ZonneplanDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

# The total and average earnings only change slowly, so they are fetched less often than the battery state.
ASSET_COSTS_CUMULATIVE_INTERVAL = timedelta(minutes=15)


class BatteryDataUpdateCoordinator(ZonneplanDataUpdateCoordinator):
    """Zonneplan battery data update coordinator."""

    hass: HomeAssistant
    api: AsyncConfigEntryAuth
    address_uuid: str
    connection_uuid: str
    contract: ZonneplanContract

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
            update_interval=timedelta(seconds=300),
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=60, immediate=False),
        )

        self.api: AsyncConfigEntryAuth = api
        self.address_uuid = address_uuid
        self.connection_uuid = connection_uuid
        self.contract = contract
        self._asset_costs_cumulative_fetched_at: datetime | None = None

    async def _async_update_data(self) -> dict:
        """Fetch the latest status."""
        try:
            battery_data = await self.api.async_get(
                self.connection_uuid,
                "/home-battery-installation/" + self.contract.get("uuid"),
            )

        except ClientResponseError as e:
            if e.status == HTTPStatus.UNAUTHORIZED:
                raise ConfigEntryAuthFailed from e
            raise
        else:
            _LOGGER.debug("Update battery data: %s", battery_data)

            data = battery_data or self.data
            if data is None:
                return data

            previous = (self.data or {}).get("asset_costs_cumulative")
            asset_costs = await self._async_get_asset_costs_cumulative()

            # A copy, so that the data of the previous update isn't changed.
            return {**data, "asset_costs_cumulative": asset_costs or previous}

    async def _async_get_asset_costs_cumulative(self) -> dict | None:
        """Fetch the total and average earnings, at most once per interval. None keeps the previous value."""
        now = dt_util.utcnow()
        if self._asset_costs_cumulative_fetched_at and now - self._asset_costs_cumulative_fetched_at < ASSET_COSTS_CUMULATIVE_INTERVAL:
            return None

        try:
            asset_costs = await self.api.async_get_battery_asset_costs_cumulative(self.contract["uuid"])
        except ClientResponseError as e:
            if e.status == HTTPStatus.UNAUTHORIZED:
                raise ConfigEntryAuthFailed from e
            # The battery state is still useful without the earnings: keep the previous earnings.
            _LOGGER.warning("Could not fetch the battery's cumulative asset costs: %s", e)
            return None

        self._asset_costs_cumulative_fetched_at = now
        _LOGGER.debug("Update battery asset costs cumulative: %s", asset_costs)

        return asset_costs

    async def async_set_reserve_discharge(self, value: int) -> None:

        response = await self.api.async_set_reserve_discharge(self.connection_uuid, self.contract["uuid"], value)

        _LOGGER.debug("enable_home_optimization response: %s", response)

        # Assure sensors/controls are updated
        self.async_update_listeners()
