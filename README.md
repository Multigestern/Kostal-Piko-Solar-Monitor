# Solar Monitor

Home Assistant Custom Component fuer KOSTAL PIKO Wechselrichter mit Akku-Unterstuetzung.

Die Integration liest die festen XML-Endpunkte des Wechselrichters aus und stellt die wichtigsten Werte fuer Dashboard und Energy Dashboard als Sensoren bereit. Ziel ist eine moeglichst einfache Einrichtung: in der UI nur die IP-Adresse eintragen, Rest passiert automatisch.

## Funktionen

- Einrichtung ueber Home Assistant UI per Host/IP
- YAML-Unterstuetzung fuer einfache Setups
- Automatische Nutzung von `/all.xml` und `/measurements.xml`
- PV-, Netz-, Verbrauchs- und Akku-Sensoren
- Akku-Ladestand als Prozent-Sensor
- Abgeleitete Leistungs-Sensoren fuer Laden, Entladen, Netzbezug und Netzeinspeisung
- Eingebaute Energiezaehler in kWh fuer das Energy Dashboard
- Gruppierung der Sensoren unter einem gemeinsamen Home-Assistant-Device

## Voraussetzungen

- Home Assistant mit `custom_components`
- Netzwerkzugriff auf den Wechselrichter
- KOSTAL PIKO mit erreichbarem Webinterface

## Installation

Die Dateien gehoeren nach:

```text
config/custom_components/solar_monitor/
```

Mindestens diese Dateien werden benoetigt:

- `__init__.py`
- `config_flow.py`
- `const.py`
- `manifest.json`
- `sensor.py`
- `strings.json`

Danach Home Assistant neu starten.

## Einrichtung ueber die UI

1. In Home Assistant `Einstellungen -> Geraete und Dienste -> Integration hinzufuegen` oeffnen.
2. `Solar Monitor` auswaehlen.
3. IP-Adresse oder Hostnamen des Wechselrichters eintragen, z. B. `10.0.67.81`.
4. Optional einen eigenen Anzeigenamen setzen.

Die Integration prueft die Verbindung ueber `http://<host>/all.xml`.

## YAML-Konfiguration

Falls die Einrichtung lieber ueber `configuration.yaml` erfolgen soll:

```yaml
sensor:
	- platform: solar_monitor
		host: 10.0.67.81
		device_name: "PIKO 4.6-2 MP plus"
```

Die XML-URLs muessen nicht explizit angegeben werden, da sie im Code fest hinterlegt sind.

## Wichtige Sensoren

### Direkte Messwerte vom Wechselrichter

- `..._ac_power`
- `..._ac_current`
- `..._gridpower`
- `..._gridconsumedpower`
- `..._gridinjectedpower`
- `..._ownconsumedpower`
- `..._bms_bat_soc`
- `..._bms_bat_power`
- `..._produced_yield`

### Abgeleitete Sensoren

- `..._battery_state_of_charge`
- `..._battery_charging_power`
- `..._battery_discharging_power`
- `..._grid_import_power`
- `..._grid_export_power`
- `..._solar_production_power`
- `..._house_consumption_power`

### Energiezaehler fuer das Energy Dashboard

- `..._battery_charging_energy`
- `..._battery_discharging_energy`
- `..._grid_import_energy`
- `..._grid_export_energy`
- `..._solar_production_energy`
- `..._house_consumption_energy`

## Energy Dashboard

Fuer ein typisches Setup koennen diese Sensoren verwendet werden:

- Solarproduktion: `..._solar_production_energy`
- Netzbezug: `..._grid_import_energy`
- Netzeinspeisung: `..._grid_export_energy`
- Akku geladen: `..._battery_charging_energy`
- Akku entladen: `..._battery_discharging_energy`

Der aktuelle Akkuladestand ist ueber `..._battery_state_of_charge` sichtbar.

## Funktionsweise

Die Integration liest die XML-Daten des Wechselrichters zyklisch aus und erstellt daraus:

- direkte Rohsensoren aus den gelieferten Messwerten
- abgeleitete Leistungssensoren fuer Akkufluss, Netzfluss und Hausverbrauch
- fortlaufende Energiezaehler auf Basis der Leistungssensoren

Die Sensoren sind so klassifiziert, dass Home Assistant sie moeglichst direkt fuer Dashboards und das Energy Dashboard verwenden kann.

## Entwicklung

Fuer lokale Entwicklung oder statische Pruefung kann ein Python-Environment genutzt werden.

Abhaengigkeiten installieren:

```bash
pip install -r requirements.txt
```

In `requirements.txt` sind bewusst nur die direkt benoetigten Pakete enthalten:

- `homeassistant`
- `requests`
- `voluptuous`

## Grenzen und Hinweise

- Die Integration ist aktuell fuer KOSTAL PIKO-Modelle mit festen XML-Endpunkten ausgelegt.
- Einige Werte wie Hausverbrauch koennen aus anderen Messpunkten approximiert werden, wenn der Wechselrichter nicht alle Felder liefert.
- Die Richtung von Batterie-Leistung basiert auf dem vom Geraet gemeldeten Vorzeichen. Falls ein Modell das umgekehrt liefert, muss die Ableitungslogik angepasst werden.

## Projektziel

Dieses Projekt soll eine einfach nutzbare Home-Assistant-Integration fuer eine KOSTAL-PV-Anlage mit Akku sein, ohne dass fuer die Grundeinrichtung Templates oder manuelle URL-Konfiguration noetig sind.
