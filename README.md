# HACS - UTE Tarifas Residenciales

![UTE logo](https://brands.home-assistant.io/_/ute/icon.png)

**HACS custom integration — residential UTE contracts only.**

> ⚠️ **Unofficial project — not affiliated with or endorsed by UTE (Administración Nacional de Usinas y Trasmisiones Eléctricas) in any way.**

Exposes the **current electricity price (UYU/kWh)** and the **current tariff
period** (*valle*, *llano*, *punta*, or *simple*) based on your UTE contract
and the official UTE tariff tables. Use these sensors in automations to turn
appliances on or off depending on the active period, and track the real cost
of your electricity consumption.

[![HACS Default](https://img.shields.io/badge/HACS-Integration-blue)](https://hacs.xyz/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-green)](LICENSE)
[![Release](https://img.shields.io/github/v/release/alexisml/ha-ute-tariffs)](https://github.com/alexisml/ha-ute-tariffs/releases/latest)

[![HACS Validation](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/hacs-validate.yml/badge.svg)](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/hacs-validate.yml)
[![Unit Tests](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/tests.yml/badge.svg)](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/tests.yml)
[![Tests](https://img.shields.io/endpoint?url=https%3A%2F%2Fgist.githubusercontent.com%2Falexisml%2F7de6801feff5497e0b488fa136d1035e%2Fraw%2Fute_tarifas_test_count.json)](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/tests.yml)
[![codecov](https://codecov.io/gh/alexisml/ha-ute-tariffs/graph/badge.svg)](https://codecov.io/gh/alexisml/ha-ute-tariffs)
[![Lint](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/lint.yml/badge.svg)](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/lint.yml)
[![CodeQL](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/codeql.yml/badge.svg)](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/codeql.yml)
[![Gitleaks](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/gitleaks.yml/badge.svg)](https://github.com/alexisml/ha-ute-tariffs/actions/workflows/gitleaks.yml)
[![Dependabot](https://img.shields.io/badge/Dependabot-enabled-brightgreen?logo=dependabot)](https://github.com/alexisml/ha-ute-tariffs/blob/main/.github/dependabot.yml)
[![Lines of Code](https://img.shields.io/endpoint?url=https%3A%2F%2Fgist.githubusercontent.com%2Falexisml%2F7de6801feff5497e0b488fa136d1035e%2Fraw%2Fute_tarifas_loc.json)](https://github.com/alexisml/ha-ute-tariffs)

---

> ## 🤖 AI Disclosure

> A significant portion of this project — including code, documentation, and
> design — was developed with the assistance of AI tools (GitHub Copilot /
> large-language models). All AI-generated output has been reviewed, but users
> and contributors should audit the code independently before relying on it in
> production environments.

---

## Install

Requires Home Assistant 2025.5 or newer.

1. In HACS → **Custom repositories**, add `https://github.com/alexisml/ha-ute-tariffs` as **Integration**.
2. Search **UTE Tarifas** and click **Download**.
3. Restart Home Assistant.
4. Go to **Settings › Devices & Services › Add Integration** and pick **UTE Tarifas**.

To install by hand instead, copy `custom_components/ute_tarifas/` into your
`config/custom_components/` directory and restart.

---

## Settings

Change them later under **Settings › Devices & Services › UTE Tarifas › Configure**.
Changes apply immediately.

| Setting | Default | Description |
|---|---|---|
| **Contract type** | `simple` | `simple`, `double` or `triple` |
| **Punta (peak) window** | `18-22` | Your 4-hour peak window, for Double and Triple |
| **Apply national holidays** | on | No punta on January 1, May 1, July 18, August 25 and December 25 |
| **Monthly consumption entity** | *(none)* | Sensor with your kWh this month, to pick the Simple tier. Without one, the 0–100 kWh tier is used. If it stops working, its last valid value is kept. |
| **Generation type** | None | Your contract for [selling energy](#selling-energy-to-ute); adds the export sensors |
| **Spot price sensor** | *(none)* | Sensor in UYU/kWh, only for generation paid at the spot price |

---

## Sensors

These IDs are for Home Assistant in English. In Spanish they follow the Spanish
names, except the export sensors, which are the same in both.

| Sensor | Shows |
|---|---|
| `sensor.ute_tarifas_current_cost_incl_iva` | Price per kWh now, with IVA. Use it as the Energy dashboard's import price. |
| `sensor.ute_tarifas_current_period` | `valle`, `llano`, `punta` or `simple` |
| `sensor.ute_tarifas_next_cost_change` | When the period or prices next change. Unknown on Simple unless a price change is scheduled. |
| `sensor.ute_tarifas_next_period` | Period after that change |
| `sensor.ute_tarifas_contract_type` | Your contract |
| `sensor.ute_tarifas_export_price` | What you earn per exported kWh, after IRPF |

Diagnostic sensors show the price without IVA, the IVA rate, and every UTE rate
without IVA. With a generation type, `sensor.ute_tarifas_export_price_gross`
and `sensor.ute_tarifas_irpf_rate` are added.

### Example: turn off the water heater during punta

```yaml
automation:
  - alias: "Water heater off during punta"
    triggers:
      - trigger: state
        entity_id: sensor.ute_tarifas_current_period
        to: "punta"
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.water_heater
```

---

## Selling energy to UTE

Pick a **Generation type** under **Configure**, then set
`sensor.ute_tarifas_export_price` as the price entity for energy returned to
the grid in **Settings › Dashboards › Energy**.

| Generation type | Price before IRPF | Source |
|---|---|---|
| Microgeneration (on grid) | Energy charge of your contract right now, excluding IVA. On Simple, the 0–100 kWh rate is replaced by the 101–600 kWh one. | [Decree 173/010][d173], arts. 4 and 5 |
| Generation, with or without batteries | Hourly spot price, read from the sensor you choose | [Decree 147/023][d147], art. 4 |

UTE documents the purchase, withholds tax from individuals, and pays as a
discount on the next bill ([purchase contract][contract], clause V). Import
rates come from the [December 2026 decree][d2027].

**Assumptions to check against your bill:**

- **IRPF is 12%**, with no IVA for individuals. This comes from the industry
  ministry's [January 2013 guide][guide] (section 4); no newer source was found.
- **Double and Triple exports are priced by the period in which they happen.**
  The decree refers only to the contracted tariff.

**Not covered:** the separate import rates for customers with generation (SG
tariffs), and UTE's yearly export limits.

[d173]: https://www.impo.com.uy/bases/decretos/173-2010
[d147]: https://www.impo.com.uy/bases/decretos/147-2023
[d2027]: https://medios.presidencia.gub.uy/legal/2026/decretos/12/miem_268.pdf
[contract]: https://portal.ute.com.uy/sites/default/files/files-cuerpo-paginas/Contrato%20de%20Compra%20de%20Energ%C3%ADa%20El%C3%A9ctrica%20a%20Microgeneradores.pdf
[guide]: https://www.gub.uy/ministerio-industria-energia-mineria/sites/ministerio-industria-energia-mineria/files/documentos/publicaciones/Guia%20para%20microgeneracion%20en%20Uruguay%20-%20enero%202013.pdf

---

## More

- [How it works](docs/documentation/03-how-it-works.md)
- [Development guide](docs/documentation/04-development-guide.md), including how to update prices
- [Troubleshooting](docs/documentation/05-troubleshooting-and-debugging.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of Conduct](CODE_OF_CONDUCT.md)

---

## License

Licensed under the [Apache 2.0 License](LICENSE).

UTE is a trademark of Administración Nacional de Usinas y Trasmisiones
Eléctricas (UTE).  This project is not affiliated with or endorsed by UTE.
