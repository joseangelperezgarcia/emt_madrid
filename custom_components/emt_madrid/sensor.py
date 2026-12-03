"""Support for EMT Madrid (Empresa Municipal de Transportes de Madrid) to get next departures."""

from dataclasses import dataclass
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import PLATFORM_SCHEMA, SensorEntity, SensorStateClass
from homeassistant.const import (
    CONF_EMAIL,
    CONF_ICON,
    CONF_PASSWORD,
    UnitOfLength,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from emt_madrid import EMTClient, Line, Stop

_LOGGER = logging.getLogger(__name__)

DOMAIN = "emt_madrid"

CONF_STOP_ID = "stop"
CONF_BUS_LINES = "lines"
DEFAULT_ICON = "mdi:bus"
UNAVAILABLE_TEXT = "Línea fuera de horario"


def _format_estimate_min_sec(seconds: Any) -> str:
    """Convert seconds to 'X min Y s' or fallback text."""
    if seconds is None:
        return UNAVAILABLE_TEXT
    try:
        total = int(seconds)
    except (TypeError, ValueError):
        return UNAVAILABLE_TEXT
    if total < 0:
        return UNAVAILABLE_TEXT
    return f"{total // 60} min {total % 60} s"


def _format_meters(value: Any) -> float | None:
    """Return numeric distance in meters or None."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class StopLineContext:
    """Shared state holder for one stop and one line across all attribute sensors."""

    emt_client: EMTClient
    stop: Stop
    line: Line
    stop_id: int
    line_number: str

    @property
    def device_id(self) -> str:
        return f"stop_{self.stop_id}_line_{self.line_number}"

    @property
    def device_name(self) -> str:
        stop_label = self.stop.stop_name or f"Parada {self.stop_id}"
        return f"Parada {self.stop_id} · Línea {self.line_number} ({stop_label})"

    @property
    def active_arrival(self) -> Any:
        if not self.stop.bus_arrivals:
            return None
        for arrival in self.stop.bus_arrivals:
            if arrival.line == self.line_number:
                return arrival
        return None

    @property
    def bus_lat_lon(self) -> tuple[float, float] | None:
        arr = self.active_arrival
        if arr and arr.coordinates and len(arr.coordinates) >= 2:
            lon_raw, lat_raw = arr.coordinates[0], arr.coordinates[1]
            if lat_raw is not None and lon_raw is not None:
                try:
                    return float(lat_raw), float(lon_raw)
                except (TypeError, ValueError):
                    return None
        return None

    async def async_refresh(self) -> None:
        """Refresh stop arrivals and update the line reference."""
        self.stop = await self.emt_client.get_arrivals()
        for line in self.stop.stop_lines:
            if line.line_number == self.line_number:
                self.line = line
                break


@dataclass(frozen=True)
class BusAttributeSpec:
    """Definition of one sensor inside a (stop, line) device."""

    key: str
    label: str
    extractor: Any
    unit: str | None = None
    state_class: SensorStateClass | None = None
    icon: str | None = None


def _get_coordinates(ctx: StopLineContext) -> str:
    coords = ctx.bus_lat_lon
    if coords is not None:
        lat, lon = coords
        return f"{lat}, {lon}"
    return UNAVAILABLE_TEXT


def _get_bus_id(ctx: StopLineContext) -> Any:
    arr = ctx.active_arrival
    return arr.bus_id if arr and arr.bus_id is not None else UNAVAILABLE_TEXT


def _get_bus_distance(ctx: StopLineContext) -> float | None:
    arr = ctx.active_arrival
    return _format_meters(arr.distance_bus) if arr else None


def _get_bus_estimate(ctx: StopLineContext) -> str:
    arr = ctx.active_arrival
    return _format_estimate_min_sec(arr.estimate_arrive_sec) if arr else UNAVAILABLE_TEXT


def _get_line_distance(ctx: StopLineContext) -> float | None:
    raw = getattr(ctx.line, "distance", None)
    return _format_meters(raw)


ATTRIBUTE_SPECS: tuple[BusAttributeSpec, ...] = (
    BusAttributeSpec(
        key="arrival_minutes",
        label="Llegada estimada",
        extractor=lambda ctx: min(ctx.line.arrival, 45) if ctx.line.arrival is not None else None,
        unit=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:clock-outline",
    ),
    BusAttributeSpec(
        key="next_bus",
        label="Siguiente autobús",
        extractor=lambda ctx: (
            min(ctx.line.next_arrival, 45)
            if ctx.line.next_arrival is not None
            else UNAVAILABLE_TEXT
        ),
        icon="mdi:bus-clock",
    ),
    BusAttributeSpec(
        key="bus_estimate",
        label="Tiempo de espera",
        extractor=_get_bus_estimate,
        icon="mdi:timer-sand",
    ),
    BusAttributeSpec(
        key="bus_distance",
        label="Distancia bus",
        extractor=_get_bus_distance,
        unit=UnitOfLength.METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:map-marker-distance",
    ),
    BusAttributeSpec(
        key="distance",
        label="Distancia línea",
        extractor=_get_line_distance,
        unit=UnitOfLength.METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:ruler",
    ),
    BusAttributeSpec(
        key="bus_coordinates",
        label="Coordenadas bus",
        extractor=_get_coordinates,
        icon="mdi:bus-marker",
    ),
    BusAttributeSpec(
        key="bus_id",
        label="ID autobús",
        extractor=_get_bus_id,
        icon="mdi:identifier",
    ),
    BusAttributeSpec(
        key="destination",
        label="Destino",
        extractor=lambda ctx: ctx.line.destination,
        icon="mdi:arrow-right-bold",
    ),
    BusAttributeSpec(
        key="origin",
        label="Origen",
        extractor=lambda ctx: ctx.line.origin,
        icon="mdi:arrow-left-bold",
    ),
    BusAttributeSpec(
        key="stop_id",
        label="ID parada",
        extractor=lambda ctx: ctx.stop_id,
        icon="mdi:bus-stop",
    ),
    BusAttributeSpec(
        key="stop_name",
        label="Nombre parada",
        extractor=lambda ctx: ctx.stop.stop_name,
        icon="mdi:sign-pole",
    ),
    BusAttributeSpec(
        key="stop_address",
        label="Dirección parada",
        extractor=lambda ctx: ctx.stop.stop_address,
        icon="mdi:map-marker",
    ),
)

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_EMAIL): cv.string,
        vol.Required(CONF_PASSWORD): cv.string,
        vol.Required(CONF_STOP_ID): cv.positive_int,
        vol.Optional(CONF_ICON, default=DEFAULT_ICON): cv.string,
        vol.Optional(CONF_BUS_LINES, default=[]): vol.All(cv.ensure_list, [cv.string]),
    }
)


class BusLineAttributeSensor(SensorEntity):
    """Sensor representing one attribute of a (stop, line) device."""

    _attr_has_entity_name = False

    def __init__(self, ctx: StopLineContext, spec: BusAttributeSpec, default_icon: str) -> None:
        """Initialize the attribute sensor."""
        self._ctx = ctx
        self._spec = spec
        self._attr_unique_id = f"{ctx.stop_id}_{ctx.line_number}_{spec.key}"
        stop_label = ctx.stop.stop_name or f"Parada {ctx.stop_id}"
        self._attr_name = f"{ctx.stop_id} - {stop_label} - {ctx.line_number} - {spec.label}"
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_state_class = spec.state_class
        self._attr_icon = spec.icon or default_icon

    @property
    def device_info(self) -> DeviceInfo:
        """Attach this sensor to the device dedicated to (stop_id, line_number)."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._ctx.device_id)},
            name=self._ctx.device_name,
            manufacturer="EMT Madrid",
            model=f"Línea {self._ctx.line_number} · Parada {self._ctx.stop_id}",
        )

    @property
    def native_value(self) -> Any:
        """Return the formatted attribute value."""
        return self._spec.extractor(self._ctx)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose latitude and longitude when available for map cards."""
        coords = self._ctx.bus_lat_lon
        if coords is None:
            return None
        lat, lon = coords
        return {
            "latitude": lat,
            "longitude": lon,
            "line": self._ctx.line_number,
            "stop_id": self._ctx.stop_id,
            "bus_estimate": _get_bus_estimate(self._ctx),
            "bus_distance_m": _get_bus_distance(self._ctx),
        }

    async def async_update(self) -> None:
        """Refresh shared stop data."""
        await self._ctx.async_refresh()


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up EMT Madrid devices per (stop, line) and attribute sensors per device."""
    email = config[CONF_EMAIL]
    password = config[CONF_PASSWORD]
    stop_id = config[CONF_STOP_ID]
    lines = config[CONF_BUS_LINES]
    icon = config[CONF_ICON]

    session = async_get_clientsession(hass)

    try:
        emt_client = EMTClient(
            email=email,
            password=password,
            stop_id=stop_id,
            session=session,
            lines=lines if lines else None,
        )

        stop: Stop = await emt_client.get_stop_info()

        if not lines:
            lines = [line.line_number for line in stop.stop_lines]

        entities: list[BusLineAttributeSensor] = []

        for line_number in lines:
            line_obj = next(
                (line for line in stop.stop_lines if line.line_number == line_number),
                None,
            )
            if line_obj is None:
                _LOGGER.error(
                    "Sensor setup failed. Line %s not serviced at this stop (Stop ID: %s)",
                    line_number,
                    stop_id,
                )
                continue

            ctx = StopLineContext(
                emt_client=emt_client,
                stop=stop,
                line=line_obj,
                stop_id=stop_id,
                line_number=line_number,
            )

            for spec in ATTRIBUTE_SPECS:
                entities.append(BusLineAttributeSensor(ctx=ctx, spec=spec, default_icon=icon))

        add_entities(entities)

    except Exception as e:
        _LOGGER.error("Error setting up EMT Madrid sensor: %s", e)
        raise

