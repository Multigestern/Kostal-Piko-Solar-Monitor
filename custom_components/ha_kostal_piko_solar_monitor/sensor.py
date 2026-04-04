import logging
import requests
import xml.etree.ElementTree as ET
from datetime import timedelta
from dataclasses import dataclass
import re
from homeassistant.util import dt as dt_util

from homeassistant.components.sensor import SensorEntity, SensorStateClass, SensorDeviceClass
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import Throttle
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.config_entries import ConfigEntry

from .const import (
    ALL_XML_PATH,
    CONF_DEVICE_NAME,
    CONF_HOST,
    CONF_MEASUREMENTS_URL,
    CONF_URL,
    DEFAULT_NAME,
    DOMAIN,
    MEASUREMENTS_XML_PATH,
)

_LOGGER = logging.getLogger(__name__)

MIN_TIME_BETWEEN_UPDATES = timedelta(seconds=10)


MEASUREMENT_TYPE_DEVICE_CLASS = {
    "AC_Power": SensorDeviceClass.POWER,
    "AC_Power_fast": SensorDeviceClass.POWER,
    "GridPower": SensorDeviceClass.POWER,
    "GridConsumedPower": SensorDeviceClass.POWER,
    "GridInjectedPower": SensorDeviceClass.POWER,
    "OwnConsumedPower": SensorDeviceClass.POWER,
    "BDC_BAT_Power": SensorDeviceClass.POWER,
    "BMS_BAT_Power": SensorDeviceClass.POWER,
    "AC_Voltage": SensorDeviceClass.VOLTAGE,
    "BDC_BAT_Voltage": SensorDeviceClass.VOLTAGE,
    "BMS_BAT_Voltage": SensorDeviceClass.VOLTAGE,
    "DC_Voltage": SensorDeviceClass.VOLTAGE,
    "LINK_Voltage": SensorDeviceClass.VOLTAGE,
    "BDC_LINK_Voltage": SensorDeviceClass.VOLTAGE,
    "AC_Current": SensorDeviceClass.CURRENT,
    "BDC_BAT_Current": SensorDeviceClass.CURRENT,
    "BMS_BAT_Current": SensorDeviceClass.CURRENT,
    "DC_Current": SensorDeviceClass.CURRENT,
    "AC_Frequency": SensorDeviceClass.FREQUENCY,
    "BMS_BAT_SoC": SensorDeviceClass.BATTERY,
}

MEASUREMENT_TYPE_STATE_CLASS = {
    "AC_Power": SensorStateClass.MEASUREMENT,
    "AC_Power_fast": SensorStateClass.MEASUREMENT,
    "GridPower": SensorStateClass.MEASUREMENT,
    "GridConsumedPower": SensorStateClass.MEASUREMENT,
    "GridInjectedPower": SensorStateClass.MEASUREMENT,
    "OwnConsumedPower": SensorStateClass.MEASUREMENT,
    "BDC_BAT_Power": SensorStateClass.MEASUREMENT,
    "BMS_BAT_Power": SensorStateClass.MEASUREMENT,
    "AC_Voltage": SensorStateClass.MEASUREMENT,
    "BDC_BAT_Voltage": SensorStateClass.MEASUREMENT,
    "BMS_BAT_Voltage": SensorStateClass.MEASUREMENT,
    "DC_Voltage": SensorStateClass.MEASUREMENT,
    "LINK_Voltage": SensorStateClass.MEASUREMENT,
    "BDC_LINK_Voltage": SensorStateClass.MEASUREMENT,
    "AC_Current": SensorStateClass.MEASUREMENT,
    "BDC_BAT_Current": SensorStateClass.MEASUREMENT,
    "BMS_BAT_Current": SensorStateClass.MEASUREMENT,
    "DC_Current": SensorStateClass.MEASUREMENT,
    "AC_Frequency": SensorStateClass.MEASUREMENT,
    "BMS_BAT_SoC": SensorStateClass.MEASUREMENT,
    "EnergyExported": SensorStateClass.TOTAL_INCREASING,
    "EnergyImported": SensorStateClass.TOTAL_INCREASING,
}

