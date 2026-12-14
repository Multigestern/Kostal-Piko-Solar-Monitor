import re

from homeassistant.components.sensor import SensorEntity, SensorStateClass, SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_DEVICE_NAME, DEFAULT_NAME, DERIVED_SENSOR_UNITS, DOMAIN
from .coordinator import KostalPikoCoordinator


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

# Derived power sensors created unconditionally, since their values can
# become computable only after their raw inputs first appear (see the
# dynamic-discovery listener in async_setup_entry).
DERIVED_POWER_SENSOR_KEYS = [
    "BatteryStateOfCharge",
    "BatteryChargingPower",
    "BatteryDischargingPower",
    "GridImportPower",
    "GridExportPower",
    "SolarProductionPower",
    "HouseConsumptionPower",
]

# (power_measurement_type, energy_measurement_type) pairs integrated into
# cumulative kWh counters for the HA Energy Dashboard.
ACCUMULATED_ENERGY_SENSORS = [
    ("BatteryChargingPower", "BatteryChargingEnergy"),
    ("BatteryDischargingPower", "BatteryDischargingEnergy"),
    ("GridImportPower", "GridImportEnergy"),
    ("GridExportPower", "GridExportEnergy"),
    ("SolarProductionPower", "SolarProductionEnergy"),
    ("HouseConsumptionPower", "HouseConsumptionEnergy"),
]


def _safe_float(value):
    if value in (None, "", "nan"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _slugify(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    return re.sub(r"[^a-z0-9_]+", "_", text.lower()).strip("_")


def _friendly_measurement_name(measurement_type: str) -> str:
    if measurement_type in FRIENDLY_MEASUREMENT_NAMES:
        return FRIENDLY_MEASUREMENT_NAMES[measurement_type]
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", measurement_type)
    return text.replace("_", " ")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback):
    """Set up sensors from config entry."""
    coordinator: KostalPikoCoordinator = entry.runtime_data
    device_name = entry.data.get(CONF_DEVICE_NAME) or coordinator.data.device_name or DEFAULT_NAME

    known_keys: set[str] = set()
    sensors = _create_entities(coordinator, device_name, known_keys)
    async_add_entities(sensors)

    def _discover_new_measurements() -> None:
        """Add entities for measurement keys seen for the first time.

        Sensors used to be fixed at whatever keys the very first poll
        happened to contain, so a key only present later (e.g. absent at
        night, or only reported once a feature is active) never got an
        entity. This keeps adding entities for new keys as they appear.
        """
        new_keys = set(coordinator.data.measurements) - known_keys - set(DERIVED_SENSOR_UNITS)
        if not new_keys:
            return
        known_keys.update(new_keys)
        async_add_entities(SolarSensor(coordinator, device_name, key) for key in new_keys)

    entry.async_on_unload(coordinator.async_add_listener(_discover_new_measurements))


def _create_entities(coordinator: KostalPikoCoordinator, device_name: str, known_keys: set[str]) -> list:
    """Build the initial entity list for one inverter instance."""

    sensors = []
    for measurement in coordinator.data.measurements:
        if measurement in DERIVED_SENSOR_UNITS:
            continue
        known_keys.add(measurement)
        sensors.append(SolarSensor(coordinator, device_name, measurement))

    # Derived power flow sensors for easier dashboards.
    for derived_key in DERIVED_POWER_SENSOR_KEYS:
        sensors.append(SolarSensor(coordinator, device_name, derived_key))

    # Built-in energy counters from power values for Energy Dashboard.
    for power_key, energy_key in ACCUMULATED_ENERGY_SENSORS:
        sensors.append(AccumulatedEnergySensor(coordinator, device_name, power_key, energy_key))

    return sensors


class SolarSensor(CoordinatorEntity[KostalPikoCoordinator], SensorEntity):
    """Representation of a solar sensor."""

    def __init__(self, coordinator: KostalPikoCoordinator, device_name: str, measurement_type: str):
        super().__init__(coordinator)
        self._device_name = device_name
        self._measurement_type = measurement_type

    @property
    def device_info(self):
        identifier = self.coordinator.data.device.serial_number or self._device_name
        return DeviceInfo(
            identifiers={(DOMAIN, _slugify(identifier))},
            name=self._device_name,
            manufacturer=self.coordinator.data.device.manufacturer,
            model=self.coordinator.data.device.model,
            serial_number=self.coordinator.data.device.serial_number,
            sw_version=self.coordinator.data.device.sw_version,
            hw_version=self.coordinator.data.device.hw_version,
        )

    @property
    def unique_id(self) -> str:
        return f"{_slugify(self.instance_namespace)}_{_slugify(self._device_name)}_{_slugify(self._measurement_type)}"

    @property
    def instance_namespace(self) -> str:
        # Must stay entry_id-based, never host/serial-based: changing this
        # would change every user's unique_id and lose entity history.
        return self.coordinator.config_entry.entry_id

    @property
    def name(self) -> str:
        return f"{self._device_name} {_friendly_measurement_name(self._measurement_type)}"

    @property
    def state(self):
        return self.coordinator.data.measurements.get(self._measurement_type)

    @property
    def unit_of_measurement(self):
        value = self.coordinator.data.measurements.get(self._measurement_type)
        if not isinstance(value, (int, float)):
            return None
        metadata = self.coordinator.data.metadata.get(self._measurement_type)
        unit = metadata.unit if metadata else None
        if unit == "Wh":
            return "kWh"
        return unit

    @property
    def device_class(self):
        value = self.coordinator.data.measurements.get(self._measurement_type)
        if not isinstance(value, (int, float)):
            return None
        if self._measurement_type in ["EnergyExported", "EnergyImported"] or self._measurement_type.endswith("_Yield"):
            return SensorDeviceClass.ENERGY
        return DERIVED_SENSOR_DEVICE_CLASS.get(self._measurement_type) or MEASUREMENT_TYPE_DEVICE_CLASS.get(self._measurement_type)

    @property
    def state_class(self):
        value = self.coordinator.data.measurements.get(self._measurement_type)
        if not isinstance(value, (int, float)):
            return None
        if self._measurement_type in ["EnergyExported", "EnergyImported"] or self._measurement_type.endswith("_Yield"):
            return SensorStateClass.TOTAL_INCREASING
        return DERIVED_SENSOR_STATE_CLASS.get(self._measurement_type) or MEASUREMENT_TYPE_STATE_CLASS.get(self._measurement_type)

    @property
    def extra_state_attributes(self):
        return {
            "measurement_type": self._measurement_type,
            "source_url": self.coordinator.data.last_source_url,
        }


class AccumulatedEnergySensor(SolarSensor, RestoreEntity):
    """Integrates a power sensor (W) to cumulative energy (kWh)."""

    def __init__(self, coordinator: KostalPikoCoordinator, device_name: str, power_measurement_type: str, energy_measurement_type: str):
        super().__init__(coordinator, device_name, energy_measurement_type)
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

    def _handle_coordinator_update(self) -> None:
        now = dt_util.utcnow()

        power_w = _safe_float(self.coordinator.data.measurements.get(self._power_measurement_type))
        if power_w is None:
            self._last_timestamp = now
            self.async_write_ha_state()
            return

        if self._last_timestamp is None:
            self._last_timestamp = now
            self.async_write_ha_state()
            return

        elapsed_seconds = (now - self._last_timestamp).total_seconds()
        self._last_timestamp = now

        if elapsed_seconds > 0:
            delta_kwh = (max(power_w, 0.0) * elapsed_seconds) / 3600000
            self._energy_state += delta_kwh

        self.async_write_ha_state()
