"""Config flow for EMT Madrid integration."""

from __future__ import annotations

import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_ICON, CONF_PASSWORD
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from emt_madrid import EMTClient

from .sensor import CONF_BUS_LINES, CONF_STOP_ID, DOMAIN

_LOGGER = logging.getLogger(__name__)

CONF_X_CLIENT_ID = "x_client_id"
CONF_PASSKEY = "passkey"
CONF_CONFIRM_YES = "confirm_yes"
CONF_CONFIRM_NO = "confirm_no"

DEFAULT_STOP_ICON = "mdi:bus-stop"
STOP_FINDER_URL = "https://navegapormadrid.emtmadrid.es/app/#r"
FOUR_DIGIT_STOP_RE = re.compile(r"^\d{4}$")


def _format_line_label(line: Any) -> str:
    """Format line choice as 'Línea (número) - Sentido (sentido)'."""
    line_num = getattr(line, "line_number", "")
    direction = (
        getattr(line, "direction", None)
        or getattr(line, "sentido", None)
        or getattr(line, "destination", None)
        or "N/D"
    )
    return f"Línea {line_num} - Sentido {direction}"


class EMTMadridConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle multi-step config flow for EMT Madrid."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize temporary flow state."""
        self._credentials: dict[str, str] = {}
        self._stop_id: int | None = None
        self._stop_name: str = ""
        self._stop_address: str = ""
        self._stop_lines: list[Any] = []
        self._line_options: list[SelectOptionDict] = []

    def _get_existing_credentials(self) -> dict[str, str] | None:
        """Return stored MobilityLabs credentials if an entry already exists."""
        for entry in self._async_current_entries():
            data = entry.data
            if (
                data.get(CONF_EMAIL)
                and data.get(CONF_PASSWORD)
                and data.get(CONF_X_CLIENT_ID)
                and data.get(CONF_PASSKEY)
            ):
                return {
                    CONF_EMAIL: str(data[CONF_EMAIL]),
                    CONF_PASSWORD: str(data[CONF_PASSWORD]),
                    CONF_X_CLIENT_ID: str(data[CONF_X_CLIENT_ID]),
                    CONF_PASSKEY: str(data[CONF_PASSKEY]),
                }
        return None

    def _build_client(self, creds: dict[str, str], stop_id: int, session: Any) -> EMTClient:
        """Build EMTClient using stored credentials."""
        try:
            return EMTClient(
                email=creds[CONF_EMAIL],
                password=creds[CONF_PASSWORD],
                stop_id=stop_id,
                session=session,
                x_client_id=creds[CONF_X_CLIENT_ID],
                passkey=creds[CONF_PASSKEY],
            )
        except TypeError:
            return EMTClient(
                email=creds[CONF_EMAIL],
                password=creds[CONF_PASSWORD],
                stop_id=stop_id,
                session=session,
            )

    def _reset_stop_state(self) -> None:
        """Clear temporary stop details when user rejects confirmation."""
        self._stop_id = None
        self._stop_name = ""
        self._stop_address = ""
        self._stop_lines = []
        self._line_options = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 1 (first setup only): ask for MobilityLabs Madrid credentials."""
        existing = self._get_existing_credentials()
        if existing is not None:
            self._credentials = existing
            return await self.async_step_stop()

        if user_input is not None:
            self._credentials = {
                CONF_EMAIL: str(user_input[CONF_EMAIL]).strip(),
                CONF_PASSWORD: str(user_input[CONF_PASSWORD]),
                CONF_X_CLIENT_ID: str(user_input[CONF_X_CLIENT_ID]).strip(),
                CONF_PASSKEY: str(user_input[CONF_PASSKEY]).strip(),
            }
            return await self.async_step_stop()

        schema = vol.Schema(
            {
                vol.Required(CONF_EMAIL): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Required(CONF_X_CLIENT_ID): str,
                vol.Required(CONF_PASSKEY): str,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            description_placeholders={
                "docs_url": "https://mobilitylabs.emtmadrid.es",
            },
        )

    async def async_step_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: ask for a 4-digit stop number and fetch stop details."""
        errors: dict[str, str] = {}

        if user_input is not None:
            raw_stop = str(user_input.get(CONF_STOP_ID, "")).strip()
            if not FOUR_DIGIT_STOP_RE.match(raw_stop):
                errors[CONF_STOP_ID] = "invalid_stop_digits"
            else:
                stop_id = int(raw_stop)
                session = async_get_clientsession(self.hass)

                try:
                    client = self._build_client(self._credentials, stop_id, session)
                    stop_info = await client.get_stop_info()
                    stop_lines = getattr(stop_info, "stop_lines", None) or []

                    if not stop_lines:
                        errors["base"] = "no_lines_found"
                    else:
                        self._stop_id = stop_id
                        self._stop_name = (
                            getattr(stop_info, "stop_name", None) or f"Parada {stop_id}"
                        )
                        self._stop_address = (
                            getattr(stop_info, "stop_address", None) or "Dirección no disponible"
                        )
                        self._stop_lines = stop_lines
                        return await self.async_step_confirm_stop()
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Failed fetching stop %s from MobilityLabs", stop_id)
                    errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_STOP_ID): str,
            }
        )

        return self.async_show_form(
            step_id="stop",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "finder_url": STOP_FINDER_URL,
            },
        )

    async def async_step_confirm_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 3: ask via two checkboxes whether to continue or go back to stop search."""
        errors: dict[str, str] = {}

        if user_input is not None:
            confirm_yes = bool(user_input.get(CONF_CONFIRM_YES, False))
            confirm_no = bool(user_input.get(CONF_CONFIRM_NO, False))

            if confirm_yes == confirm_no:
                errors["base"] = "select_single_confirmation"
            elif confirm_yes:
                self._line_options = [
                    {
                        "value": str(line.line_number),
                        "label": _format_line_label(line),
                    }
                    for line in self._stop_lines
                ]
                return await self.async_step_lines()
            else:
                self._reset_stop_state()
                return await self.async_step_stop()

        schema = vol.Schema(
            {
                vol.Required(CONF_CONFIRM_YES, default=False): bool,
                vol.Required(CONF_CONFIRM_NO, default=False): bool,
            }
        )

        return self.async_show_form(
            step_id="confirm_stop",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "stop_id": str(self._stop_id or ""),
                "stop_name": self._stop_name,
                "stop_address": self._stop_address,
            },
        )

    async def async_step_lines(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 4: select one or more lines formatted as 'Línea X - Sentido Y'."""
        errors: dict[str, str] = {}

        if user_input is not None:
            selected_lines = [str(line) for line in (user_input.get(CONF_BUS_LINES) or [])]
            if not selected_lines:
                errors[CONF_BUS_LINES] = "no_lines_selected"
            else:
                stop_id = int(self._stop_id or 0)
                lines_slug = "_".join(selected_lines)
                await self.async_set_unique_id(f"stop_{stop_id}_{lines_slug}")
                self._abort_if_unique_id_configured()

                title = f"Parada {stop_id} ({self._stop_name}) · Líneas {', '.join(selected_lines)}"
                return self.async_create_entry(
                    title=title,
                    data={
                        **self._credentials,
                        CONF_STOP_ID: stop_id,
                        CONF_BUS_LINES: selected_lines,
                        CONF_ICON: DEFAULT_STOP_ICON,
                    },
                )

        default_selection = [opt["value"] for opt in self._line_options]
        schema = vol.Schema(
            {
                vol.Required(CONF_BUS_LINES, default=default_selection): SelectSelector(
                    SelectSelectorConfig(
                        options=self._line_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )

        return self.async_show_form(
            step_id="lines",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "stop_id": str(self._stop_id or ""),
                "stop_name": self._stop_name,
            },
        )