DERIVED_SENSOR_UNITS = {
    "BatteryStateOfCharge": "%",
    "BatteryChargingPower": "W",
    "BatteryDischargingPower": "W",
    "GridImportPower": "W",
    "GridExportPower": "W",
    "SolarProductionPower": "W",
    "HouseConsumptionPower": "W",
    "BatteryChargingEnergy": "kWh",
    "BatteryDischargingEnergy": "kWh",
    "GridImportEnergy": "kWh",
    "GridExportEnergy": "kWh",
    "SolarProductionEnergy": "kWh",
    "HouseConsumptionEnergy": "kWh",
}

DERIVED_SENSOR_DEVICE_CLASS = {
    "BatteryStateOfCharge": SensorDeviceClass.BATTERY,
    "BatteryChargingPower": SensorDeviceClass.POWER,
    "BatteryDischargingPower": SensorDeviceClass.POWER,
    "GridImportPower": SensorDeviceClass.POWER,
    "GridExportPower": SensorDeviceClass.POWER,
    "SolarProductionPower": SensorDeviceClass.POWER,
    "HouseConsumptionPower": SensorDeviceClass.POWER,
    "BatteryChargingEnergy": SensorDeviceClass.ENERGY,
    "BatteryDischargingEnergy": SensorDeviceClass.ENERGY,
    "GridImportEnergy": SensorDeviceClass.ENERGY,
    "GridExportEnergy": SensorDeviceClass.ENERGY,
    "SolarProductionEnergy": SensorDeviceClass.ENERGY,
    "HouseConsumptionEnergy": SensorDeviceClass.ENERGY,
}

DERIVED_SENSOR_STATE_CLASS = {
    "BatteryStateOfCharge": SensorStateClass.MEASUREMENT,
    "BatteryChargingPower": SensorStateClass.MEASUREMENT,
    "BatteryDischargingPower": SensorStateClass.MEASUREMENT,
    "GridImportPower": SensorStateClass.MEASUREMENT,
    "GridExportPower": SensorStateClass.MEASUREMENT,
    "SolarProductionPower": SensorStateClass.MEASUREMENT,
    "HouseConsumptionPower": SensorStateClass.MEASUREMENT,
    "BatteryChargingEnergy": SensorStateClass.TOTAL_INCREASING,
    "BatteryDischargingEnergy": SensorStateClass.TOTAL_INCREASING,
    "GridImportEnergy": SensorStateClass.TOTAL_INCREASING,
    "GridExportEnergy": SensorStateClass.TOTAL_INCREASING,
    "SolarProductionEnergy": SensorStateClass.TOTAL_INCREASING,
    "HouseConsumptionEnergy": SensorStateClass.TOTAL_INCREASING,
}

FRIENDLY_MEASUREMENT_NAMES = {
    # Inverter raw values
    "AC_Power": "PV AC Power",
    "AC_Power_fast": "PV AC Power (fast)",
    "AC_Current": "AC Current",
    "AC_Voltage": "AC Voltage",
    "AC_Frequency": "Grid Frequency",
    "DC_Current": "DC Current",
    "DC_Voltage": "DC Voltage",
    "Derating": "Power Limiting",
    "GridPower": "Grid Power",
    "GridConsumedPower": "Grid Import Power",
    "GridInjectedPower": "Grid Export Power",
    "OwnConsumedPower": "Self-Consumption Power",
    "BMS_BAT_SoC": "Battery State of Charge (BMS)",
    "BMS_BAT_Power": "Battery Power (BMS)",
    "BMS_BAT_Current": "Battery Current (BMS)",
    "BMS_BAT_Voltage": "Battery Voltage (BMS)",
    "BDC_BAT_Power": "Battery Power (BDC)",
    "BDC_BAT_Current": "Battery Current (BDC)",
    "BDC_BAT_Voltage": "Battery Voltage (BDC)",
    "Produced_Yield": "Yield",
    "Produced_Total_Yield": "Total Yield",
    # Derived values
    "BatteryStateOfCharge": "Battery State of Charge",
    "BatteryChargingPower": "Battery Charging Power",
    "BatteryDischargingPower": "Battery Discharging Power",
    "GridImportPower": "Grid Import Power",
    "GridExportPower": "Grid Export Power",
    "SolarProductionPower": "Solar Production Power",
    "HouseConsumptionPower": "House Consumption Power",
    "BatteryChargingEnergy": "Battery Charging Energy",
    "BatteryDischargingEnergy": "Battery Discharging Energy",
    "GridImportEnergy": "Grid Import Energy",
    "GridExportEnergy": "Grid Export Energy",
    "SolarProductionEnergy": "Solar Production Energy",
    "HouseConsumptionEnergy": "House Consumption Energy",
}


