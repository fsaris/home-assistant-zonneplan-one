"""Fixtures for the Zonneplan tests."""

import logging
from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, PropertyMock, patch

import aiohttp
import habluetooth.util
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.zonneplan_one.const import DOMAIN
from custom_components.zonneplan_one.zonneplan_api import api as zonneplan_api_module

from .common import connections_from_fixture, mock_api

# Just after the last measurement in the default fixture. The integration judges gas meters and
# contract end dates relative to now, so the clock has to match the captured data.
NOW = datetime(2025, 12, 22, 18, 0, tzinfo=UTC)
DEFAULT_FIXTURE = "connections_battery_charge_point_control.json"

# The pytest-homeassistant-custom-component plugin logs every SQL statement. The recorder thread logs
# outside pytest's per-test capture, so with xdist that output floods the CI log.
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
logging.getLogger("homeassistant.components.recorder").setLevel(logging.INFO)

# habluetooth 10 removed util.recover_adapter, but the autouse mock_bluetooth_adapters fixture of
# pytest-homeassistant-custom-component 0.13.375 still patches it, and patch() fails on a missing
# attribute. Provide a placeholder so the patch succeeds; this integration does not use Bluetooth.
# Remove once the plugin no longer patches habluetooth.util.recover_adapter.
if not hasattr(habluetooth.util, "recover_adapter"):
    habluetooth.util.recover_adapter = None


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(request: pytest.FixtureRequest) -> None:
    """
    Let Home Assistant load the integration from custom_components, in tests that use `hass`.

    The integration depends on recorder, which has to start before the `hass` fixture.
    The frozen clock and the login guard start before it as well: fixtures stop in reverse order,
    and a refresh still running while `hass` stops would otherwise see the real date, take the
    test token for expired and refresh it with a real request.
    """
    if "hass" in request.fixturenames:
        request.getfixturevalue("frozen_time")
        request.getfixturevalue("no_real_login_requests")
        request.getfixturevalue("recorder_mock")
        request.getfixturevalue("enable_custom_integrations")


class _AiohttpWithoutSessions:
    """Stands in for `aiohttp` in the login API module: everything works except opening a session."""

    def __init__(self) -> None:
        self.ClientSession = MagicMock(side_effect=AssertionError("Real request to the Zonneplan login API: mock it"))

    def __getattr__(self, name: str) -> Any:
        return getattr(aiohttp, name)


@pytest.fixture(autouse=True)
def no_real_login_requests() -> Generator[None]:
    """
    Fail a test that makes a real login or token request.

    The login requests use their own aiohttp session, which `aioclient_mock` doesn't intercept.
    Only the name `aiohttp` in that module is replaced, so Home Assistant's own sessions are unaffected,
    and tests of the login requests patch `ClientSession` on top of this.
    """
    guard = _AiohttpWithoutSessions()
    with patch.object(zonneplan_api_module, "aiohttp", guard):
        yield
    assert not guard.ClientSession.called, "A test made a real request to the Zonneplan login API, for example a token refresh"


@pytest.fixture
def entity_registry_enabled_by_default() -> Generator[None]:
    """Enable the sensors that are disabled by default, so their state can be checked."""
    with patch("homeassistant.helpers.entity.Entity.entity_registry_enabled_default", new_callable=PropertyMock, return_value=True):
        yield


@pytest.fixture(autouse=True)
def frozen_time(freezer: Any) -> None:
    freezer.move_to(NOW)


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=DOMAIN,
        title="user@example.com",
        data={
            "auth_implementation": DOMAIN,
            "email": "user@example.com",
            "token": {
                "access_token": "test-access-token",
                "refresh_token": "test-refresh-token",
                "token_type": "Bearer",
                # Valid for a day, so that tests moving the clock by hours don't refresh the token.
                "expires_at": NOW.timestamp() + 24 * 3600,
            },
        },
    )


@pytest.fixture
def connections() -> dict[str, dict[str, Any]]:
    return connections_from_fixture(DEFAULT_FIXTURE)


@pytest.fixture
async def setup_integration(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    connections: dict[str, dict[str, Any]],
) -> MockConfigEntry:
    """Set up the integration against the captured responses of `connections`."""
    mock_api(aioclient_mock, connections, NOW)
    config_entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    return config_entry
