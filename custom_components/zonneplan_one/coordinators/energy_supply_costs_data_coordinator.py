import logging
from datetime import datetime, timedelta
from http import HTTPStatus

import homeassistant.util.dt as dt_util
from aiohttp.client_exceptions import ClientResponseError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer

from ..api import AsyncConfigEntryAuth
from ..const import DOMAIN, ZONNEPLAN_API_TIME_ZONE
from ..zonneplan_api.types import ZonneplanContract
from .zonneplan_data_update_coordinator import ZonneplanDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


class EnergySupplyCostsDataUpdateCoordinator(ZonneplanDataUpdateCoordinator):
    """Zonneplan energy supply costs of an address, from the start of the month until today."""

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
        organization_uuid: str,
        address_id: str,
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=1),
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=60, immediate=False),
        )

        self.api: AsyncConfigEntryAuth = api
        self.address_uuid = address_uuid
        self.connection_uuid = connection_uuid
        self.contract = contract
        self.organization_uuid = organization_uuid
        self.address_id = address_id

    async def _async_update_data(self) -> dict:
        """Fetch the costs of this month so far."""
        today = dt_util.now(ZONNEPLAN_API_TIME_ZONE).date()
        start_of_month = today.replace(day=1)

        try:
            costs = await self.api.async_get_energy_supply_costs(self.organization_uuid, self.address_id, start_of_month, today)

        except ClientResponseError as e:
            if e.status == HTTPStatus.UNAUTHORIZED:
                raise ConfigEntryAuthFailed from e
            raise
        else:
            _LOGGER.debug("Energy supply costs: %s", costs)

            if not costs:
                return self.data

            start = datetime(start_of_month.year, start_of_month.month, 1, tzinfo=ZONNEPLAN_API_TIME_ZONE)
            return {**costs, "period": {"start": start.isoformat(), "end_date": today.isoformat()}}
