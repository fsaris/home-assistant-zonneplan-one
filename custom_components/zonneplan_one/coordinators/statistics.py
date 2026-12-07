import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any

import homeassistant.util.dt as dt_util
from aiohttp.client_exceptions import ClientResponseError
from homeassistant.components import persistent_notification
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    StatisticsRow,
    async_add_external_statistics,
    get_last_statistics,
    statistics_during_period,
)
from homeassistant.const import UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_conversion import EnergyConverter, VolumeConverter

from ..api import AsyncConfigEntryAuth, ZonneplanApiError, ZonneplanRateLimitError
from ..const import DOMAIN, ZONNEPLAN_API_TIME_ZONE

_LOGGER = logging.getLogger(__name__)

_BACKFILL_MAX_RETRIES = 3
# Gas hours reach the API up to a few hours late, and data from the grid operator (P4) can fill in
# or correct hours days later. So once a day, the last days are recalculated from the API.
_SETTLE_DAYS = 3
_SETTLE_TIME = time(hour=12)
# How far back a recalculation looks for the statistic to continue from. A gap after that
# statistic is filled as well, so this also limits the number of days fetched at once.
_RECALCULATE_LOOKBACK = timedelta(days=7)


@dataclass(frozen=True)
class StatisticChannelConfig:
    key: str
    statistic_id: str
    name: str
    date_key: str
    value_key: str | None
    value_factor: float
    unit_class: str | None
    unit_of_measurement: str


@dataclass
class StatisticChannelState:
    config: StatisticChannelConfig
    last_time: datetime
    total_sum: float
    last_state_value: float | None
    pending: list[StatisticData] = field(default_factory=list)


class InvalidStatsError(Exception):
    """Exception when construction stats fails."""


