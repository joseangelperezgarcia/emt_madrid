"""Support for EMT Madrid (Empresa Municipal de Transportes de Madrid) to get next departures."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import (
    PLATFORM_SCHEMA,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import CONF_EMAIL, CONF_ICON, CONF_PASSWORD, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from emt_madrid import EMTClient, Line, Stop

_LOGGER = logging.getLogger(__name__)

DOMAIN = "emt_madrid"
CONF_STOP_ID = "stop"
CONF_BUS_LINES = "lines"
CONF_X_CLIENT_ID = "x_client_id"
CONF_PASSKEY = "passkey"
DEFAULT_ICON = "mdi:bus"
UNAVAILABLE_TEXT = "Línea fuera de horario"

# ⏱️ Intervalo de refresco: 60 segundos
SCAN_INTERVAL = timedelta(seconds=60)


# --------------------------------------------------------------------------- #
# Helpers de formato
# --------------------------------------------------------------------------- #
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


# --------------------------------------------------------------------------- #
# Datos compartidos por parada
# --------------------------------------------------------------------------- #
@dataclass
class StopData:
    """Resultado de una refrescada de la parada, compartido por todos sus sensores."""
    stop: Stop
    lines: dict[str, Line]  # line_number -> Line


class EMTCoordinator(DataUpdateCoordinator[StopData]):
    """Un único coordinador por parada: hace 1 llamada a la API cada SCAN_INTERVAL."""

    def __init__(
        self,
        hass: HomeAssistant,
        emt_client: EMTClient,
        stop_id: int,
        line_numbers: list[str],
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"EMT Madrid stop {stop_id}",
            update_interval=SCAN_INTERVAL,
        )
        self.emt_client = emt_client
        self.stop_id = stop_id
        self.line_numbers = line_numbers

    async def _async_update_data(self) -> StopData:
        try:
            stop: Stop = await self.emt_client.get_arrivals()
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"Error al consultar EMT (parada {self.stop_id}): {err}") from err

        wanted = set(self.line_numbers)
        lines: dict[str, Line] = {
            line.line_number: line
            for line in stop.stop_lines
            if line.line_number in wanted
        }
        return StopData(stop=stop, lines=lines)


@dataclass
class StopLineContext:
    """Estado compartido (parada, línea) para los sensores de esa línea."""
    coordinator: EMTCoordinator
    stop_id: int
    line_number: str

    @property
    def device_id(self) -> str:
        return f"stop_{self.stop_id}_line_{self.line_number}"

    @property
    def stop(self) -> Stop | None:
        return self.coordinator.data.stop if self.coordinator.data else None

    @property
    def line(self) -> Line | None:
        if not self.coordinator.data:
            return None
        return self.coordinator.data.lines.get(self.line_number)

    @property
    def device_name(self) -> str:
        stop = self.stop
        stop_label = (stop.stop_name if stop and stop.stop_name else None) or f"Parada {self.stop_id}"
        return f"Parada {self.stop_id} · Línea {self.line_number} ({stop_label})"

    @property
    def active_arrival(self) -> Any:
        stop = self.stop
        if not stop or not getattr(stop, "bus_arrivals", None):
            return None
        for arrival in stop.bus_arrivals:
            if arrival.line == self.line_number:
                return arrival
        return None

    @property
    def bus_lat_lon(self) -> tuple[float, float] | None:
        arr = self.active_arrival
        if arr and getattr(arr, "coordinates", None) and len(arr.coordinates) >= 2:
            lon_raw, lat_raw = arr.coordinates[0], arr.coordinates[1]
            if lat_raw is not None and lon_raw is not None:
                try:
                    return float(lat_raw), float(lon_raw)
                except (TypeError, ValueError):
                    return None
        return None


# --------------------------------------------------------------------------- #
# Especificación de sensores
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class BusAttributeSpec:
    """Definición de un sensor dentro del dispositivo (parada, línea)."""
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


def _get_bus_estimate(ctx: StopLineContext) -> str:
    arr = ctx.active_arrival
    return _format_estimate_min_sec(arr.estimate_arrive_sec) if arr else UNAVAILABLE_TEXT


# ✅ Eliminados: origin, bus_distance, distance, bus_id, stop_id, stop_name, stop_address
ATTRIBUTE_SPECS: tuple[BusAttributeSpec, ...] = (
    BusAttributeSpec(
        key="arrival_minutes",
        label="Llegada estimada",
        extractor=lambda ctx: min(ctx.line.arrival, 45) if ctx.line and ctx.line.arrival is not None else None,
        unit=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:clock-outline",
    ),
    BusAttributeSpec(
        key="next_bus",
        label="Siguiente autobús",
        extractor=lambda ctx: (
            min(ctx.line.next_arrival, 45)
            if ctx.line and ctx.line.next_arrival is not None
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
        key="bus_coordinates",
        label="Coordenadas bus",
        extractor=_get_coordinates,
        icon="mdi:bus-marker",
    ),
    BusAttributeSpec(
        key="destination",
        label="Destino",
        extractor=lambda ctx: ctx.line.destination if ctx.line else None,
        icon="mdi:arrow-right-bold",
    ),
)


# --------------------------------------------------------------------------- #
# Entidad
# --------------------------------------------------------------------------- #
class BusLineAttributeSensor(CoordinatorEntity[EMTCoordinator], SensorEntity):
    """Sensor que representa un atributo del dispositivo (parada, línea)."""

    _attr_has_entity_name = False

    def __init__(self, ctx: StopLineContext, spec: BusAttributeSpec, default_icon: str) -> None:
        super().__init__(ctx.coordinator)
        self._ctx = ctx
        self._spec = spec
        self._attr_unique_id = f"{ctx.stop_id}_{ctx.line_number}_{spec.key}"
        stop = ctx.stop
        stop_label = (stop.stop_name if stop and stop.stop_name else None) or f"Parada {ctx.stop_id}"
        self._attr_name = f"{ctx.stop_id} - {stop_label} - {ctx.line_number} - {spec.label}"
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_state_class = spec.state_class
        self._attr_icon = spec.icon or default_icon

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._ctx.device_id)},
            name=self._ctx.device_name,
            manufacturer="EMT Madrid",
            model=f"Línea {self._ctx.line_number} · Parada {self._ctx.stop_id}",
        )

    @property
    def native_value(self) -> Any:
        if self.coordinator.data is None:
            return None
        return self._spec.extractor(self._ctx)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Campos estáticos de la parada/línea + posición del bus (sin crear sensores extra)."""
        stop = self._ctx.stop
        line = self._ctx.line
        if stop is None or line is None:
            return None

        attrs: dict[str, Any] = {
            "stop_id": self._ctx.stop_id,
            "stop_name": stop.stop_name,
            "stop_address": stop.stop_address,
            "line_number": self._ctx.line_number,
            "destination": line.destination,
        }

        coords = self._ctx.bus_lat_lon
        if coords is not None:
            lat, lon = coords
            attrs["latitude"] = lat
            attrs["longitude"] = lon

        return attrs


