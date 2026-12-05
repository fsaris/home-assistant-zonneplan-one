import logging
import re
from datetime import timedelta
from http import HTTPStatus
from typing import Any

from aiohttp.client_exceptions import ClientResponseError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer

from ..api import AsyncConfigEntryAuth
from ..const import DOMAIN
from ..zonneplan_api.types import ZonneplanContract
from .zonneplan_data_update_coordinator import ZonneplanDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

MONTH_RE = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


def parse_profile_fractions(data: dict[str, Any]) -> dict[str, Any]:
    """
    Add the estimated costs per month to a `profile-fractions` response.

    The response holds an estimate (`price`, in EUR) for each of the next 12 months, starting next month.
    The date of an entry is the first of its month, with the time of the request, so only the month is used.
    The estimates are also indexed by calendar month as `month_01`..`month_12`: the estimate for the current
    month is the entry for the same month next year. The keys aren't numeric, because get_data_value
    reads numeric path parts as list indexes.
    """
    estimates = []
    per_month = {}
    for fraction in data.get("profile_fractions") or []:
        month = str(fraction.get("date") or "")[:7]
        costs = fraction.get("price")
        if not MONTH_RE.fullmatch(month) or costs is None:
            _LOGGER.debug("Skip profile fraction %s", fraction)
            continue

        estimates.append({"month": month, "estimated_costs": costs})
        per_month[f"month_{month[5:]}"] = costs

    return {
        **data,
        "estimates": estimates,
        "estimated_costs_per_month": per_month,
        "estimated_yearly_costs": sum(estimate["estimated_costs"] for estimate in estimates) if estimates else None,
    }


class CostEstimateDataUpdateCoordinator(ZonneplanDataUpdateCoordinator):
    """Zonneplan estimated costs per month (the app's invoice forecast)."""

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
            update_interval=timedelta(hours=6),
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=60, immediate=False),
        )

        self.api: AsyncConfigEntryAuth = api
        self.address_uuid = address_uuid
        self.connection_uuid = connection_uuid
        self.contract = contract

    async def _async_update_data(self) -> dict:
        """Fetch the latest estimates."""
        try:
            profile_fractions = await self.api.async_get(self.connection_uuid, "/profile-fractions")

        except ClientResponseError as e:
            if e.status == HTTPStatus.UNAUTHORIZED:
                raise ConfigEntryAuthFailed from e
            raise
        else:
            _LOGGER.debug("Profile fractions: %s", profile_fractions)

            if not profile_fractions:
                return self.data

            return parse_profile_fractions(profile_fractions)
