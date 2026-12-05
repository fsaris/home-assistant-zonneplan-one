from __future__ import annotations

import re
from dataclasses import fields
from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .coordinators.account_data_coordinator import ZonneplanConfigEntry

TO_REDACT = [
    "address",
    "chat",
    "coordinate",
    "coordinates",
    "ean",
    "electricity_meter_identifier",
    "external_contract_id",
    "gas_meter_identifier",
    "identifier",
    "lat",
    "latitude",
    "lng",
    "lon",
    "longitude",
    "organization",
    "serial_number",
    "sgn_serial_number",
    "user_account",
]


# The address scoped endpoints have the organization and address in their path.
_ADDRESS_PATH = re.compile(r"organizations/[^/]+/addresses/[^/]+/")


def _redact_paths(responses: dict[str, Any]) -> dict[str, Any]:
    return {_ADDRESS_PATH.sub("organizations/**REDACTED**/addresses/**REDACTED**/", path): response for path, response in responses.items()}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: ZonneplanConfigEntry,
) -> dict[str, dict[Any, Any]]:
    coordinator_data = {}

    for uuid, connection in entry.runtime_data.coordinators.items():
        coordinator_data[uuid] = {}

        for field in fields(connection):
            key = field.name
            coordinator = getattr(connection, field.name)

            if coordinator:
                coordinator_data[uuid][key] = coordinator.data

    return {
        "account_data": async_redact_data(entry.runtime_data.data, TO_REDACT),
        "last_api_responses": async_redact_data(_redact_paths(entry.runtime_data.api.diagnostics), TO_REDACT),
        "coordinator_data": async_redact_data(coordinator_data, TO_REDACT),
    }