@dataclass
class MeasurementMetadata:
    unit: str | None = None


@dataclass
class DeviceMetadata:
    name: str | None = None
    serial_number: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    sw_version: str | None = None
    hw_version: str | None = None


def _safe_float(value):
    if value in (None, "", "nan"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_host(host: str | None) -> str | None:
    if not host:
        return None
    host = host.strip()
    host = re.sub(r"^https?://", "", host)
    return host.rstrip("/")


def _build_urls(host: str | None, url: str | None, measurements_url: str | None) -> list[str]:
    if host:
        normalized_host = _normalize_host(host)
        return [
            f"http://{normalized_host}{ALL_XML_PATH}",
            f"http://{normalized_host}{MEASUREMENTS_XML_PATH}",
        ]

    urls = []
    if url:
        urls.append(url)
    if measurements_url:
        urls.append(measurements_url)
    return urls


def setup_platform(hass, config, add_entities, discovery_info=None):
    """Set up the sensor platform."""
    host = config.get(CONF_HOST)
    url = config.get(CONF_URL)
    measurements_url = config.get(CONF_MEASUREMENTS_URL)
    device_name = config.get(CONF_DEVICE_NAME)

    _setup_entities(host, url, measurements_url, device_name, add_entities, instance_id="yaml")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback):
    """Set up sensors from config entry."""
    host = entry.data.get(CONF_HOST)
    url = entry.data.get(CONF_URL)
    measurements_url = entry.data.get(CONF_MEASUREMENTS_URL)
    device_name = entry.data.get(CONF_DEVICE_NAME)

    urls = _build_urls(host, url, measurements_url)
    data = SolarMonitorData(urls, instance_id=entry.entry_id)
    await hass.async_add_executor_job(data.update)

    sensors = _create_entities(data, device_name)
    # Data was already fetched via executor, avoid immediate refresh in event loop.
    async_add_entities(sensors, False)


def _setup_entities(host, url, measurements_url, device_name, add_entities, instance_id):
    """Create all entities for one inverter."""

    urls = _build_urls(host, url, measurements_url)

    data = SolarMonitorData(urls, instance_id=instance_id)
    data.update()  # Load initial data

    sensors = _create_entities(data, device_name)

    add_entities(sensors, True)


def _create_entities(data, device_name):
    """Build entity list for one inverter instance."""

    resolved_device_name = device_name or data.device_name or DEFAULT_NAME

    sensors = []
    for measurement in data.measurements:
        if measurement in DERIVED_SENSOR_UNITS:
            continue
        sensors.append(SolarSensor(data, resolved_device_name, measurement))

    # Derived power flow sensors for easier dashboards.
    for derived_key in [
        "BatteryStateOfCharge",
        "BatteryChargingPower",
        "BatteryDischargingPower",
        "GridImportPower",
        "GridExportPower",
        "SolarProductionPower",
        "HouseConsumptionPower",
    ]:
        sensors.append(SolarSensor(data, resolved_device_name, derived_key))

    # Built-in energy counters from power values for Energy Dashboard.
    sensors.append(AccumulatedEnergySensor(data, resolved_device_name, "BatteryChargingPower", "BatteryChargingEnergy"))
    sensors.append(AccumulatedEnergySensor(data, resolved_device_name, "BatteryDischargingPower", "BatteryDischargingEnergy"))
    sensors.append(AccumulatedEnergySensor(data, resolved_device_name, "GridImportPower", "GridImportEnergy"))
    sensors.append(AccumulatedEnergySensor(data, resolved_device_name, "GridExportPower", "GridExportEnergy"))
    sensors.append(AccumulatedEnergySensor(data, resolved_device_name, "SolarProductionPower", "SolarProductionEnergy"))
    sensors.append(AccumulatedEnergySensor(data, resolved_device_name, "HouseConsumptionPower", "HouseConsumptionEnergy"))
    return sensors