async def _async_setup_entities(
    hass: HomeAssistant,
    config: dict[str, Any],
    add_entities: AddEntitiesCallback,
) -> None:
    """Shared setup logic for both YAML platform and ConfigEntry."""
    email = config[CONF_EMAIL]
    password = config[CONF_PASSWORD]
    stop_id = int(config[CONF_STOP_ID])
    lines = list(config.get(CONF_BUS_LINES) or [])
    icon = config.get(CONF_ICON, DEFAULT_ICON)

    session = async_get_clientsession(hass)

    emt_client = EMTClient(
        email=email,
        password=password,
        stop_id=stop_id,
        session=session,
        lines=lines if lines else None,
    )

    stop: Stop = await emt_client.get_stop_info()

    if not lines:
        lines = [line.line_number for line in stop.stop_lines]

    entities: list[BusLineAttributeSensor] = []

    for line_number in lines:
        line_obj = next(
            (line for line in stop.stop_lines if line.line_number == line_number),
            None,
        )
        if line_obj is None:
            _LOGGER.error(
                "Sensor setup failed. Line %s not serviced at this stop (Stop ID: %s)",
                line_number,
                stop_id,
            )
            continue

        ctx = StopLineContext(
            emt_client=emt_client,
            stop=stop,
            line=line_obj,
            stop_id=stop_id,
            line_number=line_number,
        )

        for spec in ATTRIBUTE_SPECS:
            entities.append(BusLineAttributeSensor(ctx=ctx, spec=spec, default_icon=icon))

    add_entities(entities)

