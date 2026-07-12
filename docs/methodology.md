# Emissions methodology

Terra is a planning tool, not an audited greenhouse-gas inventory. It keeps every active factor visible in the API and labels proxy data separately from official conversion factors.

## Electricity

The selectable Malaysian grid factors come from the Energy Commission's **Grid Emission Factor in Malaysia, 2022–2024 (Provisional)**, published 23 February 2026:

| Grid | 2024 factor |
| --- | ---: |
| Peninsular Malaysia | 0.740 kg CO2e/kWh |
| Sabah | 0.539 kg CO2e/kWh |
| Sarawak | 0.199 kg CO2e/kWh |

Source: https://myenergystats.st.gov.my/documents/d/guest/grid-emission-factor-gef-in-malaysia-2022-2024-provisional-

The Energy Commission labels these values provisional and notes that later revisions are expected to be minimal.

## Driving, flights, and waste

Terra uses the UK Government **Greenhouse gas reporting: conversion factors 2025** workbook:

- Average car, unknown fuel: **0.17304 kg CO2e/km**.
- International average passenger flight, including indirect non-CO2 effects: **0.14253 kg CO2e/passenger-km**.
- Household residual waste sent to landfill: **497.24244 kg CO2e/tonne**, converted to 0.49724244 kg CO2e/kg.

Source: https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2025

These UK-derived factors are planning proxies when used outside the UK. A production inventory should replace them with local fleet, route, waste-composition, and treatment data.

## Diet

The meal factor remains a clearly marked planning proxy because supplier-specific recipes and life-cycle data materially change food emissions. It must not be represented as an official factor.

## Calculation

For each category:

`annual tonnes CO2e = activity × annualization multiplier × kg CO2e factor ÷ 1000`

The displayed total is the sum of category estimates rounded to three decimal places.