class SolarMonitorData:
    """Fetch data from the Solar Monitor API."""

    def __init__(self, urls, instance_id):
        self._urls = [u for u in urls if u]
        self.instance_id = instance_id
        self._session = requests.Session()
        self.measurements = {}
        self.metadata = {}
        self.device_name = None
        self.device = DeviceMetadata()
        # +1 means positive battery power is charging, -1 means discharging.
        self._battery_power_sign = 1
        self._last_battery_soc = None
        self.last_source_url = None
        self.last_update_success = False

    @staticmethod
    def _parse_device_metadata(device: ET.Element) -> DeviceMetadata:
        software_versions = []
        versions = device.find("Versions")
        if versions is not None:
            for software in versions.findall("Software"):
                software_device = software.attrib.get("Device")
                software_name = software.attrib.get("Name")
                version = software.attrib.get("Version")
                if software_device and software_name and version:
                    software_versions.append(f"{software_device} {software_name} {version}")

        hw_versions = []
        if versions is not None:
            for hardware in versions.findall("Hardware"):
                hardware_device = hardware.attrib.get("Device")
                version = hardware.attrib.get("Version")
                if hardware_device and version:
                    hw_versions.append(f"{hardware_device} {version}")

        return DeviceMetadata(
            name=device.attrib.get("Name"),
            serial_number=device.attrib.get("Serial") or device.attrib.get("OEMSerial"),
            manufacturer="KOSTAL",
            model=device.attrib.get("Name") or device.attrib.get("Type"),
            sw_version=", ".join(software_versions) if software_versions else None,
            hw_version=", ".join(hw_versions) if hw_versions else None,
        )

    def _derive_measurements(self, raw_measurements):
        derived = {}

        battery_soc = _safe_float(raw_measurements.get("BMS_BAT_SoC"))
        if battery_soc is not None:
            derived["BatteryStateOfCharge"] = battery_soc

        bms_power = _safe_float(raw_measurements.get("BMS_BAT_Power"))
        if bms_power is None:
            bms_power = _safe_float(raw_measurements.get("BDC_BAT_Power"))
        if bms_power is not None:
            if battery_soc is not None and self._last_battery_soc is not None:
                soc_delta = battery_soc - self._last_battery_soc
                # Update sign only when trend and power are meaningful.
                if abs(soc_delta) >= 0.05 and abs(bms_power) >= 20:
                    if soc_delta < 0:
                        self._battery_power_sign = -1 if bms_power > 0 else 1
                    else:
                        self._battery_power_sign = 1 if bms_power > 0 else -1

            normalized_battery_power = bms_power * self._battery_power_sign
            derived["BatteryChargingPower"] = max(normalized_battery_power, 0.0)
            derived["BatteryDischargingPower"] = max(-normalized_battery_power, 0.0)

        if battery_soc is not None:
            self._last_battery_soc = battery_soc

        grid_consumed = _safe_float(raw_measurements.get("GridConsumedPower"))
        grid_injected = _safe_float(raw_measurements.get("GridInjectedPower"))
        grid_power = _safe_float(raw_measurements.get("GridPower"))

        if grid_consumed is not None:
            derived["GridImportPower"] = max(grid_consumed, 0.0)
        if grid_injected is not None:
            derived["GridExportPower"] = max(grid_injected, 0.0)

        # Fallback if dedicated import/export channels are empty.
        if grid_power is not None:
            derived.setdefault("GridImportPower", max(grid_power, 0.0))
            derived.setdefault("GridExportPower", max(-grid_power, 0.0))

        ac_power = _safe_float(raw_measurements.get("AC_Power"))
        if ac_power is None:
            ac_power = _safe_float(raw_measurements.get("AC_Power_fast"))
        if ac_power is not None:
            derived["SolarProductionPower"] = max(ac_power, 0.0)

        own_consumed = _safe_float(raw_measurements.get("OwnConsumedPower"))
        if own_consumed is not None:
            derived["HouseConsumptionPower"] = max(own_consumed, 0.0)
        elif derived.get("SolarProductionPower") is not None and derived.get("GridImportPower") is not None and derived.get("GridExportPower") is not None:
            # Approximation when OwnConsumedPower is not provided.
            derived["HouseConsumptionPower"] = max(
                derived["SolarProductionPower"] + derived["GridImportPower"] - derived["GridExportPower"],
                0.0,
            )

        return derived

    @staticmethod
    def _to_float(value: str | None):
        if value in (None, "", "nan"):
            return None
        try:
            return float(value)
        except ValueError:
            return None

    @Throttle(MIN_TIME_BETWEEN_UPDATES)
    def update(self):
        self.last_update_success = False

        for url in self._urls:
            try:
                response = self._session.get(url, timeout=8)
            except requests.exceptions.RequestException as ex:
                _LOGGER.warning("Error fetching data from %s: %s", url, ex)
                continue

            if response.status_code != 200:
                _LOGGER.warning("Error fetching data from %s, status code: %s", url, response.status_code)
                continue

            try:
                root = ET.fromstring(response.text)
            except ET.ParseError as ex:
                _LOGGER.warning("Error parsing XML from %s: %s", url, ex)
                continue

            device = root.find("Device")
            if device is None:
                _LOGGER.warning("No 'Device' section found in XML from %s.", url)
                continue

            self.device_name = device.attrib.get("Name") or self.device_name
            self.device = self._parse_device_metadata(device)

            parsed_measurements = {}
            parsed_metadata = {}

            measurements = device.find("Measurements")
            if measurements is not None:
                for measurement in measurements.findall("Measurement"):
                    measurement_type = measurement.attrib.get("Type")
                    if not measurement_type:
                        continue

                    unit = measurement.attrib.get("Unit")
                    value = self._to_float(measurement.attrib.get("Value"))

                    parsed_measurements[measurement_type] = value
                    parsed_metadata[measurement_type] = MeasurementMetadata(unit=unit)

            yields = device.find("Yields")
            if yields is not None:
                for yield_elem in yields.findall("Yield"):
                    yield_type = yield_elem.attrib.get("Type")
                    slot = yield_elem.attrib.get("Slot")
                    unit = yield_elem.attrib.get("Unit")
                    value_elem = yield_elem.find("YieldValue")

                    if not yield_type or value_elem is None:
                        continue

                    value = self._to_float(value_elem.attrib.get("Value"))
                    output_unit = unit
                    if value is not None and unit == "Wh":
                        value = value / 1000
                        output_unit = "kWh"

                    key = f"{yield_type}_Yield"
                    parsed_measurements[key] = value
                    parsed_metadata[key] = MeasurementMetadata(unit=output_unit)

                    if slot:
                        slot_key = f"{yield_type}_{slot}_Yield"
                        parsed_measurements[slot_key] = value
                        parsed_metadata[slot_key] = MeasurementMetadata(unit=output_unit)

            self.measurements = parsed_measurements
            derived = self._derive_measurements(parsed_measurements)
            self.measurements.update(derived)
            self.metadata = parsed_metadata
            for key in derived:
                self.metadata[key] = MeasurementMetadata(unit=DERIVED_SENSOR_UNITS.get(key))
            self.last_source_url = url
            self.last_update_success = True
            return

        _LOGGER.error("Could not fetch valid solar monitor data from any configured URL.")


