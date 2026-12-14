DOMAIN = "ha_kostal_piko_solar_monitor"

CONF_HOST = "host"
CONF_URL = "url"
CONF_MEASUREMENTS_URL = "measurements_url"
CONF_DEVICE_NAME = "device_name"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_NAME = "PIKO Solar"
DEFAULT_PORT = 80
ALL_XML_PATH = "/all.xml"
MEASUREMENTS_XML_PATH = "/measurements.xml"

DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 600
CONSECUTIVE_FAILURES_BEFORE_UNAVAILABLE = 3

# Keys produced by the coordinator's derived-measurement step, keyed to
# their unit. Shared between the coordinator (to tag metadata for derived
# values) and the sensor platform (to avoid creating a duplicate raw
# passthrough sensor for a key that is also produced as a derived sensor).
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