"""API for Zonneplan bound to Home Assistant OAuth."""

import logging
from datetime import date
from http import HTTPStatus
from typing import Any

from aiohttp import ClientResponseError, ClientSession, RequestInfo, client
from homeassistant.helpers import config_entry_oauth2_flow
from yarl import URL

from .const import DOMAIN
from .zonneplan_api.api import ZonneplanApi
from .zonneplan_api.types import ZonneplanAccountsData

_LOGGER = logging.getLogger(__name__)


class ZonneplanApiError(Exception):
    """Exception to indicate a general API error."""


class ZonneplanRateLimitError(ClientResponseError):
    """Exception raised when the API responds with HTTP 429."""

    def __init__(self, *args: Any, retry_after: int | None = None, **kwargs: Any) -> None:
        """Initialize the rate-limit exception."""
        super().__init__(*args, **kwargs)
        self.retry_after = retry_after


def _parse_retry_after(value: str | None) -> int | None:
    """Parse Retry-After header value as seconds."""
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _shown_request_info(request_info: RequestInfo, path: str, shown_path: str) -> RequestInfo:
    if shown_path == path:
        return request_info
    url = URL("https://app-api.zonneplan.nl/" + shown_path)
    return request_info._replace(url=url, real_url=url)


class AsyncConfigEntryAuth(ZonneplanApi):
    diagnostics: dict[str, Any]

    def __init__(
        self,
        websession: ClientSession,
        oauth_session: config_entry_oauth2_flow.OAuth2Session = None,
    ) -> None:
        """Initialize Zonneplan auth."""
        super().__init__(websession)
        self._oauth_session = oauth_session

        self.diagnostics = {}
        self._etags = {}

    async def async_get_access_token(self) -> str:
        """Return a valid access token."""
        if not self._oauth_session.valid_token:
            await self._oauth_session.async_ensure_token_valid()

        return self._oauth_session.token["access_token"]

    async def async_set_locale(self, locale: str) -> None:
        """Set the locale for the API "remote" session."""
        await self.async_put("user-accounts/locale", {"locale": locale})

    async def async_get_user_accounts(self) -> ZonneplanAccountsData | None:
        return await self._async_get("user-accounts/me")

    async def async_get(self, connection_uuid: str, path: str, *, ignore_etag: bool = False) -> dict | None:
        return await self._async_get("connections/" + connection_uuid + path, ignore_etag=ignore_etag)

    async def async_get_energy_supply_costs(
        self,
        organization_uuid: str,
        address_id: str,
        start_date: date,
        end_date: date,
        *,
        ignore_etag: bool = False,
    ) -> dict | None:
        """Get energy supply costs for the given address and date range."""
        query = f"energy-supply/costs?start_date={start_date.isoformat()}&end_date={end_date.isoformat()}"
        return await self._async_get(
            f"api/organizations/{organization_uuid}/addresses/{address_id}/{query}",
            ignore_etag=ignore_etag,
            # The address id holds the postcode and house number.
            shown_path=f"api/organizations/**REDACTED**/addresses/**REDACTED**/{query}",
        )

    async def async_get_battery_chart(self, contract_uuid: str, chart: str, chart_date: date) -> dict | None:
        """Get battery chart data for the given contract and date."""
        chart_date_str = chart_date.isoformat()
        return await self._async_get(f"contracts/{contract_uuid}/home_battery_installation/charts/{chart}?date={chart_date_str}")

    async def async_get_battery_control_mode(self, contract_uuid: str, *, ignore_etag: bool = False) -> dict | None:
        """Get battery control mode."""
        return await self._async_get(f"api/contracts/{contract_uuid}/home-battery/control-mode", ignore_etag=ignore_etag)

    async def async_get_battery_home_optimization(self, contract_uuid: str, *, ignore_etag: bool = False) -> dict | None:
        """Get battery home optimization."""
        return await self._async_get(f"api/contracts/{contract_uuid}/home-battery/control-mode/home_optimization", ignore_etag=ignore_etag)

    async def async_set_reserve_discharge(self, connection_uuid: str, contract_uuid: str, value: int) -> dict:
        """Set battery reserve discharge."""
        params = {"reserved_state_of_charge_wh": value}

        _LOGGER.info("set_backup_power_reserved_state_of_charge: params %s", params)

        return await self.async_post(
            connection_uuid,
            f"/home-battery-installation/{contract_uuid}/actions/set_backup_power_reserved_state_of_charge",
            params,
        )

    async def async_get_p1_installation(self, contract_uuid: str) -> dict | None:
        """Get the details of a P1 installation, such as the phase information of the connection."""
        return await self._async_get(f"contracts/{contract_uuid}/p1-installation")

    async def async_get_consumer_prices(self, chart_name: str, contract_uuid: str) -> dict | None:
        # The URL is the same for every contract, so keep a separate ETag per contract.
        # A shared ETag makes the second contract get a 304 for data it never received.
        return await self._async_get(f"api/consumer-prices/charts/{chart_name}", etag_key=contract_uuid)

    async def _async_get(self, path: str, *, ignore_etag: bool = False, etag_key: str | None = None, shown_path: str | None = None) -> dict | None:
        """GET a path. `shown_path` replaces the path in logs, diagnostics and errors, for paths with personal data."""
        shown_path = shown_path or path
        _LOGGER.info("fetch: %s", shown_path)

        headers = dict(self._request_headers)
        url = "https://app-api.zonneplan.nl/" + path
        etag_cache_key = url if etag_key is None else f"{url}#{etag_key}"

        if not ignore_etag and self._etags.get(etag_cache_key):
            headers["If-None-Match"] = self._etags[etag_cache_key]

        _LOGGER.debug("ZonneplanAPI request header: %s", headers)
        response = await self._oauth_session.async_request(
            "GET",
            url,
            headers=headers,
        )

        _LOGGER.debug("ZonneplanAPI response header: %s", response.headers)

        ratelimit_remaining = response.headers.get("x-ratelimit-remaining")
        if ratelimit_remaining is not None:
            _LOGGER.info("ZonneplanAPI response status: %s (ratelimit-remaining=%s) for %s", response.status, ratelimit_remaining, shown_path)

            if int(ratelimit_remaining) == 0:
                _LOGGER.warning(
                    "ZonneplanAPI ratelimit, retry in: %s seconds",
                    _parse_retry_after(response.headers.get("Retry-After")),
                )

        else:
            _LOGGER.info("ZonneplanAPI response status: %s for %s", response.status, shown_path)

        if response.status == HTTPStatus.NOT_MODIFIED:
            return None

        if response.status == HTTPStatus.TOO_MANY_REQUESTS:
            raise ZonneplanRateLimitError(
                request_info=_shown_request_info(response.request_info, path, shown_path),
                history=response.history,
                status=response.status,
                message="Rate limit exceeded",
                headers=response.headers,
                retry_after=_parse_retry_after(response.headers.get("Retry-After")),
            )

        try:
            response.raise_for_status()
        except ClientResponseError as err:
            # The message of the error, which ends up in the log, holds the url.
            err.request_info = _shown_request_info(err.request_info, path, shown_path)
            raise

        response_json = await response.json()

        _LOGGER.debug("ZonneplanAPI response body: %s", response_json)

        self.diagnostics[shown_path] = response_json

        self._etags[etag_cache_key] = response.headers.get("ETag")

        return response_json["data"]

    async def async_post(self, connection_uuid: str, path: str, params: dict | None = None) -> dict:
        if params is None:
            params = {}
        _LOGGER.info("POST: %s?%s", path, params)

        response = await self._oauth_session.async_request(
            "POST",
            "https://app-api.zonneplan.nl/connections/" + connection_uuid + path,
            json=params,
            headers=dict(self._request_headers),
        )

        return await self._process_response(response)

    async def async_put(self, path: str, params: dict | None = None) -> dict:
        if params is None:
            params = {}
        _LOGGER.info("PUT: %s?%s", path, params)

        response = await self._oauth_session.async_request(
            "PUT",
            "https://app-api.zonneplan.nl/" + path,
            json=params,
            headers=dict(self._request_headers),
        )

        return await self._process_response(response)

    async def _process_response(self, response: client.ClientResponse) -> dict:

        _LOGGER.debug("ZonneplanAPI response header: %s", response.headers)
        _LOGGER.debug("ZonneplanAPI response status: %s", response.status)

        if response.status == HTTPStatus.TOO_MANY_REQUESTS:
            raise ZonneplanRateLimitError(
                request_info=response.request_info,
                history=response.history,
                status=response.status,
                message="Rate limit exceeded",
                headers=response.headers,
                retry_after=_parse_retry_after(response.headers.get("Retry-After")),
            )

        if response.status >= HTTPStatus.BAD_REQUEST:
            _LOGGER.error("ZonneplanAPI error response for %s %s: %s", response.request_info.method, response.request_info.url, await response.text())

        response.raise_for_status()

        # 204 No Content successful response
        if response.status == HTTPStatus.NO_CONTENT:
            return {"ok": True}

        response_json = await response.json()

        _LOGGER.debug("ZonneplanAPI response body: %s", response_json)

        return response_json