class BaseZonneplanStatisticsService(ABC):
    """Base class for statistics services, providing common utilities."""

    hass: HomeAssistant
    channel_configs: tuple[StatisticChannelConfig, ...]

    def __init__(
        self,
        hass: HomeAssistant,
    ) -> None:
        self.hass = hass
        self._refetched_statistics_yesterday: datetime | None = None
        self._settled_on: datetime | None = None
        # Day up to which history was already fetched. Days without hourly measurements
        # do not move the last statistic forward, so without this every run would fetch
        # the same empty days again and hit the API rate limit.
        self._backfilled_until: datetime | None = None
        # Overlapping runs each continue from the statistics stored before the other one finishes,
        # which resets the sum. For example a manual backfill during a regular update.
        self._lock = asyncio.Lock()

    @abstractmethod
    async def _fetch_day_payload(self, day: datetime, *, ignore_etag: bool = False) -> dict[str, Any] | None:
        """Fetch day statistics payload."""

    def refetch_yesterday_cutoff_time(self) -> time:
        """Return local-time cutoff after which yesterday may be refetched."""
        return time(hour=0, minute=20)

    async def process_payload(self, data: dict[str, Any]) -> None:
        """Import historical gaps and process latest measurements, unless another run is busy."""
        if self._lock.locked():
            _LOGGER.info("Statistics of %s are being processed already, skipping this update", [config.key for config in self.channel_configs])
            return

        async with self._lock:
            await self._process_payload(data)

    async def _process_payload(self, data: dict[str, Any]) -> None:
        if await self._refetch_and_process_yesterday(data):
            return
        if await self._settle_recent_days(data):
            return

        states = await self._load_current_states()
        start_of_today = dt_util.now(ZONNEPLAN_API_TIME_ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
        backfill_failed = False
        if any(state.last_time < start_of_today for state in states.values()):
            try:
                await self._backfill_history(
                    states,
                    start_of_today,
                    retry_on_max_connections=False,
                    resume_from=self._backfilled_until,
                )
            except ClientResponseError as err:
                backfill_failed = True
                _LOGGER.warning(
                    "Backfill failed before %s for %s, continuing next run. Error: %s",
                    start_of_today,
                    [config.statistic_id for config in self.channel_configs],
                    err,
                )

        if not backfill_failed:
            # when last stats are later than start of today no backfill happened,
            # and we want to process today fully starting from start of today
            if any(state.last_time > start_of_today for state in states.values()):
                states = await self._load_states_for_day(start_of_today)
            measurements = self._extract_measurements(data, "current-day")
            self._ingest_measurements(measurements, states)
        self._flush_pending(states)

    async def _refetch_and_process_yesterday(self, data_today: dict[str, Any]) -> bool:
        """Refetch yesterday once per day when the configured cutoff has passed."""
        zonneplan_now = dt_util.now(ZONNEPLAN_API_TIME_ZONE)
        start_of_today = zonneplan_now.replace(hour=0, minute=0, second=0, microsecond=0)
        cutoff_time = self.refetch_yesterday_cutoff_time()
        if zonneplan_now.time() < cutoff_time:
            return False

        if self._refetched_statistics_yesterday and self._refetched_statistics_yesterday >= start_of_today:
            return False

        _LOGGER.info("Refetching yesterday's for %s statistics to ensure data is up to date", [config.key for config in self.channel_configs])
        try:
            if await self._recalculate_from(start_of_today - timedelta(days=1), data_today, "refetch-yesterday"):
                self._refetched_statistics_yesterday = start_of_today
                return True
        except ClientResponseError as err:
            _LOGGER.warning(
                "Refetch of yesterday failed for %s, continuing with regular processing. Error: %s",
                [config.statistic_id for config in self.channel_configs],
                err,
            )

        return False

    async def _settle_recent_days(self, data_today: dict[str, Any]) -> bool:
        """Recalculate the last days once a day, to pick up hours the API added or corrected later."""
        zonneplan_now = dt_util.now(ZONNEPLAN_API_TIME_ZONE)
        start_of_today = zonneplan_now.replace(hour=0, minute=0, second=0, microsecond=0)
        if zonneplan_now.time() < _SETTLE_TIME or (self._settled_on and self._settled_on >= start_of_today):
            return False

        _LOGGER.info("Recalculating the last %s days of %s for hours that arrived late", _SETTLE_DAYS, [config.key for config in self.channel_configs])
        try:
            recalculated = await self._recalculate_from(start_of_today - timedelta(days=_SETTLE_DAYS), data_today, "settle")
        except ClientResponseError as err:
            _LOGGER.warning(
                "Recalculating the last days failed for %s, trying again next run. Error: %s",
                [config.statistic_id for config in self.channel_configs],
                err,
            )
            return False

        # Also when nothing was recalculated: the days are tried again tomorrow, not on every run.
        self._settled_on = start_of_today
        return recalculated

    async def _recalculate_from(self, first_day: datetime, data_today: dict[str, Any], context: str) -> bool:
        """
        Recalculate the statistics from first_day up to now with the hours the API has now.

        Continues from the last statistic before first_day, so hours that arrived late or were
        corrected are taken into account, and the totals of every later hour are updated.
        """
        start_of_today = dt_util.now(ZONNEPLAN_API_TIME_ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
        loaded = await self._load_states_before(first_day)
        if loaded is None:
            return False
        states, stored_hours = loaded

        # Continue from the hour after the last statistic, so a gap since then is filled too.
        first_fetch = min(first_day, *(state.last_time + timedelta(hours=1) for state in states.values()))
        day = first_fetch.astimezone(ZONNEPLAN_API_TIME_ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
        measurements_per_day: list[list[dict[str, Any]]] = []
        while day < start_of_today:
            payload = await self._fetch_day_payload(day, ignore_etag=True)
            if not payload:
                _LOGGER.info("No payload to recalculate %s on %s", [config.statistic_id for config in self.channel_configs], day)
                return False
            measurements_per_day.append(self._extract_measurements(payload, context))
            day += timedelta(days=1)
        measurements_per_day.append(self._extract_measurements(data_today or {}, "current-day"))

        for config in self.channel_configs:
            available = set().union(*(self._hours_with_a_value(measurements, config) for measurements in measurements_per_day))
            missing = sorted(stored_hours[config.key] - available)
            if missing:
                # Recalculating without those hours would lower the totals, so keep the statistics until the API has them.
                _LOGGER.info("The API has no value for %s stored hours of %s, first %s; not recalculating", len(missing), config.statistic_id, missing[0])
                return False

        for measurements in measurements_per_day:
            self._ingest_measurements(measurements, states)
        self._flush_pending(states)
        return True

    async def _load_states_before(self, first_day: datetime) -> tuple[dict[str, StatisticChannelState], dict[str, set[datetime]]] | None:
        """Return the state to continue from before first_day, and the hours stored after it, per channel."""
        stats = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            first_day - _RECALCULATE_LOOKBACK,
            None,
            {config.statistic_id for config in self.channel_configs},
            "hour",
            None,
            {"sum", "state"},
        )

        states: dict[str, StatisticChannelState] = {}
        stored_hours: dict[str, set[datetime]] = {}
        for config in self.channel_configs:
            rows = [row for row in stats.get(config.statistic_id) or [] if row.get("start") is not None]
            before = [row for row in rows if row["start"] < first_day.timestamp()]
            if before:
                baseline = before[-1]
                stored = [row for row in rows if row["start"] > baseline["start"]]
            elif rows:
                # Nothing stored before first_day: continue from its first statistic, earlier hours can't be added.
                baseline = rows[0]
                stored = rows
            else:
                _LOGGER.info("No statistics of %s since %s to recalculate from", config.statistic_id, first_day - _RECALCULATE_LOOKBACK)
                return None

            states[config.key] = StatisticChannelState(
                config=config,
                last_time=datetime.fromtimestamp(baseline["start"], tz=dt_util.UTC).astimezone(ZONNEPLAN_API_TIME_ZONE),
                total_sum=float(baseline.get("sum") or 0.0),
                last_state_value=float(baseline.get("state") or 0.0),
            )
            stored_hours[config.key] = {datetime.fromtimestamp(row["start"], tz=dt_util.UTC) for row in stored}

        return states, stored_hours

    @staticmethod
    def _hours_with_a_value(measurements: list[dict[str, Any]], config: StatisticChannelConfig) -> set[datetime]:
        hours = set()
        for entry in measurements:
            raw_value = (entry.get("values") or {}).get(config.value_key) if config.value_key else entry.get("value")
            entry_time = dt_util.parse_datetime(entry.get(config.date_key) or "")
            if isinstance(raw_value, (float, int)) and entry_time is not None:
                hours.add(entry_time.replace(minute=0, second=0, microsecond=0))
        return hours

    async def _load_states_for_day(self, start_of_day: datetime) -> dict[str, StatisticChannelState]:
        stats = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            start_of_day,
            None,
            {config.statistic_id for config in self.channel_configs},
            "hour",
            None,
            {"sum", "state"},
        )

        states: dict[str, StatisticChannelState] = {}
        for config in self.channel_configs:
            rows = stats.get(config.statistic_id)
            if not rows:
                msg = "No stats found for %s on %s"
                raise InvalidStatsError(msg, config.statistic_id, start_of_day)

            baseline = rows[0]
            if baseline is None:
                msg = "Empty baseline stat for %s on %s"
                raise InvalidStatsError(msg, config.statistic_id, start_of_day)

            baseline_start = baseline.get("start")
            last_time = (
                datetime.fromtimestamp(baseline_start, tz=dt_util.UTC).astimezone(ZONNEPLAN_API_TIME_ZONE)
                if baseline_start is not None
                else start_of_day.astimezone(ZONNEPLAN_API_TIME_ZONE)
            )
            states[config.key] = StatisticChannelState(
                config=config,
                last_time=last_time,
                total_sum=float(baseline.get("sum", 0.0)),
                last_state_value=float(baseline.get("state", 0.0)),
            )

        _LOGGER.info(
            "Last state to work with: %s",
            {
                key: {
                    "last_time": state.last_time.astimezone(ZONNEPLAN_API_TIME_ZONE).strftime("%Y-%m-%d %H:%M"),
                    "sum": state.total_sum,
                    "last_state": state.last_state_value,
                }
                for key, state in states.items()
            },
        )

        return states

    async def _load_current_states(self) -> dict[str, StatisticChannelState]:
        states: dict[str, StatisticChannelState] = {}

        for config in self.channel_configs:
            last_stat = await self._get_last_statistic(config.statistic_id)
            if last_stat:
                last_time = datetime.fromtimestamp(last_stat["start"], tz=dt_util.UTC).astimezone(ZONNEPLAN_API_TIME_ZONE)
                total_sum = float(last_stat.get("sum", 0.0))
                last_state_value = float(last_stat.get("state", 0.0))
                _LOGGER.debug("Last stat for %s (%s): %s", config.statistic_id, last_time, last_stat)
            else:
                last_time = self._fallback_last_stats_datetime()
                total_sum = 0.0
                last_state_value = None

            states[config.key] = StatisticChannelState(
                config=config,
                last_time=last_time,
                total_sum=total_sum,
                last_state_value=last_state_value,
            )

        return states

    def _fallback_last_stats_datetime(self) -> datetime:
        """Fallback datetime for last statistic to 1ste of the month."""
        now = dt_util.now(ZONNEPLAN_API_TIME_ZONE)
        return datetime(now.year, now.month, 1, tzinfo=ZONNEPLAN_API_TIME_ZONE)

    async def _backfill_history(
        self,
        states: dict[str, StatisticChannelState],
        start_of_today: datetime,
        notification_id: str | None = None,
        *,
        retry_on_max_connections: bool,
        resume_from: datetime | None = None,
    ) -> None:
        current_day = min(state.last_time for state in states.values())
        if resume_from and resume_from > current_day:
            current_day = resume_from
        if current_day >= start_of_today:
            return

        _LOGGER.info(
            "Last stat for %s is outdated, fetching historical data since %s",
            [config.statistic_id for config in self.channel_configs],
            current_day,
        )

        consecutive_failures = 0
        while current_day < start_of_today:
            try:
                day_payload = await self._fetch_day_payload(
                    current_day,
                    ignore_etag=True,
                )

                if notification_id:
                    msg = f"Fetched {self._zonneplan_api_date_param(current_day)}"
                    persistent_notification.create(self.hass, msg, "Statistics backfill", notification_id)

            except ZonneplanRateLimitError as err:
                consecutive_failures += 1
                if not retry_on_max_connections:
                    raise

                if consecutive_failures >= _BACKFILL_MAX_RETRIES:
                    msg = f"Rate limit hit {consecutive_failures} consecutive times at {current_day}, giving up backfill"
                    _LOGGER.warning(msg)
                    if notification_id:
                        persistent_notification.create(self.hass, msg, "Statistics backfill failed", notification_id)
                    raise

                wait_seconds = (err.retry_after + 20) if err.retry_after is not None else 60
                wait_seconds *= consecutive_failures

                msg = (
                    f"Rate limited during backfill at {current_day} (attempt {consecutive_failures}/{_BACKFILL_MAX_RETRIES}), "
                    f"saved current stats and waiting {wait_seconds} seconds before resume"
                )
                _LOGGER.warning(msg)
                if notification_id:
                    persistent_notification.create(self.hass, msg, "Statistics backfill paused", notification_id)

                await asyncio.sleep(wait_seconds)
                continue

            if not day_payload:
                msg = "Missing day payload"
                if notification_id:
                    persistent_notification.create(self.hass, msg, "Statistics backfill failed", notification_id)
                raise ZonneplanApiError(msg)

            consecutive_failures = 0
            measurements = self._extract_measurements(day_payload, "backfill")
            self._ingest_measurements(measurements, states)
            self._flush_pending(states)
            current_day += timedelta(days=1)
            self._backfilled_until = current_day

    def _extract_measurements(self, payload: dict[str, Any], context: str) -> list[dict[str, Any]]:
        if not payload:
            return []

        groups = payload.get("measurement_groups", [])

        measurements = None
        for group in groups:
            if group.get("type", "") == "hours":
                measurements = group.get("measurements")

        _LOGGER.debug("Measurements for %s: %s", context, measurements)
        if not isinstance(measurements, list):
            _LOGGER.warning("No hourly measurements found for %s", context)
            return []

        return measurements

    def _ingest_measurements(
        self,
        measurements: list[dict[str, Any]],
        states: dict[str, StatisticChannelState],
    ) -> None:
        last_entry_time = None
        for entry in measurements:
            for config in self.channel_configs:
                entry_time = dt_util.parse_datetime(entry.get(config.date_key)).replace(minute=0, second=0, microsecond=0)
                if (last_entry_time and entry_time < last_entry_time) or entry_time > datetime.now(tz=ZONNEPLAN_API_TIME_ZONE):
                    _LOGGER.debug(
                        "Skipping %s entry for %s last_entry_time=%s => %s",
                        config.key,
                        entry_time.astimezone(ZONNEPLAN_API_TIME_ZONE).strftime("%Y-%m-%d %H:%M"),
                        last_entry_time.astimezone(ZONNEPLAN_API_TIME_ZONE).strftime("%Y-%m-%d %H:%M") if last_entry_time else "None",
                        entry,
                    )
                    continue
                last_entry_time = entry_time

                if config.value_key:
                    raw_value = entry.get("values").get(config.value_key)
                    if not isinstance(raw_value, (float, int)):
                        _LOGGER.warning("Skipping %s value for entry %s", config.value_key, entry)
                        continue
                else:
                    raw_value = entry.get("value")
                    if not isinstance(raw_value, (float, int)):
                        _LOGGER.warning("Skipping value for entry %s", entry)
                        continue

                value = float(raw_value) * config.value_factor
                state = states[config.key]

                _LOGGER.debug("Process for %s value %s from %s", config.key, value, entry)

                # Without an earlier statistic there is nothing to correct, so an entry at the
                # fallback start time is new as well. Else that whole day/hour would get lost.
                if entry_time > state.last_time or (entry_time == state.last_time and state.last_state_value is None):
                    state.total_sum += value
                    state.pending.append(StatisticData(start=entry_time, state=value, sum=state.total_sum))
                    state.last_time = entry_time
                    state.last_state_value = value
                elif entry_time == state.last_time and state.last_state_value is not None:
                    state.total_sum += value - state.last_state_value
                    state.pending.append(StatisticData(start=entry_time, state=value, sum=state.total_sum))
                    state.last_state_value = value

    def _flush_pending(self, states: dict[str, StatisticChannelState]) -> None:
        for state in states.values():
            if not state.pending:
                continue

            metadata = StatisticMetaData(
                mean_type=StatisticMeanType.NONE,
                has_sum=True,
                name=state.config.name,
                source=DOMAIN,
                statistic_id=state.config.statistic_id,
                unit_class=state.config.unit_class,
                unit_of_measurement=state.config.unit_of_measurement,
            )
            async_add_external_statistics(self.hass, metadata, state.pending)
            state.pending = []

        _LOGGER.info(
            "Finished processing stats: %s",
            {
                key: {
                    "last_time": state.last_time.astimezone(ZONNEPLAN_API_TIME_ZONE).strftime("%Y-%m-%d %H:%M"),
                    "sum": state.total_sum,
                    "last_state": state.last_state_value,
                }
                for key, state in states.items()
            },
        )

    async def _get_last_statistic(self, statistic_id: str) -> StatisticsRow | None:
        last_stats = await get_instance(self.hass).async_add_executor_job(
            get_last_statistics,
            self.hass,
            1,
            statistic_id,
            True,
            {"sum", "state"},
        )
        if last_stats and statistic_id in last_stats and last_stats[statistic_id]:
            return last_stats[statistic_id][0]
        return None

    async def async_backfill_from(self, start_date: datetime) -> None:
        """
        Backfill statistics from start_date up to and including today.

        Queries the recorder for the cumulative sum baseline just before start_date,
        then re-fetches and re-ingests all hourly data from start_date until now.
        """
        async with self._lock:
            await self._backfill_from(start_date)

    async def _backfill_from(self, start_date: datetime) -> None:
        # Normalize to midnight of the requested date in the API timezone
        start_of_day = start_date.astimezone(ZONNEPLAN_API_TIME_ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
        start_of_today = dt_util.now(ZONNEPLAN_API_TIME_ZONE).replace(hour=0, minute=0, second=0, microsecond=0)

        notification_id = ",".join([config.statistic_id for config in self.channel_configs])
        msg = f"Starting manual backfill for {notification_id} from {start_of_day} to {start_of_today}"

        _LOGGER.info(msg)

        persistent_notification.create(self.hass, msg, "Statistics backfill started", notification_id)

        baseline_window_start = start_of_day - timedelta(days=1)
        recorder_stats = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            baseline_window_start,
            start_of_day,
            {config.statistic_id for config in self.channel_configs},
            "hour",
            None,
            {"sum", "state"},
        )

        states: dict[str, StatisticChannelState] = {}
        for config in self.channel_configs:
            rows = recorder_stats.get(config.statistic_id)
            if rows:
                baseline = rows[-1]  # most recent row before start_of_day
                total_sum = float(baseline.get("sum") or 0.0)
                raw_state = baseline.get("state")
                last_state_value: float | None = float(raw_state) if raw_state is not None else None
            else:
                _LOGGER.info(
                    "No baseline stat found for %s before %s, starting from zero",
                    config.statistic_id,
                    start_of_day,
                )
                total_sum = 0.0
                last_state_value = None

            # Set last_time to one hour before start_of_day so that the 00:00 entry
            # of start_of_day qualifies as entry_time > last_time in _ingest_measurements.
            states[config.key] = StatisticChannelState(
                config=config,
                last_time=start_of_day - timedelta(hours=1),
                total_sum=total_sum,
                last_state_value=last_state_value,
            )

        await self._backfill_history(states, start_of_today, notification_id, retry_on_max_connections=True)

        today_payload = await self._fetch_day_payload(start_of_today, ignore_etag=True)
        if today_payload:
            measurements = self._extract_measurements(today_payload, "backfill-today")
            self._ingest_measurements(measurements, states)
            self._flush_pending(states)

        msg = f"Manual backfill completed for {notification_id}"
        _LOGGER.info(msg)

        persistent_notification.create(self.hass, msg, "Statistics backfill complete", notification_id)

    def _zonneplan_api_date_param(self, day: datetime) -> str:
        return day.astimezone(ZONNEPLAN_API_TIME_ZONE).strftime("%Y-%m-%d")


class ElectricityStatisticsService(BaseZonneplanStatisticsService):
    """Handles external statistics ingestion for electricity (P1)."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: AsyncConfigEntryAuth,
        connection_uuid: str,
        delivered_id: str,
        produced_id: str,
    ) -> None:
        super().__init__(
            hass=hass,
        )

        self.api = api
        self.connection_uuid = connection_uuid
        self.channel_configs: tuple[StatisticChannelConfig, ...] = (
            StatisticChannelConfig(
                key="delivered",
                statistic_id=delivered_id,
                name="Stroom opgenomen uit het net",
                date_key="date",
                value_key="d",
                value_factor=0.001,
                unit_class=EnergyConverter.UNIT_CLASS,
                unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
            ),
            StatisticChannelConfig(
                key="produced",
                statistic_id=produced_id,
                name="Stroom teruggeleverd aan het net",
                date_key="date",
                value_key="p",
                value_factor=-0.001,
                unit_class=EnergyConverter.UNIT_CLASS,
                unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
            ),
        )

    async def _fetch_day_payload(self, day: datetime, *, ignore_etag: bool = False) -> dict[str, Any] | None:
        date_str = self._zonneplan_api_date_param(day)
        day_payload = await self.api.async_get(self.connection_uuid, f"/electricity-delivered/charts/hours?date={date_str}", ignore_etag=ignore_etag)
        _LOGGER.debug("Fetched Electricity day payload for %s: has_data=%s", date_str, bool(day_payload))
        return day_payload


class GasStatisticsService(BaseZonneplanStatisticsService):
    """Handles external statistics ingestion for Gas (P1)."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: AsyncConfigEntryAuth,
        connection_uuid: str,
        gas_id: str,
    ) -> None:
        super().__init__(
            hass=hass,
        )

        self.api = api
        self.connection_uuid = connection_uuid
        self.channel_configs: tuple[StatisticChannelConfig, ...] = (
            StatisticChannelConfig(
                key="gas",
                statistic_id=gas_id,
                name="Gas verbruik",
                value_key=None,
                date_key="measured_at",
                value_factor=0.001,
                unit_class=VolumeConverter.UNIT_CLASS,
                unit_of_measurement=UnitOfVolume.CUBIC_METERS,
            ),
        )

    async def _fetch_day_payload(self, day: datetime, *, ignore_etag: bool = False) -> dict[str, Any] | None:
        date_str = self._zonneplan_api_date_param(day)
        day_payload = await self.api.async_get(self.connection_uuid, f"/gas/charts/hours?date={date_str}", ignore_etag=ignore_etag)
        _LOGGER.debug("Fetched Gas day payload for %s: has_data=%s", date_str, bool(day_payload))
        return day_payload