def _slugify(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    return re.sub(r"[^a-z0-9_]+", "_", text.lower()).strip("_")


def _friendly_measurement_name(measurement_type: str) -> str:
    if measurement_type in FRIENDLY_MEASUREMENT_NAMES:
        return FRIENDLY_MEASUREMENT_NAMES[measurement_type]
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", measurement_type)
    return text.replace("_", " ")


class SolarSensor(SensorEntity):
    """Representation of a solar sensor."""

    def __init__(self, data, device_name, measurement_type):
        self._data = data
        self._device_name = device_name
        self._measurement_type = measurement_type

    @property
    def device_info(self):
        identifier = self._data.device.serial_number or self._device_name
        info = DeviceInfo(
            identifiers={(DOMAIN, _slugify(identifier))},
            name=self._device_name,
            manufacturer=self._data.device.manufacturer,
            model=self._data.device.model,
            serial_number=self._data.device.serial_number,
            sw_version=self._data.device.sw_version,
            hw_version=self._data.device.hw_version,
        )
        return info

    @property
    def available(self):
        return self._data.last_update_success

    @property
    def unique_id(self) -> str:
        return f"{_slugify(self.instance_namespace)}_{_slugify(self._device_name)}_{_slugify(self._measurement_type)}"

    @property
    def instance_namespace(self) -> str:
        return self._data.instance_id or "default"

    @property
    def name(self) -> str:
        return f"{self._device_name} {_friendly_measurement_name(self._measurement_type)}"

    @property
    def state(self):
        return self._data.measurements.get(self._measurement_type)

    @property
    def unit_of_measurement(self):
        metadata = self._data.metadata.get(self._measurement_type)
        unit = metadata.unit if metadata else None
        if unit == "Wh":
            return "kWh"
        return unit

    @property
    def device_class(self):
        if self._measurement_type in ["EnergyExported", "EnergyImported"] or self._measurement_type.endswith("_Yield"):
            return SensorDeviceClass.ENERGY
        return DERIVED_SENSOR_DEVICE_CLASS.get(self._measurement_type) or MEASUREMENT_TYPE_DEVICE_CLASS.get(self._measurement_type)

    @property
    def state_class(self):
        if self._measurement_type in ["EnergyExported", "EnergyImported"] or self._measurement_type.endswith("_Yield"):
            return SensorStateClass.TOTAL_INCREASING
        return DERIVED_SENSOR_STATE_CLASS.get(self._measurement_type) or MEASUREMENT_TYPE_STATE_CLASS.get(self._measurement_type)

    @property
    def extra_state_attributes(self):
        return {
            "measurement_type": self._measurement_type,
            "source_url": self._data.last_source_url,
        }

    def update(self):
        self._data.update()


class AccumulatedEnergySensor(SolarSensor, RestoreEntity):
    """Integrates a power sensor (W) to cumulative energy (kWh)."""

    def __init__(self, data, device_name, power_measurement_type, energy_measurement_type):
        super().__init__(data, device_name, energy_measurement_type)
        self._power_measurement_type = power_measurement_type
        self._energy_state = 0.0
        self._last_timestamp = None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None:
            restored = _safe_float(last_state.state)
            if restored is not None:
                self._energy_state = max(restored, 0.0)

    @property
    def state(self):
        return round(self._energy_state, 5)

    @property
    def unit_of_measurement(self):
        return "kWh"

    @property
    def device_class(self):
        return SensorDeviceClass.ENERGY

    @property
    def state_class(self):
        return SensorStateClass.TOTAL_INCREASING

    def update(self):
        self._data.update()
        now = dt_util.utcnow()

        power_w = _safe_float(self._data.measurements.get(self._power_measurement_type))
        if power_w is None:
            self._last_timestamp = now
            return

        if self._last_timestamp is None:
            self._last_timestamp = now
            return

        elapsed_seconds = (now - self._last_timestamp).total_seconds()
        self._last_timestamp = now

        if elapsed_seconds <= 0:
            return

        delta_kwh = (max(power_w, 0.0) * elapsed_seconds) / 3600000
        self._energy_state += delta_kwh