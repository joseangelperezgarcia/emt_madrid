_Please :star: this repo if you find it useful_

# EMT Madrid bus platform for Home Assistant

> [!important]
> **Fork notice:** This project is a fork of the original EMT Madrid repository ([fermartv/emt_madrid](https://github.com/fermartv/emt_madrid)), adapted to a UI-driven configuration flow (`ConfigFlow`) and updated sensor naming/formatting for Home Assistant.

[![Add your custom repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=joseangelperezgarcia&repository=emt_madrid&category=integration)

## What it does and how it works

This custom integration brings real-time EMT Madrid bus arrival and line data into Home Assistant without requiring manual `configuration.yaml` or `secrets.xml` entries.

* **UI configuration wizard (`ConfigFlow`):**
  1. **MobilityLabs Madrid credentials:** Enter your email, password, `X Client ID`, and `Passkey` once (reused automatically when adding further stops).
  2. **Stop number (4 digits):** Enter a 4-digit stop ID (with a quick link to look up stops on [Navega por Madrid](https://navegapormadrid.emtmadrid.es/app/#r)).
  3. **Stop confirmation:** Verifies `{stop_id} - {stop_name} - {stop_address}` with two checkboxes (`confirm_yes` / `confirm_no`) so you can confirm or return to change the stop number.
  4. **Line selection:** Multi-select list formatted as `Línea {number} - Sentido {direction}` to pick one or more lines for that stop.
* **Per-line entities & naming:** Creates entities following the `{stop_id} - {stop_name} - {line_number} - {label}` naming pattern (for example, `2334 - Av. Palomeras - 57 - Coordenadas bus`), grouping state per `(stop, line)` context with device metadata and map coordinates (`lat`/`lon`) where supported.
* **Time formatting & out-of-service handling:** Formats arrival/wait times as `X min Y s` and displays `"Línea fuera de horario"` when no service or arrival data is available.

Thanks to [EMT Madrid MobilityLabs](https://mobilitylabs.emtmadrid.es/) for providing the data and [documentation](https://apidocs.emtmadrid.es/).

## Prerequisites

To use the EMT MobilityLabs API you need to register on their [website](https://mobilitylabs.emtmadrid.es/) and obtain your account credentials (`email`, `password`), `X Client ID`, and `Passkey`. Make sure your account is activated before configuring the integration in Home Assistant.

## Installation

### HACS installation

Click the badge above or follow these steps manually:

1. Open Home Assistant and go to **HACS** (Home Assistant Community Store).
2. In HACS, open the **Integrations** tab and click the three dots in the top right corner.
3. Select **Custom repositories**, enter your repository URL, and choose **Integration** as the category.
4. Search for **EMT Madrid** in HACS and click **Install**.
5. Restart Home Assistant.

### Manual installation

1. Open your Home Assistant configuration directory (where `configuration.yaml` resides).
2. Create a `custom_components` directory if it does not already exist.
3. Inside `custom_components`, create a folder named `emt_madrid`.
4. Copy `__init__.py`, `config_flow.py`, `manifest.json`, `sensor.py`, and `translations/es.json` into `custom_components/emt_madrid/`.
5. Restart Home Assistant.

## Adding a stop in Home Assistant

1. Go to **Settings > Devices & services > + Add integration** and search for **EMT Madrid**.
2. Enter your **MobilityLabs Madrid** credentials on the first setup.
3. Enter the **4-digit stop number**, confirm the stop details (`Sí, esta es la parada` / `No, esta parada no es. Volver a buscar la parada`), and select one or more lines (`Línea X - Sentido Y`).

To track multiple stops or additional line combinations, repeat the **Add integration** flow for each stop.

## Sensors, status and attributes

Once configured, entities are created for each selected `(stop, line)` combination using the format:

`{stop_id} - {stop_name} - {line_number} - {label}`

### Wait time & unavailable states

* **Arrival / wait time:** Formatted as `X min Y s` for upcoming buses.
* **No active service / missing data:** Text-based sensors report `"Línea fuera de horario"`.

### Reference attributes exposed by stop/line data

| Attribute | Type | Description |
|-----------|------|-------------|
| `stop_id` | int | Configured bus stop ID. |
| `stop_name` | string | Bus stop name from EMT. |
| `stop_address` | string | Bus stop address from EMT. |
| `line` | string | Bus line number. |
| `destination` | string | Bus line last stop / destination. |
| `origin` | string | Bus line first stop / origin. |
| `start_time` | string | Time at which the first bus leaves the first stop. |
| `end_time` | string | Time at which the last bus leaves the first stop. |
| `max_frequency` | int | Maximum frequency for this line. |
| `min_frequency` | int | Minimum frequency for this line. |
| `distance` | int | Distance (in metres) from the next bus to the stop. |
| `bus_latitude` | float | Latitude of the next bus (used for map visualization). |
| `bus_longitude` | float | Longitude of the next bus (used for map visualization). |
| `bus_id` | int | ID of the next bus. |
| `bus_distance` | int | Distance (in metres) from the bus to the stop. |
| `bus_estimate_seconds` | int | Estimated arrival time in seconds for the next bus. |
