# Development Guide

## Setup and checks

Needs Python 3.14, as required by current Home Assistant.

```bash
pip install -e ".[dev]"
# Again with Home Assistant's own version pins, or its test plugin can break.
pip install -e ".[dev]" -c "$(python -c 'import homeassistant; print(homeassistant.__path__[0])')/package_constraints.txt"
ruff check .
pyright
codespell
pytest
```

The tests load the integration inside Home Assistant, from the
[`pytest-homeassistant-custom-component`](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component)
package. No server is needed. It is not pinned, so CI uses the latest release.

## Files

| File | Contents |
|---|---|
| `prices.py` | UTE's prices, hours, generation contracts and IRPF, by date |
| `models.py` | Types for that data |
| `tariff.py`, `export.py` | Calculations, without Home Assistant |
| `coordinator.py` | Reads settings and sensors, and recalculates every minute |
| `config_flow.py`, `sensor.py` | Forms and sensors |

Text shown to users is in `translations/en.json`, `es.json` and `es-419.json`. The last two must be
identical: Home Assistant does not fall back from Latin American Spanish to Spanish.

## How to update prices

1. In `prices.py`, set `end` on the last entry of `UTE_PRICE_RANGES` to the day
   before the new prices apply.
2. Append a `PriceRange` with the new prices, without IVA, ending `2099-12-31`.

Valle hours work the same way in `UTE_SCHEDULE_RANGES`. Punta windows are
`PUNTA_SCHEDULE_OPTIONS` and holidays are `NATIONAL_HOLIDAYS`, both in `const.py`.

## How to add a generation contract or change IRPF

Both are date-bounded in `prices.py`, like prices:

- **IRPF:** close the last `RateRange` in `UTE_IRPF_RANGES` and append the new rate.
- **New contract:** add a member to `GenerationType` in `const.py`, an entry in
  `UTE_GENERATION_PLANS`, and its label under `selector.generation_type.options`
  in `translations/*.json`.
- **New pricing rule:** also add it to `ExportPricing` and handle it in
  `export_snapshot()`.

## Releasing

1. Run the **Release** workflow. It opens a pull request with the next version.
2. Merge it. That publishes the release, which HACS then offers to users.
