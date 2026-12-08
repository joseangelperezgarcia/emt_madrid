_Please :star: this repo if you find it useful / Dale una :star: a este repositorio si te resulta útil_

🌐 **Language / Idioma:** [English](#english) | [Español](#español)

---

## English

# EMT Madrid bus platform for Home Assistant

> [!important]
> **Fork notice:** This project is a fork of the original EMT Madrid repository ([fermartv/emt_madrid](https://github.com/fermartv/emt_madrid)), adapted to a UI-driven configuration flow (`ConfigFlow`) and updated sensor naming/formatting for Home Assistant.

Information is provided by EMT Madrid through its API.

[![Add your custom repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=joseangelperezgarcia&repository=emt_madrid&category=integration)

### What it does and how it works

This custom integration brings real-time EMT Madrid bus arrival and line data into Home Assistant without requiring manual `configuration.yaml` or `secrets.xml` entries.

* **UI configuration wizard (`ConfigFlow`):**
  1. **MobilityLabs Madrid credentials:** Enter your email, password, `X Client ID`, and `Passkey` once (reused automatically when adding further stops).
  2. **Stop number (4 digits):** Enter a 4-digit stop ID (with a quick link to look up stops on [Navega por Madrid](https://navegapormadrid.emtmadrid.es/app/#r)).
  3. **Stop confirmation:** Verifies `{stop_id} - {stop_name} - {stop_address}` with two checkboxes (`confirm_yes` / `confirm_no`) so you can confirm or return to change the stop number.
  4. **Line selection:** Multi-select list formatted as `Línea {number} - Sentido {direction}` to pick one or more lines for that stop.
* **Per-line entities & naming:** Creates entities following the `{stop_id} - {stop_name} - {line_number} - {label}` naming pattern (for example, `2334 - Av. Palomeras - 57 - Coordenadas bus`), grouping state per `(stop, line)` context with device metadata and map coordinates (`lat`/`lon`) where supported.
* **Time formatting & out-of-service handling:** Formats arrival/wait times as `X min Y s` and displays `"Línea fuera de horario"` when no service or arrival data is available.

Thanks to [EMT Madrid MobilityLabs](https://mobilitylabs.emtmadrid.es/) for providing the data through its API and [documentation](https://apidocs.emtmadrid.es/).

### Prerequisites

To use the EMT MobilityLabs API you need to register on their [website](https://mobilitylabs.emtmadrid.es/) and obtain your account credentials (`email`, `password`), `X Client ID`, and `Passkey`. Make sure your account is activated before configuring the integration in Home Assistant.

### Installation

#### HACS installation

Click the badge above or follow these steps manually:

1. Open Home Assistant and go to **HACS** (Home Assistant Community Store).
2. In HACS, open the **Integrations** tab and click the three dots in the top right corner.
3. Select **Custom repositories**, enter your repository URL, and choose **Integration** as the category.
4. Search for **EMT Madrid** in HACS and click **Install**.
5. Restart Home Assistant.

#### Manual installation

1. Open your Home Assistant configuration directory (where `configuration.yaml` resides).
2. Create a `custom_components` directory if it does not already exist.
3. Inside `custom_components`, create a folder named `emt_madrid`.
4. Copy `__init__.py`, `config_flow.py`, `manifest.json`, `sensor.py`, and `translations/es.json` into `custom_components/emt_madrid/`.
5. Restart Home Assistant.

### Adding a stop in Home Assistant

1. Go to **Settings > Devices & services > + Add integration** and search for **EMT Madrid**.
2. Enter your **MobilityLabs Madrid** credentials on the first setup.
3. Enter the **4-digit stop number**, confirm the stop details (`Sí, esta es la parada` / `No, esta parada no es. Volver a buscar la parada`), and select one or more lines (`Línea X - Sentido Y`).

To track multiple stops or additional line combinations, repeat the **Add integration** flow for each stop.

### Sensors, status and attributes

Once configured, entities are created for each selected `(stop, line)` combination using the format:

`{stop_id} - {stop_name} - {line_number} - {label}`

#### Wait time & unavailable states

* **Arrival / wait time:** Formatted as `X min Y s` for upcoming buses.
* **No active service / missing data:** Text-based sensors report `"Línea fuera de horario"`.

#### Reference attributes exposed by stop/line data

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

---

## Español

# Plataforma de autobuses de la EMT de Madrid para Home Assistant

> [!important]
> **Aviso de bifurcación (fork):** Este proyecto es una bifurcación del repositorio original de EMT Madrid ([fermartv/emt_madrid](https://github.com/fermartv/emt_madrid)), adaptado a un flujo de configuración mediante interfaz (`ConfigFlow`) y con nombres y formatos de sensores actualizados para Home Assistant.

La información está proporcionada por la EMT a través de su API.

[![Añadir repositorio personalizado a HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=joseangelperezgarcia&repository=emt_madrid&category=integration)

### Qué hace y cómo funciona

Esta integración personalizada lleva a Home Assistant los datos en tiempo real de llegadas y líneas de autobuses de la EMT de Madrid sin necesidad de editar manualmente `configuration.yaml` ni `secrets.xml`.

* **Asistente de configuración en la interfaz (`ConfigFlow`):**
  1. **Credenciales de MobilityLabs Madrid:** Introduce tu correo electrónico, contraseña, `X Client ID` y `Passkey` una sola vez (se reutilizan automáticamente al añadir más paradas).
  2. **Número de parada (4 dígitos):** Introduce el ID de parada de 4 dígitos (con un enlace rápido para consultar paradas en [Navega por Madrid](https://navegapormadrid.emtmadrid.es/app/#r)).
  3. **Confirmación de parada:** Verifica `{stop_id} - {stop_name} - {stop_address}` con dos casillas (`confirm_yes` / `confirm_no`) para confirmar o volver a cambiar el número de parada.
  4. **Selección de líneas:** Lista de selección múltiple con formato `Línea {number} - Sentido {direction}` para elegir una o más líneas de esa parada.
* **Entidades y nombres por línea:** Crea entidades siguiendo el patrón `{stop_id} - {stop_name} - {line_number} - {label}` (por ejemplo, `2334 - Av. Palomeras - 57 - Coordenadas bus`), agrupando el estado por contexto `(parada, línea)` con metadatos de dispositivo y coordenadas para mapa (`lat`/`lon`) cuando estén disponibles.
* **Formato de tiempos y gestión fuera de servicio:** Formatea los tiempos de llegada/espera como `X min Y s` y muestra `"Línea fuera de horario"` cuando no hay servicio o datos de llegada disponibles.

Gracias a [EMT Madrid MobilityLabs](https://mobilitylabs.emtmadrid.es/) por proporcionar los datos a través de su API y su [documentación](https://apidocs.emtmadrid.es/).

### Requisitos previos

Para utilizar la API de EMT MobilityLabs debes registrarte en su [web](https://mobilitylabs.emtmadrid.es/) y obtener las credenciales de tu cuenta (`email`, `password`), `X Client ID` y `Passkey`. Asegúrate de que tu cuenta esté activada antes de configurar la integración en Home Assistant.

### Instalación

#### Instalación mediante HACS

Haz clic en el botón superior o sigue estos pasos manualmente:

1. Abre Home Assistant y ve a **HACS** (Home Assistant Community Store).
2. En HACS, abre la pestaña **Integrations** y haz clic en los tres puntos de la esquina superior derecha.
3. Selecciona **Custom repositories**, introduce la URL de este repositorio y elige **Integration** como categoría.
4. Busca **EMT Madrid** en HACS y haz clic en **Install**.
5. Reinicia Home Assistant.

#### Instalación manual

1. Abre el directorio de configuración de Home Assistant (donde se encuentra `configuration.yaml`).
2. Crea una carpeta `custom_components` si aún no existe.
3. Dentro de `custom_components`, crea una carpeta llamada `emt_madrid`.
4. Copia `__init__.py`, `config_flow.py`, `manifest.json`, `sensor.py` y `translations/es.json` en `custom_components/emt_madrid/`.
5. Reinicia Home Assistant.

### Añadir una parada en Home Assistant

1. Ve a **Ajustes > Dispositivos y servicios > + Añadir integración** y busca **EMT Madrid**.
2. Introduce tus credenciales de **MobilityLabs Madrid** en la primera configuración.
3. Introduce el **número de parada de 4 dígitos**, confirma los datos de la parada (`Sí, esta es la parada` / `No, esta parada no es. Volver a buscar la parada`) y selecciona una o más líneas (`Línea X - Sentido Y`).

Para seguir varias paradas o combinaciones de líneas adicionales, repite el flujo **Añadir integración** por cada parada.

### Sensores, estados y atributos

Una vez configurada, se crean entidades para cada combinación `(parada, línea)` seleccionada con el formato:

`{stop_id} - {stop_name} - {line_number} - {label}`

#### Tiempos de espera y estados no disponibles

* **Tiempo de llegada / espera:** Formateado como `X min Y s` para los próximos autobuses.
* **Sin servicio activo / sin datos:** Los sensores de texto muestran `"Línea fuera de horario"`.

#### Atributos de referencia expuestos por los datos de parada/línea

| Atributo | Tipo | Descripción |
|-----------|------|-------------|
| `stop_id` | int | ID de la parada de autobús configurada. |
| `stop_name` | string | Nombre de la parada según la EMT. |
| `stop_address` | string | Dirección de la parada según la EMT. |
| `line` | string | Número de línea de autobús. |
| `destination` | string | Última parada / destino de la línea. |
| `origin` | string | Primera parada / origen de la línea. |
| `start_time` | string | Hora de salida del primer autobús desde la cabecera. |
| `end_time` | string | Hora de salida del último autobús desde la cabecera. |
| `max_frequency` | int | Frecuencia máxima de la línea. |
| `min_frequency` | int | Frecuencia mínima de la línea. |
| `distance` | int | Distancia (en metros) del próximo autobús hasta la parada. |
| `bus_latitude` | float | Latitud del próximo autobús (para visualización en mapa). |
| `bus_longitude` | float | Longitud del próximo autobús (para visualización en mapa). |
| `bus_id` | int | Identificador del próximo autobús. |
| `bus_distance` | int | Distancia (en metros) del autobús hasta la parada. |
| `bus_estimate_seconds` | int | Tiempo estimado de llegada en segundos para el próximo autobús. |