from homeassistant import config_entries


async def _async_setup_entities(
    hass: HomeAssistant,
    config: dict[str, Any],
    add_entities: AddEntitiesCallback,
) -> None:
    """Shared setup logic for both YAML platform and ConfigEntry."""
    email = config[CONF_EMAIL]
    password = config[CONF_PASSWORD]
    stop_id = int(config[CONF_STOP_ID])
    lines = list(config.get(CONF_BUS_LINES) or [])
    icon = config.get(CONF_ICON, DEFAULT_ICON)

    session = async_get_clientsession(hass)

    emt_client = EMTClient(
        email=email,
        password=password,
        stop_id=stop_id,
        session=session,
        lines=lines if lines else None,
    )

    stop: Stop = await emt_client.get_stop_info()

    if not lines:
        lines = [line.line_number for line in stop.stop_lines]

    entities: list[BusLineAttributeSensor] = []

    for line_number in lines:
        line_obj = next(
            (line for line in stop.stop_lines if line.line_number == line_number),
            None,
        )
        if line_obj is None:
            _LOGGER.error(
                "Sensor setup failed. Line %s not serviced at this stop (Stop ID: %s)",
                line_number,
                stop_id,
            )
            continue

        ctx = StopLineContext(
            emt_client=emt_client,
            stop=stop,
            line=line_obj,
            stop_id=stop_id,
            line_number=line_number,
        )

        for spec in ATTRIBUTE_SPECS:
            entities.append(BusLineAttributeSensor(ctx=ctx, spec=spec, default_icon=icon))

    add_entities(entities)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: config_entries.ConfigEntry,
    add_entities: AddEntitiesCallback,
) -> None:
    """Set up EMT Madrid sensors from a UI config entry."""
    merged = {**entry.data, **entry.options}
    await _async_setup_entities(hass, merged, add_entities)