class EnergySupplyCostsStatisticsService(BaseZonneplanStatisticsService):
    """
    Handles external statistics ingestion for the daily energy supply costs.

    The endpoint only returns a total per requested day, so each day is one statistic
    at the start of that day that gets corrected until the day is final. The base class
    takes care of fetching the final values of yesterday and of any gaps.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        api: AsyncConfigEntryAuth,
        organization_uuid: str,
        address_id: str,
        address_uuid: str,
    ) -> None:
        super().__init__(
            hass=hass,
        )

        self.api = api
        self.organization_uuid = organization_uuid
        self.address_id = address_id
        statistic_suffix = address_uuid.replace("-", "_")

        def channel(key: str, name: str, value_key: str, value_factor: float) -> StatisticChannelConfig:
            return StatisticChannelConfig(
                key=key,
                statistic_id=f"{DOMAIN}:energy_supply_{key}_{statistic_suffix}",
                name=name,
                date_key="date",
                value_key=value_key,
                value_factor=value_factor,
                unit_class=None,
                unit_of_measurement="EUR",
            )

        # The API reports production as negative costs. Like the produced kWh statistic and the
        # production costs sensors these are stored positive, as compensation.
        self.channel_configs: tuple[StatisticChannelConfig, ...] = (
            channel("delivery_costs", "Netto afname kosten", "delivery_costs", 0.0000001),
            channel("delivery_costs_excl_tax", "Netto afname kosten (excl. btw)", "delivery_costs_tax_excluded", 0.0000001),
            channel("production_compensation", "Netto teruglevering vergoeding", "production_costs", -0.0000001),
            channel("production_compensation_excl_tax", "Netto teruglevering vergoeding (excl. btw)", "production_costs_tax_excluded", -0.0000001),
        )

    async def async_fetch_today(self) -> dict[str, Any] | None:
        """Fetch the costs of today, None when they did not change since the last fetch."""
        return await self._fetch_day_payload(dt_util.now(ZONNEPLAN_API_TIME_ZONE))

    async def _fetch_day_payload(self, day: datetime, *, ignore_etag: bool = False) -> dict[str, Any] | None:
        start_of_day = day.astimezone(ZONNEPLAN_API_TIME_ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
        costs = await self.api.async_get_energy_supply_costs(
            self.organization_uuid,
            self.address_id,
            start_of_day.date(),
            start_of_day.date(),
            ignore_etag=ignore_etag,
        )
        _LOGGER.debug("Fetched energy supply costs for %s: has_data=%s", self._zonneplan_api_date_param(day), bool(costs))

        # The response carries no date of its own, so stamp the day it covers.
        return {**costs, "date": start_of_day.isoformat()} if costs else None

    def _extract_measurements(self, payload: dict[str, Any], context: str) -> list[dict[str, Any]]:
        costs = (payload or {}).get("usage_costs", {}).get("electricity_costs")
        if not costs:
            _LOGGER.warning("No energy supply costs found for %s", context)
            return []

        return [
            {
                "date": payload["date"],
                "values": {config.value_key: (costs.get(config.value_key) or {}).get("amount") for config in self.channel_configs},
            }
        ]
