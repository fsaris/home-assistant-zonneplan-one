<!-- ha-marketplace:exclude-start -->
# Zonneplan integration for Home Assistant
![GitHub Release](https://img.shields.io/github/v/release/fsaris/home-assistant-zonneplan-one?style=for-the-badge)
![Active installations](https://badge.t-haber.de/badge/zonneplan_one?kill_cache=1)
[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg?style=for-the-badge)](https://hacs.xyz/)
![stability-stable](https://img.shields.io/badge/stability-stable-green.svg?style=for-the-badge&color=green)
![GitHub License](https://img.shields.io/github/license/fsaris/home-assistant-zonneplan-one?style=for-the-badge)

Unofficial integration for Zonneplan. This integration uses the official Zonneplan API to pull the same data available in the Zonneplan app into your Home Assistant instance.

- [Available devices/sensors](#available-devicessensors)
- [Installation](#installation)
- [Setup](#setup)
- [Setup Energy Dashboard](#setup-energy-dashboard)
- [Using full forecast in graphs, tables and/or automations (blueprints)](#using-full-forecast-in-graphs-tables-andor-automations)
- [Troubleshooting](#troubleshooting)
<!-- ha-marketplace:exclude-end -->

## Available devices/sensors
### Zonneplan

_Some generic/summary sensors_

- Solar panels _(available when you have 1 or more Zonneplan solar inverters)_
   - Yield today: `kWh` (combined yield of all Zonneplan solar inverters) _(can be used as entity on Energy Dashboard)_


- General energy values _(available when there is a Zonneplan Connect P1 reader)_

   - Electricity consumption today: `kWh` _(can be used as entity on Energy Dashboard)_
   - Electricity returned today: `kWh` _(can be used as entity on Energy Dashboard)_
   - Electricity returned this year: `kWh` _(all electricity returned to the grid since January 1st)_
   - Electricity delivery costs today: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery costs today (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery costs this month: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery costs this month (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery costs this year: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery costs this year (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production costs today: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production costs today (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production costs this month: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production costs this month (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production costs this year: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production costs this year (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery price per unit today: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery price per unit today (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery price per unit month: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery price per unit month (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery price per unit year: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity delivery price per unit year (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production price per unit today: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production price per unit today (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production price per unit month: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production price per unit month (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production price per unit year: `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Electricity production price per unit year (excl. tax): `€` _(when there is a Zonneplan Energy contract, default disabled)_
   - Gas consumption today: `m³` _(when a gas meter is registered in the P1 reader)_
   - Gas delivery costs today: `€` _(when there is a Zonneplan gas contract and a gas meter registered in the P1 reader, default disabled)_
   - Gas delivery costs today (excl. tax): `€` _(when there is a Zonneplan gas contract and a gas meter registered in the P1 reader, default disabled)_


- Daily energy supply costs _(available when there is a Zonneplan Energy contract)_

   These match the daily costs shown in the app, so they exclude battery trading.
   Production costs are the compensation for what you returned, as a positive number, like the month/year sensors below.

   These sensors only show the running value of today, they miss the last update of the day and do not build history.
   For the history use the [daily energy supply costs statistics](#daily-energy-supply-costs).
   They are fetched once per address, and only while at least one of these sensors is enabled.

   - Net delivery costs today `€` _(default disabled)_
   - Net delivery costs today (excl. tax) `€` _(default disabled)_
   - Net production costs today `€` _(default disabled)_
   - Net production costs today (excl. tax) `€` _(default disabled)_
   - Net electricity costs today `€` _(delivery minus production, default disabled)_
   - Net electricity costs today (excl. tax) `€` _(default disabled)_
   - Total usage costs today `€` _(the "Totaal verbruikskosten" of the app: electricity, gas and flex costs)_
   - Solar panels flex costs today `€` _(when there are Zonneplan solar panels, default disabled)_
   - Home battery flex costs today `€` _(when there is a Zonneplan battery, default disabled)_
   - Charge point flex costs today `€` _(when there is a Zonneplan charge point, default disabled)_

   The flex costs are the result of the dynamic control of that asset, in the sign of the API, like the "Netverdiensten" in the app: earnings are negative.


- Net values _(available when there is a Zonneplan Battery)_

   - Net delivery costs this month `€` _(default disabled)_
   - Net delivery costs this month (excl. tax) `€` _(default disabled)_
   - Net delivery costs this year `€` _(default disabled)_
   - Net delivery costs this year (excl. tax) `€` _(default disabled)_
   - Net production costs this month `€` _(default disabled)_
   - Net production costs this month (excl. tax) `€` _(default disabled)_
   - Net production costs this year `€` _(default disabled)_
   - Net production costs this year (excl. tax) `€` _(default disabled)_
   - Net delivery today `kWh`
   - Net delivery this month `kWh`
   - Net delivery this year `kWh`
   - Net production today `kWh`
   - Net production this month `kWh`
   - Net production this year `kWh`


### Zonneplan Connect (P1 reader)
_Sensors available if you have a Zonneplan Connect P1 reader_

- DSMR version _(default disabled)_
- Electricity consumption: `W`
- Electricity production: `W`
- Electricity average: `W` (average use over the last 5min)
- Electricity first measured: `date` _(default disabled)_
- Electricity last measured: `date`
- Electricity last measured production: `date`
- Gas first measured: `date` _(when a gas meter is registered in the P1 reader, default disabled)_
- Gas last measured: `date` _(when a gas meter is registered in the P1 reader)_
  - Note: Gas meter sensors are only available if gas was never measured or if the date is not older than 1 week.

### Zonneplan Energy Electricity contract related
_Sensors available if you have a Zonneplan Electricity contract._

- Current Zonneplan Electricity tariff: `€/kWh` _(**deprecated**, default disabled)_
    - The full Electricity forecast is available as a forecast attribute of this sensor
- Current hourly electricity tariff: `€/kWh`
    - The full hourly electricity tariff forecast is available as a forecast attribute of this sensor
- Current quarter hourly electricity tariff: `€/kWh`
    - The full quarter hourly electricity tariff forecast is available as a forecast attribute of this sensor
- Current return price: `€/kWh` _(estimated feed-in compensation excl. VAT; attributes `bonus_active`, `next_quarter`)_
    - The quarter hourly forecast also contains `return_price` and `return_price_base` per quarter, see [How the return price is estimated](#how-the-return-price-is-estimated)
- Current EPEX price: `€/kWh` _(excl. VAT EPEX for the current quarter: `(price_tax_excluded × 10⁻⁷ − 0.02) / 1.21`; attribute `next_quarter`)_
- Forecast electricity tariff hour 1-8: `€/kWh` _(**deprecated**, default disabled)_
- Forecast tariff group hour 1-8 _(**deprecated**, default disabled)_
- Current usage: `W` _(default disabled)_
- Current usage measured at: `date` _(default disabled)_
- Current tariff group _(**deprecated**, default disabled)_
- Cheapest hour today: `€/kWh` _(default disabled, attribute `details` hold timestamp and excl tax amount)_
- Most expensive hour today: `€/kWh` _(default disabled, attribute `details` hold timestamp and excl tax amount)_
- Cheapest quarter-hour today: `€/kWh` _(default disabled, attribute `details` hold timestamp and excl tax amount)_
- Most expensive quarter-hour today: `€/kWh` _(default disabled, attribute `details` hold timestamp and excl tax amount)_
- Cheapest hour tomorrow: `€/kWh` _(default disabled, unknown until tomorrow's prices are published, attribute `details` hold timestamp and excl tax amount)_
- Most expensive hour tomorrow: `€/kWh` _(default disabled, unknown until tomorrow's prices are published, attribute `details` hold timestamp and excl tax amount)_
- Cheapest quarter-hour tomorrow: `€/kWh` _(default disabled, unknown until tomorrow's prices are published, attribute `details` hold timestamp and excl tax amount)_
- Most expensive quarter-hour tomorrow: `€/kWh` _(default disabled, unknown until tomorrow's prices are published, attribute `details` hold timestamp and excl tax amount)_
- Tomorrow's electricity prices available: `on/off` _(default disabled, binary sensor, `on` once the hourly and quarter-hourly prices run until the end of tomorrow)_
- Sustainability score
- Status message _(default disabled)_
- Status tip
- Estimated costs this month: `€` _(default disabled, the estimate the app shows per month; attribute `forecast` holds the estimates of the next 12 months)_
- Estimated costs next month: `€` _(default disabled)_
- Estimated yearly costs: `€` _(default disabled, sum of the estimates of the next 12 months)_
- Monthly advance: `€` _(default disabled, your monthly advance/voorschot)_


### Zonneplan Energy Gas contract related:
_Sensors available if you have a Zonneplan Gas contract_

- Current Zonneplan Gas tariff: `€/m³`
- Next Zonneplan Gas tariff: `€/m³` _(default disabled)_

### Zonneplan Solar inverter
_Sensors available if you have a Zonneplan solar inverter_

- Yield total: `kWh`
- First measured: `date` _(default disabled)_
- Last measured value: `W`
- Last measured: `date`
- Powerplay enabled: `on/off` _(default disabled)_
- Powerplay/power limit active: `on/off` _(default disabled)_
- Powerplay total: `€` _(default disabled)_
- Powerplay today: `€` _(default disabled)_
- Installation Wp _(default disabled)_
- Panel Wp _(default disabled)_
- Panel count _(default disabled)_
- Inverter model name _(default disabled)_
- Inverter firmware version
- Module firmware version

### Zonneplan Charge point/Laadpaal
_Sensors available if you have a Zonneplan charge point/laadpaal_

- Charge point state
- Charge point model name _(default disabled)_
- Charge point power `W`
- Charge point energy delivered session `kWh`
- Charge point next schedule start `date`
- Charge point next schedule end `date`
- Charge point dynamic load balancing health _(default disabled)_
- Charge point connectivity state `on/off`
- Charge point can charge `on/off`
- Charge point can schedule `on/off`
- Charge point charging manually `on/off`
- Charge point charging automatically `on/off`
- Charge point plug and charge `on/off`
- Charge point overload protection active `on/off` _(default disabled)_
- Charge point session cost `€`
- Charge point cost total `€`
- Charge point flex result `€`
- Charge point session average costs `€/kWh`
- Charge point start mode _(default disabled)_
- Charge point dynamic load desired distance `km`
- Charge point dynamic load desired end time `datetime`
- Charge point session start time `datetime`
- Charge point session charged distance `km`
- Charge point dynamic charging enabled `on/off`
- Charge point dynamic charging flex enabled `on/off`
- Charge point dynamic charging flex suppressed `on/off` _(default disabled)_
- Charge on solar enabled `on/off`
- Buttons to start/stop charge
- Button to continue auto charging
  - Equivalent of _Automatisch laden voortzetten_ in the app. Stopping a manual charge suppresses
    automatic (Powerplay flex) charging until this is pressed, so the charge point will not pick up
    cheap/solar charging again on its own.
  - Only available while `Charge point dynamic charging flex suppressed` is on, mirroring the app.
- Configuration options to set the dynamic charge plan

  The plan will be set when a vehicle is selected, a desired distance or battery percentage is set and a desired end time is set.
  - Select vehicle
  - Desired distance `slider in: km`
  - Desired battery percentage `slider in: %`
  - Desired end time `datetime`
  - Button to reset/delete the dynamic charge plan


### Zonneplan Battery
_Sensors available if you have a Zonneplan Nexus battery_

- Average day: `€`
- Battery cycles
- Dynamic charging enabled `on/off`
- Battery state
- Host device model name _(default disabled)_
- Percentage `%`
- Power `W` _(default disabled)_
- Delivery today `kWh`
- Production today `kWh`
- Today `€`
- Total `€`
- Result this month `€`
- Result last month `€`
- Result this year `€`
- Result last year `€`
- Dynamic load balancing overload active `on/off`
- Dynamic load balancing enabled `on/off`
- Manual control enabled `on/off`
- Inverter state _(default disabled)_
- First measured `datetime` _(default disabled)_
- Last measured `datetime`
- Grid congestion active `on/off`
- Home optimization active `on/off`
- Home optimization enabled `on/off`
- Self consumption enabled `on/off`
- Control mode `home_optimization/dynamic_charging/self_consumption`
- Powerplay scenario `home_optimization/grid_optimization` _(default disabled)_
  - Attribute `powerplay` with the Powerplay periods of roughly the last 12 hours (`scenario`, `starts_at`, `ends_at`)
- Select to set control mode
- Max discharge power (Home optimization) `slider in: W`
- Max charge power (Home optimization) `slider in: W`

- When `Backup power` feature is available
  - Backup power usable capacity `Wh`
  - Backup power active `on/off`
  - Reserve discharge cutoff `slider in: Wh`


## Installation
<!-- ha-marketplace:exclude-start -->
### Install with HACS (recommended)

Ensure you have [HACS](https://hacs.xyz/) installed.

[![Direct link to Zonneplan in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=fsaris&repository=home-assistant-zonneplan-one)

Click the above My button or search HACS integrations for **Zonneplan**
<!-- ha-marketplace:exclude-end -->
1. Click `Install`
1. Restart Home Assistant
1. Continue with [setup](#setup)

<!-- ha-marketplace:exclude-start -->
### Install manually
<details>

1. Install this platform by creating a `custom_components` folder in the same folder as your configuration.yaml, if it doesn't already exist.
2. Create another folder `zonneplan_one` in the `custom_components` folder.
3. Copy all files from `custom_components/zonneplan_one` into the newly created `zonneplan_one` folder.
</details>
<!-- ha-marketplace:exclude-end -->

### Installing main/beta version using HACS
<details>

1. Go to `HACS` => `Integrations`
1. Click on the three dots icon in right bottom of the **Zonneplan** card
1. Click `Reinstall`
1. Make sure `Show beta versions` is checked
1. Select version `main` or the beta version you want to test
1. Click install and restart HA
</details>

## Setup
[![Open your Home Assistant instance and start setting up Zonneplan.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=zonneplan_one)
1. Click the above My button _(or navigate to `Configuration` -> `Integrations` -> `+ Add integration` and search for and select `Zonneplan ONE`)_
1. Enter you `emailaddress` you also use in the **Zonneplan** app
1. You will get an email to verify the login.
1. Click "Save"
1. Enjoy

## Setup Energy Dashboard
[![Open your Home Assistant instance and start setting up Energy sensors.](https://my.home-assistant.io/badges/config_energy.svg)](https://my.home-assistant.io/redirect/config_energy/)

#### Solar production
`Zonneplan Yield total` is what your panels produced

#### Grid consumption
`Stroom opgenomen uit het net` is what you used from the grid (`statistic_id` => `zonneplan_one:electricity_delivered_{connections_uuid}`)

#### Return to grid
`Stroom teruggeleverd aan het net` is what you returned to the grid (`statistic_id` => `zonneplan_one:electricity_produced__{connections_uuid}`)

#### Gas consumption
`Gas verbruik` is what you used from the gas grid (`statistic_id` => `zonneplan_one:gas_{connections_uuid}`)

_See [Fetching historical data for Electricity and Gas usage](#fetching-historical-data-for-electricity-and-gas-usage) how to fetch more historical data for these sensors._

#### Daily energy supply costs
When there is a Zonneplan Energy contract the costs shown in the app are available as statistics, with the final values of each day.
They are only collected while at least one of the [daily energy supply costs sensors](#available-devicessensors) is enabled:

- `Netto afname kosten` (`statistic_id` => `zonneplan_one:energy_supply_delivery_costs_{address_uuid}`)
- `Netto afname kosten (excl. btw)` (`statistic_id` => `zonneplan_one:energy_supply_delivery_costs_excl_tax_{address_uuid}`)
- `Netto teruglevering vergoeding` (`statistic_id` => `zonneplan_one:energy_supply_production_compensation_{address_uuid}`)
- `Netto teruglevering vergoeding (excl. btw)` (`statistic_id` => `zonneplan_one:energy_supply_production_compensation_excl_tax_{address_uuid}`)

Zonneplan only provides these costs per day, so the total of a day is stored at 00:00 of that day and they are only meaningful per day or longer, not per hour.

## How the return price is estimated

Zonneplan does not provide a return price through its API, so the integration derives one per quarter from the quarter hourly tariff. All values are in `€/kWh`, **excluding VAT and energy tax**.

- **EPEX** = `(price_tax_excluded × 10⁻⁷ − 0.02) / 1.21`
- **Surcharge** (inkoopvergoeding) = €0.0165 excl. VAT
- **Daylight** = the sun is up in De Bilt (KNMI times for the centre of the Netherlands) at any moment in the quarter

| Period                    | `return_price` (with bonus)                                                        | `return_price_base` (without bonus) |
|---------------------------|------------------------------------------------------------------------------------|-------------------------------------|
| Until 2027                | EPEX + surcharge, × 1.1 in daylight when EPEX + surcharge is positive              | EPEX + surcharge                    |
| 2027 – 2029, daylight     | EPEX + surcharge, × 1.1 when EPEX + surcharge is positive                          | EPEX                                |
| 2027 – 2029, no daylight  | EPEX                                                                               | EPEX                                |
| From 2030                 | as 2027 – 2029, without the minimum                                                | EPEX                                |

From 2027 until 2030 both values are raised to at least **50% of (EPEX + surcharge)** per quarter, unless the EPEX price is negative. With a negative EPEX price `return_price_base` is negative: you pay for the energy you return. In daylight the Zonnebonus is still added, so `return_price` can be positive when EPEX + surcharge is positive.

`bonus_active` is `true` when the 10% Zonnebonus is included in `return_price`.

**Which one to use?** Use `return_price` if you are sure you qualify for the Zonnebonus. Use `return_price_base` when you may have reached the annual limit of 7,500 kWh, and for energy returned from a Zonneplan home battery, which does not receive the Zonnebonus.

### Limitations

These are estimates, not invoice amounts:

- The annual 7,500 kWh limit and other personal bonus conditions are not tracked. The sensor `Electricity returned this year` is only an indication: it counts everything you return, including energy that does not count towards the limit or receive the Zonnebonus (without daylight, at negative prices or from a Zonneplan home battery). Only export between sunrise and sunset counts towards the 7,500 kWh, so the sensor can reach that number early.
- Zonneplan guarantees that the average compensation over a calendar month is never negative. This monthly correction is not modelled.
- Rounding and partial quarters are not modelled.

Sources: [Changes to the product conditions 2027](https://www.zonneplan.nl/energie/wijzigingen-in-onze-productvoorwaarden-2027) and [Zonnebonus](https://www.zonneplan.nl/energie/zonnebonus).

## Using full forecast in graphs, tables and/or automations

The full forecast is available as attributes of the `Current quarter hourly electricity tariff` or `Current hourly electricity tariff` sensor. The incl. tax and excl. tax values are present.
Zonneplan doesn't deliver a constant set of forecast values.

Using a helper you can turn this data into a single "cheapest price at" sensor. Or with some template magic you can turn it in a nice table so shown on your dashboard. Or fill a graph like shown in the official app.

### Automations/Blueprints

For some ready to use automations see the blueprints in [blueprints](./blueprints) folder.


### Cheapest price sensor
<details>
<summary>Setup template sensor helper</summary>

Go to [Helpers](https://my.home-assistant.io/redirect/helpers/) and create and new `Template -> Template sensor` helper to create a sensor that shows the cheapest time based on the forecast data

From [discussions/41](https://github.com/fsaris/home-assistant-zonneplan-one/discussions/41#discussioncomment-4642002)

```
{% set cheapest_hour_next_twelve_hours = state_attr('sensor.zonneplan_current_hourly_electricity_tariff', 'forecast')
  | selectattr('start_date', '>', now())
  | selectattr('start_date', '<', (now() + timedelta(hours = 11)))
  | sort(attribute='price_tax_included.amount')
  | first %}

{{ cheapest_hour_next_twelve_hours.start_date }}
```
</details>

![Setup template sensor helper](./images/sensor_cheapest_hour.png)


### Forecast table
<details>

From [discussions/41](https://github.com/fsaris/home-assistant-zonneplan-one/discussions/41)

```
{%- set cheapest_hour_next_fifteen_hours =
state_attr('sensor.zonneplan_current_hourly_electricity_tariff', 'forecast') |
selectattr('start_date', '>', now() - timedelta(hours = 1)) |
selectattr('start_date', '<', (now() + timedelta(hours = 15)))
| sort(attribute='price_tax_included.amount') %}
{%- if cheapest_hour_next_fifteen_hours | length > 0 %}
  {%- set cheapest_hour = cheapest_hour_next_fifteen_hours | first %}
  De goedkoopste tijd is {{ 'vandaag' if now().strftime('%Y-%m-%d') == cheapest_hour.start_date.strftime('%Y-%m-%d') else 'morgen' }} om {{ cheapest_hour.start_date.strftime('%H') }} uur en kost €{{"{:.3f}".format(cheapest_hour.price_tax_excluded.amount|float/10000000) }}/kWh.
{% endif %}

{%- set cheapest_forecast =
state_attr('sensor.zonneplan_current_hourly_electricity_tariff', 'forecast') |
selectattr('start_date', '>', now()) | selectattr('start_date',
'<', (now() + timedelta(hours = 15))) | list |
sort(attribute='price_tax_excluded.amount') | first %}

{%- set expensive_forecast =
state_attr('sensor.zonneplan_current_hourly_electricity_tariff', 'forecast') |
selectattr('start_date', '>', now()) | selectattr('start_date',
'<', (now() + timedelta(hours = 15))) | list |
sort(attribute='price_tax_excluded.amount') | last %}

{%- for forecast in
state_attr('sensor.zonneplan_current_hourly_electricity_tariff', 'forecast') |
selectattr('start_date', '>', now() - timedelta(hours = 1)) | selectattr('start_date',
'<', (now() + timedelta(hours = 15))) | list |
sort(attribute='start_date') %}
• {{ forecast.start_date.strftime('%H:%M') }}    €{{ "{:.3f}".format(forecast.price_tax_included.amount / 10000000) }} (€{{ "{:.3f}".format(forecast.price_tax_excluded.amount / 10000000) }} excl.) {% if forecast == cheapest_forecast %}⭐{% endif %}{% if forecast == expensive_forecast %}🔴{% endif %}
{%- endfor %}
```

</details>

_Example:_

![Forecast](./images/forecast.png)

### Forecast graph

#### ApexCharts Quarterly Prices

![Graph example - quarter hourly prices](./images/forecast_quarter_hour.png)

<details>
<summary>Setup graph card</summary>

From [HomeAssistant community](https://community.home-assistant.io/t/zonneplan-one-custom-component/283435/213)

Install the [ApexCharts Card](https://github.com/RomRider/apexcharts-card) and setup a card with next config:

```
type: custom:apexcharts-card
graph_span: 32h
span:
  start: hour
  offset: "-2h"
header:
  show: true
  show_states: true
  colorize_states: false
apex_config:
  chart:
    height: 200
    fontFamily: inherit
    stacked: true
  legend:
    show: false
  tooltip:
    shared: false
    x:
      format: d MMM, HH:mm
    "y":
      formatter: |
        EVAL:function(value) {
          if (value === null || typeof value === 'undefined') return "";
          return value.toFixed(2).replace('.', ',') + " ct";
        }
  plotOptions:
    bar:
      borderRadius: 1
      columnWidth: 60%
  grid:
    borderColor: rgba(255,255,255,0.06)
    strokeDashArray: 0
    xaxis:
      lines:
        show: false
    yaxis:
      lines:
        show: false
  dataLabels:
    background:
      enabled: true
      borderWidth: 0
      borderRadius: 6
      dropShadow:
        enabled: false
    formatter: |
      EVAL:function(value) {
        if (value === null || typeof value === 'undefined') return "";
        return value.toFixed(2).replace('.', ',') + " ct";
      }
  xaxis:
    labels:
      format: HH
      style:
        colors: "#a0a0a0"
    axisBorder:
      show: false
    axisTicks:
      show: false
    tooltip:
      enabled: false
  yaxis:
    min: -10
    decimals: 2
    labels:
      formatter: |
        EVAL:function(value) {
          return value;
        }
      style:
        colors: "#a0a0a0"
  annotations:
    xaxis:
      - x: EVAL:new Date().setHours(24,0,0,0)
        strokeDashArray: 0
        borderColor: "#e0e0e0"
        borderWidth: 1
        label:
          text: morgen
          borderWidth: 0
          orientation: horizontal
          offsetY: -9
          style:
            color: "#a0a0a0"
            background: transparent
            fontSize: 12px
    yaxis:
      - "y": -10
        borderColor: rgba(255,255,255,0.10)
        borderWidth: 1
        strokeDashArray: 0
      - "y": 0
        borderColor: rgba(255,255,255,0.15)
        borderWidth: 1
        strokeDashArray: 0
      - "y": 10
        borderColor: rgba(255,255,255,0.10)
        borderWidth: 1
        strokeDashArray: 0
      - "y": 20
        borderColor: rgba(255,255,255,0.10)
        borderWidth: 1
        strokeDashArray: 0
      - "y": 30
        borderColor: rgba(255,255,255,0.10)
        borderWidth: 1
        strokeDashArray: 0
      - "y": 40
        borderColor: rgba(255,255,255,0.10)
        borderWidth: 1
        strokeDashArray: 0
    points:
      - x: EVAL:new Date().setMinutes(0,0,0)
        "y": |
          EVAL:(parseFloat(
            document.querySelector('home-assistant')?.hass?.states['sensor.zonneplan_current_quarter_hourly_electricity_tariff']?.state || 0
          ) * 100).toFixed(2).replace('.', ',')
        marker:
          size: 0
        label:
          text: ▼
          borderWidth: 0
          offsetY: 5
          style:
            color: "#888888"
            background: transparent
            fontSize: 16px
series:
  - entity: sensor.zonneplan_current_quarter_hourly_electricity_tariff
    name: Nu ⚡
    unit: ct
    show:
      in_chart: false
      in_header: true
    transform: |
      return Number(x) * 100;
  - entity: sensor.zonneplan_current_quarter_hourly_electricity_tariff
    name: Volgend ⚡
    unit: ct
    show:
      in_chart: false
      in_header: true
    data_generator: >
      const now = new Date(); now.setMinutes(0,0,0); const forecast =
      entity.attributes.forecast || [];

      const next = forecast.find(e => new Date(e.start_date).getTime() >
      now.getTime());

      if (!next) return [];

      const t = new Date(next.start_date).getTime(); const p =
      (next.price_tax_included.amount / 100000); return [[t, p]];
  - entity: sensor.zonneplan_current_gas_tariff
    name: 🔥
    unit: €/m³
    show:
      in_chart: false
      in_header: true

  - entity: sensor.zonneplan_current_quarter_hourly_electricity_tariff
    name: Tarief verleden
    type: column
    color: "#e0e0e0"
    show:
      datalabels: false
      in_header: false
    data_generator: |
      const currentHourStart = new Date().setMinutes(0,0,0);
      const forecast = (entity.attributes.forecast || []).slice()
        .sort((a, b) => new Date(a.start_date) - new Date(b.start_date));

      return forecast.map(e => {
        const t = new Date(e.start_date).getTime();
        const p = (e.price_tax_included.amount / 10000000) * 100;
        return t < currentHourStart ? [t, p] : [t, null];
      });
  - entity: sensor.zonneplan_current_quarter_hourly_electricity_tariff
    name: Tarief laag
    type: column
    color: "#3de385"
    show:
      datalabels: false
      in_header: false
    data_generator: |
      const currentHourStart = new Date().setMinutes(0,0,0);
      const forecast = (entity.attributes.forecast || []).slice()
        .sort((a, b) => new Date(a.start_date) - new Date(b.start_date));

      return forecast.map(e => {
        const t = new Date(e.start_date).getTime();
        const p = (e.price_tax_included.amount / 10000000) * 100;
        const low = p < 29;
        return (t >= currentHourStart && low) ? [t, p] : [t, null];
      });
  - entity: sensor.zonneplan_current_quarter_hourly_electricity_tariff
    name: Tarief normaal
    type: column
    color: "#00a964"
    show:
      datalabels: false
      in_header: false
    data_generator: |
      const currentHourStart = new Date().setMinutes(0,0,0);
      const forecast = (entity.attributes.forecast || []).slice()
        .sort((a, b) => new Date(a.start_date) - new Date(b.start_date));

      return forecast.map(e => {
        const t = new Date(e.start_date).getTime();
        const p = (e.price_tax_included.amount / 100000);
        const low = p < 29;
        return (t >= currentHourStart && !low) ? [t, p] : [t, null];
      });
  - entity: sensor.zonneplan_current_quarter_hourly_electricity_tariff
    name: Max
    type: line
    color: "#00a964"
    stroke_width: 0
    show:
      datalabels: true
      in_header: false
    data_generator: |
      const forecast = entity.attributes.forecast || [];
      const today = new Date().toDateString();
      const useNextDay = new Date().getHours() > 18;

      let max = { p: -999, t: null };

      forecast.forEach(e => {
        const t = new Date(e.start_date).getTime();
        const d = new Date(e.start_date).toDateString();
        const p = (e.price_tax_included.amount / 100000);

        if ((useNextDay || d === today) && p > max.p) {
          max = { p, t };
        }
      });

      let placed = false;
      return forecast.map(e => {
        const t = new Date(e.start_date).getTime();
        const d = new Date(e.start_date).toDateString();
        const p = (e.price_tax_included.amount / 100000);

        if (!placed && (useNextDay || d === today) && Math.abs(p - max.p) < 0.01) {
          placed = true;
          return [t, p];
        }
        return [t, null];
      });
  - entity: sensor.zonneplan_current_quarter_hourly_electricity_tariff
    name: Min
    type: line
    color: "#3de385"
    stroke_width: 0
    show:
      datalabels: true
      in_header: false
    data_generator: |
      const forecast = entity.attributes.forecast || [];


      let min = { p: 999, t: null };

      forecast.forEach(e => {
        const t = new Date(e.start_date).getTime();

        const p = (e.price_tax_included.amount / 100000);

        if (p < min.p) {
          min = { p, t };
        }
      });

      let placed = false;
      return forecast.map(e => {
        const t = new Date(e.start_date).getTime();

        const p = (e.price_tax_included.amount / 100000);

        if (!placed && Math.abs(p - min.p) < 0.01) {
          placed = true;
          return [t, p];
        }
        return [t, null];
      });

```
</details>

#### Plotly Hourly Prices

![Graph example - hourly prices](./images/plotly-graph-example.png)

<details>
<summary>Setup graph card</summary>

From [HomeAssistant community](https://community.home-assistant.io/t/zonneplan-one-custom-component/283435/109)

Install the [PlotlyGraph custom component](https://github.com/dbuezas/lovelace-plotly-graph-card) and setup a card with next config:

```
type: custom:plotly-graph
hours_to_show: 20
refresh_interval: 600
time_offset: 18h
disable_pinch_to_zoom: true
fn: |
  $fn ({ hass, vars, getFromConfig }) => {
    const hours_to_show = getFromConfig('hours_to_show');
    const time_offset = parseInt(getFromConfig('time_offset'));
    vars.x = []; vars.y = []; vars.color = []; vars.hover = []
    vars.min = {p: 999,t: null};
    vars.max = {p:-999,t:null};
    vars.ymin = 999;
    vars.ymax = -999;
    vars.unit_of_measurement = hass.states['sensor.zonneplan_current_electricity_tariff'].attributes.unit_of_measurement
    vars.now = {t: Date.now(), p: parseFloat(hass.states['sensor.zonneplan_current_electricity_tariff'].state)}
    vars.now.h = "<b>" + vars.now.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " @now "
    vars.avg = { p: 0, c: 0 }
    let start = new Date();
    start.setHours(start.getHours() - (hours_to_show - time_offset));
    let end = new Date();
    end.setHours(start.getHours() + hours_to_show - 1);
    hass.states['sensor.zonneplan_current_electricity_tariff']?.attributes?.forecast?.map(e => {
      if (start >= new Date(e.datetime) || end <  new Date(e.datetime)) return;
      var t = new Date(e.datetime).getTime()+1800000
      var p = e.electricity_price/10000000
      vars.avg.p += p
      vars.avg.c++
      var c = e.tariff_group.replace("low", "#00a964").replace("normal", "#365651").replace("high","#ed5e18")
      if (t>=Date.now()-1800000) {
        if (p<vars.min.p) vars.min = {p,t,c}
        if (p>vars.max.p) vars.max = {p,t,c}
      }

      if (p<vars.ymin) vars.ymin = p
      if (p>vars.ymax) vars.ymax = p
      vars.x.push(t)
      vars.y.push(p)
      vars.color.push(c)
      vars.hover.push(String(new Date(t).getHours()).padStart(2,"0") + "-" +
        String(new Date((new Date(t).getTime()+3600000)).getHours()).padStart(2,"0") + ": <b>" +
        p.toFixed(3) + "</b> " + vars.unit_of_measurement)
    })
    vars.min.h = "<b>" + vars.min.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " @ " + new Date(vars.min.t).getHours() + ":00"
    vars.max.h = "<b>" + vars.max.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " @ " +  new Date(vars.max.t).getHours() + ":00"
    vars.avg.p = vars.avg.p / vars.avg.c
    vars.avg.h = "<b>" + vars.avg.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " average"
  }
layout:
  margin:
    l: 20
    r: 20
    b: 40
  dragmode: false
  clickmode: none
  legend:
    itemclick: false
    itemdoubleclick: false
  yaxis:
    fixedrange: false
    tickformat: .2f
    range: $fn ({vars}) => [ vars.ymin-0.02, vars.ymax+0.02 ]
    showgrid: false
    visible: false
    showticklabels: true
    showline: false
    title: null
  xaxis:
    tickformat: "%H"
    showgrid: false
    visible: true
    showticklabels: true
    showline: false
    dtick: 3600000
config:
  displayModeBar: false
  scrollZoom: false
  doubleClick: false
entities:
  - entity: ""
    unit_of_measurement: $ex vars.unit_of_measurement
    showlegend: false
    x: $ex vars.x
    "y": $ex vars.y
    marker:
      color: $ex vars.color
    type: bar
    hovertemplate: $ex vars.hover
  - entity: ""
    mode: markers
    textposition: top
    showlegend: true
    name: $ex vars.min.h
    hovertemplate: $ex vars.min.h
    yaxis: y0
    marker:
      symbol: diamond
      color: $ex vars.min.c
      opacity: 0.7
    x:
      - $ex vars.min.t
    "y":
      - $ex vars.min.p
  - entity: ""
    mode: markers
    textposition: top
    showlegend: true
    name: $ex vars.max.h
    hovertemplate: $ex vars.max.h
    yaxis: y0
    marker:
      symbol: diamond
      color: $ex vars.max.c
      opacity: 0.7
    x:
      - $ex vars.max.t
    "y":
      - $ex vars.max.p
  - entity: ""
    name: Now
    hovertemplate: Now
    yaxis: y9
    showlegend: false
    line:
      width: 0.5
      color: gray
      opacity: 1
    x: $ex [vars.now.t, vars.now.t]
    "y":
      - 0
      - 1

```

</details>

#### Plotly Quarterly Prices

![Graph example - quarterly prices](./images/forecast_quarter_hour_plotly.png)

<details>
<summary>Setup graph card</summary>

From [HomeAssistant community](https://community.home-assistant.io/t/zonneplan-one-custom-component/283435/109)

Install the [PlotlyGraph custom component](https://github.com/dbuezas/lovelace-plotly-graph-card) and setup a card with next config:

```
type: custom:plotly-graph
hours_to_show: 18h
refresh_interval: 600
time_offset: 16h
disable_pinch_to_zoom: true
fn: |
  $fn ({ hass, vars, getFromConfig }) => {
    const hours_to_show = getFromConfig('hours_to_show');
    const time_offset = parseInt(getFromConfig('time_offset'));
    vars.x = []; vars.y = []; vars.color = []; vars.hover = []
    vars.min = {p: 999,t: null};
    vars.max = {p:-999,t:null};
    vars.unit_of_measurement = hass.states['sensor.zonneplan_current_quarter_hourly_electricity_tariff'].attributes.unit_of_measurement
    vars.now = {t: Date.now(), p: parseFloat(hass.states['sensor.zonneplan_current_quarter_hourly_electricity_tariff'].state)}
    vars.now.h = "<b>" + vars.now.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " @now "
    vars.avg = { p: 0, c: 0 }
    let start = new Date();
    start.setHours(start.getHours() - (hours_to_show - time_offset));
    let end = new Date();
    end.setHours(start.getHours() + hours_to_show - 1);
    hass.states['sensor.zonneplan_current_quarter_hourly_electricity_tariff']?.attributes?.forecast?.map(e => {
      if (start >= new Date(e.start_date) || end <  new Date(e.end_date)) return;
      var t = new Date(e.start_date).getTime()
      var p = e.price_tax_included.amount/10000000
      vars.avg.p += p
      vars.avg.c++

      var c = 'rgb(183, 28, 28)';
      if (p < -0.25) {
          c = "rgb(0, 135, 189)";
      } else if (p < 0) {
          c = "rgb(28, 123, 173)";
      } else if (p < 0.10) {
          c = "rgb(56, 142, 60)";
      } else if (p < 0.15) {
          c = "rgb(105, 178, 63)";
      } else if (p < 0.20) {
          c = "rgb(255, 193, 7)";
      } else if (p < 0.25) {
          c = "rgb(255, 160, 0)";
      } else if (p < 0.30) {
          c = "rgb(255, 112, 67)";
      } else if (p < 0.35) {
          c = "rgb(255, 87, 34)";
      } else if (p < 0.40) {
          c = "rgb(211, 47, 47)";
      }

      if (t>=Date.now()-900000) {
        if (p<vars.min.p) vars.min = {p,t,c}
        if (p>vars.max.p) vars.max = {p,t,c}
      }

      vars.x.push(t)
      vars.y.push(p)
      vars.color.push(c)
      vars.hover.push(String(new Date(t).getHours()).padStart(2,"0") + ":" + String(new Date(t).getMinutes()).padEnd(2, "0") + ": " +
        p.toFixed(3) + "</b> " + vars.unit_of_measurement)
    })
    vars.min.h = "<b>" + vars.min.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " @ " + new Date(vars.min.t).getHours() + ":" + new Date(vars.min.t).getMinutes();
    vars.max.h = "<b>" + vars.max.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " @ " +  new Date(vars.max.t).getHours() + ":" +  + new Date(vars.min.t).getMinutes();
    vars.avg.p = vars.avg.p / vars.avg.c
    vars.avg.h = "<b>" + vars.avg.p.toFixed(3) + "</b> " + vars.unit_of_measurement + " average"
  }
layout:
  margin:
    l: 40
    r: 20
    b: 40
  dragmode: true
  clickmode: none
  legend:
    itemclick: false
    itemdoubleclick: false
  yaxis:
    fixedrange: false
    nticks: 10
    tickformat: .2f
    range: $fn ({vars}) => [ vars.ymin, vars.ymax ]
    showgrid: true
    visible: true
    showticklabels: true
    showline: false
    title: null
  xaxis:
    tickformat: "%H"
    showgrid: false
    visible: true
    showticklabels: true
    showline: false
    dtick: 3600000
  bargap: 0.02
config:
  displayModeBar: false
  scrollZoom: false
  doubleClick: false
entities:
  - entity: ""
    unit_of_measurement: $ex vars.unit_of_measurement
    showlegend: false
    x: $ex vars.x
    "y": $ex vars.y
    marker:
      color: $ex vars.color
    type: bar
    offset: 20
    hovertemplate: $ex vars.hover
    texttemplate: "%{y:.3f}"
    textangle: 270
    textfont:
      color: white
      weight: 400
      shadow: 0 0 5px black, 1px 1px 1px black
      size: 13
  - entity: ""
    mode: markers
    textposition: top
    showlegend: true
    name: $ex vars.min.h
    hovertemplate: $ex vars.min.h
    yaxis: y0
    marker:
      symbol: diamond
      color: $ex vars.min.c
      opacity: 0.7
    x:
      - $ex vars.min.t
    "y":
      - $ex vars.min.p
  - entity: ""
    mode: markers
    textposition: top
    showlegend: true
    name: $ex vars.max.h
    hovertemplate: $ex vars.max.h
    yaxis: y0
    marker:
      symbol: diamond
      color: $ex vars.max.c
      opacity: 0.7
    x:
      - $ex vars.max.t
    "y":
      - $ex vars.max.p
  - entity: ""
    name: Now
    hovertemplate: Now
    yaxis: y9
    showlegend: false
    line:
      width: 0.5
      color: gray
      opacity: 1
    x: $ex [vars.now.t, vars.now.t]
    "y":
      - 0
      - 1
```

</details>


## Fetching historical data for Electricity and Gas usage

When the integration is set up it will fetch the last 30 days of historical data for Electricity and Gas usage. If you want to fetch more historical data you can trigger this manually by calling the `zonneplan_one.fetch_historical_data` [action](https://my.home-assistant.io/redirect/developer_services/).

With this action you can fetch the P1 Electricity and Gas data history that's also visible in the Zonneplan app.

Go to [Developer Tools -> Actions](https://my.home-assistant.io/redirect/developer_services/) and search for `zonneplan_one.fetch_historical_data` and fill the required fields.

Fields of the action are:
- Endpoint: `electricity`/`gas`/`energy_supply_costs`
- Start date: fill this with the start date of your contract


## Troubleshooting

If you run into issues during setup or when entries do not update anymore please provide the diagnostics and/or debug logging and provide them when creating an issue.

### Diagnostics
1. Go to the integration: [show Zonneplan in your Home Assistant instance](https://my.home-assistant.io/redirect/integration/?domain=zonneplan_one).
2. Click on the `Zonneplan` device
3. Click `Download diagnostics` in the `Device info` block
4. _Sensitive data is already redacted in this file_

### Debug logging
1. Go to the integration: [show Zonneplan in your Home Assistant instance](https://my.home-assistant.io/redirect/integration/?domain=zonneplan_one).
2. Enable debug log by clicking the 3 dots in the right top corner of the screen and than `Enable debug logging`
3. Wait a few minutes for the integration to fetch new data
4. Disable debug logging again (same button as step 2)
5. Log will be presented for download
6. Be sure to remove sensitive data from the log before attaching it to a ticket