class ZonneplanOAuth2Implementation(config_entry_oauth2_flow.AbstractOAuth2Implementation):
    def __init__(self, api: ZonneplanApi) -> None:
        self._api = api

    @property
    def name(self) -> str:
        """Name of the implementation."""
        return "Zonneplan"

    @property
    def domain(self) -> str:
        """Domain that is providing the implementation."""
        return DOMAIN

    async def async_request_otp(self, email: str, source_name: str) -> tuple[str, str] | None:
        """Start the auth challenge. Returns (auth_session, code_verifier)."""
        return await self._api.async_request_otp(email, source_name)

    async def async_resolve_external_data(self, external_data: Any) -> dict:
        """
        Not used.

        Token resolution happens via ZonneplanApi.async_submit_otp
        in the config flow, not via the external callback.
        """
        msg = "ZonneplanOAuth2Implementation uses email + OTP, not a redirect flow"
        raise NotImplementedError(msg)

    async def async_submit_otp(self, auth_session: str, otp: str, code_verifier: str) -> dict | None:
        """Submit the emailed OTP and resolve it to tokens."""
        return await self._api.async_submit_otp(auth_session, otp, code_verifier)

    async def _async_refresh_token(self, token: dict) -> dict:
        """Refresh a token."""
        new_token = await self._api.async_refresh_token(token)

        if not new_token:
            msg = "Could not get new token"
            raise ZonneplanApiError(msg)

        return new_token

    async def async_generate_authorize_url(self, flow_id: str) -> str:  # noqa: ARG002
        """Generate a url for the user to authorize."""
        return ""
