# How It Works

Every minute, the coordinator works out the current tariff and updates the sensors.
Nothing is downloaded: prices and hours ship with the integration.

```mermaid
flowchart LR
    PRICES["prices.py<br/>UTE's rates and hours, by date"] --> COORD
    CONF["Your settings"] --> COORD
    COORD["coordinator.py<br/>every minute"] --> TARIFF["tariff.py<br/>period and price"]
    COORD --> EXPORT["export.py<br/>export price"]
    COORD --> SENSOR["sensor.py"]
```

## Periods

All times are Uruguayan, whatever timezone Home Assistant uses.

| | Workdays | Weekends and holidays |
|---|---|---|
| **Double** | Punta in your window, llano the rest | Llano |
| **Triple** | Valle 00:00–07:00, punta in your window, llano the rest | Valle 00:00–07:00, llano the rest |

## Prices

Prices are stored without IVA, and IVA (22%) is added. Each set has start and
end dates, so a future price can be added early and takes effect on its own.

For export prices, see [Selling energy to UTE](../../README.md#selling-energy-to-ute).
