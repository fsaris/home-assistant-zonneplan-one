"""Tests for the phase information of the P1 installation, from `contracts/{uuid}/p1-installation`."""

import pytest
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .common import CONNECTION_UUID, entity_id_for, refresh_coordinators

P1_UUID = "00000000-0000-4000-8000-000000000021"


@pytest.fixture(autouse=True)
async def refreshed_integration(entity_registry_enabled_by_default: None, hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:  # noqa: ARG001
    await refresh_coordinators(hass, setup_integration)


@pytest.mark.parametrize(
    ("sensor_key", "expected", "unit"),
    [
        pytest.param("number_of_phases", "3", None, id="phases"),
        # 2500 in the API for a 3x25A connection.
        pytest.param("max_current_per_phase", "25.0", "A", id="max_current"),
    ],
)
async def test_phase_sensors(hass: HomeAssistant, sensor_key: str, expected: str, unit: str | None) -> None:
    entity_id = entity_id_for(hass, "sensor", f"{P1_UUID}_{sensor_key}")
    state = hass.states.get(entity_id)

    assert state.state == expected
    assert state.attributes.get("unit_of_measurement") == unit
    assert er.async_get(hass).async_get(entity_id).entity_category == EntityCategory.DIAGNOSTIC


async def test_only_the_phase_information_is_kept(setup_integration: MockConfigEntry) -> None:
    # The response also holds the meter identifier and serial number, which the sensors don't need.
    data = setup_integration.runtime_data.coordinators[CONNECTION_UUID].p1_installation_details.data

    assert data == {"contracts": [{"phase_information": {"number_of_phases": 3, "max_current_per_phase": 2500}}]}