# --------------------------------------------------------------------------- #
# Setup
# --------------------------------------------------------------------------- #
def _build_client(
    config: dict[str, Any],
    stop_id: int,
    session: Any,
    lines: list[str] | None,
) -> EMTClient:
    """Construye EMTClient PASANDO x_client_id y passkey (causa del error actual)."""
    kwargs: dict[str, Any] = dict(
        email=config[CONF_EMAIL],
        password=config[CONF_PASSWORD],
        stop_id=stop_id,
        session=session,
        lines=lines if lines else None,
    )
    x_client_id = config.get(CONF_X_CLIENT_ID)
    passkey = config.get(CONF_PASSKEY)
    if x_client_id and passkey:
        try:
            return EMTClient(x_client_id=x_client_id, passkey=passkey, **kwargs)
        except TypeError:
            _LOGGER.debug("EMTClient no acepta x_client_id/passkey; reintentando sin ellos")
    return EMTClient(**kwargs)


async def _async_setup_entities(
    hass: HomeAssistant,
    config: dict[str, Any],
    add_entities: AddEntitiesCallback,
) -> None:
    """Lógica común para YAML y ConfigEntry (única definición, sin duplicados)."""
    stop_id = int(config[CONF_STOP_ID])
    lines = [str(l) for l in (config.get(CONF_BUS_LINES) or [])]
    icon = config.get(CONF_ICON, DEFAULT_ICON)

    session = async_get_clientsession(hass)
    emt_client = _build_client(config, stop_id, session, lines)

    # Carga inicial para conocer las líneas si el usuario no eligió ninguna
    stop: Stop = await emt_client.get_stop_info()
    if not lines:
        lines = [line.line_number for line in stop.stop_lines]

    coordinator = EMTCoordinator(hass, emt_client, stop_id, lines)
    await coordinator.async_config_entry_first_refresh()

    entities: list[BusLineAttributeSensor] = []
    for line_number in lines:
        line_obj = next(
            (line for line in stop.stop_lines if line.line_number == line_number),
            None,
        )
        if line_obj is None:
            _LOGGER.error(
                "Setup fallido: línea %s no sirve esta parada (ID %s)",
                line_number,
                stop_id,
            )
            continue

        ctx = StopLineContext(
            coordinator=coordinator,
            stop_id=stop_id,
            line_number=line_number,
        )
        for spec in ATTRIBUTE_SPECS:
            entities.append(BusLineAttributeSensor(ctx=ctx, spec=spec, default_icon=icon))

    add_entities(entities)


PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_EMAIL): cv.string,
        vol.Required(CONF_PASSWORD): cv.string,
        vol.Required(CONF_STOP_ID): cv.positive_int,
        vol.Optional(CONF_X_CLIENT_ID): cv.string,
        vol.Optional(CONF_PASSKEY): cv.string,
        vol.Optional(CONF_ICON, default=DEFAULT_ICON): cv.string,
        vol.Optional(CONF_BUS_LINES, default=[]): vol.All(cv.ensure_list, [cv.string]),
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Setup por YAML."""
    await _async_setup_entities(hass, config, add_entities)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Any,
    add_entities: AddEntitiesCallback,
) -> None:
    """Setup desde la UI (ConfigEntry)."""
    merged = {**entry.data, **entry.options}
    await _async_setup_entities(hass, merged, add_entities)
