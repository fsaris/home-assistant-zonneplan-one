import logging
from datetime import timedelta
from http import HTTPStatus

from aiohttp.client_exceptions import ClientResponseError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer

from ..api import AsyncConfigEntryAuth
from ..const import DOMAIN
from ..zonneplan_api.types import ZonneplanContract
from .zonneplan_data_update_coordinator import ZonneplanDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


class P1InstallationDataUpdateCoordinator(ZonneplanDataUpdateCoordinator):
    """Zonneplan P1 installation details, such as the phase information of the connection."""

    hass: HomeAssistant
    api: AsyncConfigEntryAuth
    address_uuid: str
    connection_uuid: str
    contracts: list[ZonneplanContract]

    def __init__(
        self,
        hass: HomeAssistant,
        api: AsyncConfigEntryAuth,
        address_uuid: str,
        connection_uuid: str,
        contracts: list[ZonneplanContract],
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=6),
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=60, immediate=False),
        )

        self.api: AsyncConfigEntryAuth = api
        self.address_uuid = address_uuid
        self.connection_uuid = connection_uuid
        self.contracts = contracts

    async def _async_update_data(self) -> dict:
        """Fetch the details of every P1 installation, in the order of `contracts`."""
        previous = (self.data or {}).get("contracts") or [None] * len(self.contracts)
        installations = []

        try:
            for index, contract in enumerate(self.contracts):
                installation = await self.api.async_get_p1_installation(contract["uuid"])
                # Only keep what the sensors use: the response also holds meter identifiers and the serial number.
                installations.append({"phase_information": installation.get("phase_information")} if installation else previous[index])

        except ClientResponseError as e:
            if e.status == HTTPStatus.UNAUTHORIZED:
                raise ConfigEntryAuthFailed from e
            raise

        _LOGGER.debug("P1 installation data: %s", installations)

        return {"contracts": installations}
