"""Transparent climate calculations used by both the API and agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class EmissionFactor:
    label: str
    factor: float
    unit: str
    source_label: str
    source_url: str
    year: int | None
    quality: str


MALAYSIA_GRID_SOURCE = (
    "https://myenergystats.st.gov.my/documents/d/guest/"
    "grid-emission-factor-gef-in-malaysia-2022-2024-provisional-"
)
UK_2025_SOURCE = (
    "https://www.gov.uk/government/publications/"
    "greenhouse-gas-reporting-conversion-factors-2025"
)

FACTOR_SETS = {
    "malaysia_peninsular_2024": {
        "label": "Peninsular Malaysia · 2024",
        "electricity": 0.740,
        "year": 2024,
        "provisional": True,
    },
    "malaysia_sabah_2024": {
        "label": "Sabah · 2024",
        "electricity": 0.539,
        "year": 2024,
        "provisional": True,
    },
    "malaysia_sarawak_2024": {
        "label": "Sarawak · 2024",
        "electricity": 0.199,
        "year": 2024,
        "provisional": True,
    },
}
DEFAULT_FACTOR_SET = "malaysia_peninsular_2024"

COMMON_FACTORS = {
    "driving": EmissionFactor(
        "Average car, unknown fuel",
        0.17304,
        "kg CO2e / km",
        "UK Government GHG Conversion Factors 2025",
        UK_2025_SOURCE,
        2025,
        "official factor",
    ),
    "flights": EmissionFactor(
        "International average passenger flight, including non-CO2 effects",
        0.14253,
        "kg CO2e / passenger-km",
        "UK Government GHG Conversion Factors 2025",
        UK_2025_SOURCE,
        2025,
        "official planning factor",
    ),
    "diet": EmissionFactor(
        "High-carbon meal planning proxy",
        2.25,
        "kg CO2e / meal",
        "Terra planning proxy — replace with supplier-specific life-cycle data",
        "",
        None,
        "proxy",
    ),
    "waste": EmissionFactor(
        "Household residual waste sent to landfill",
        0.49724244,
        "kg CO2e / kg",
        "UK Government GHG Conversion Factors 2025",
        UK_2025_SOURCE,
        2025,
        "official factor",
    ),
}


def factor_catalog(factor_set: str = DEFAULT_FACTOR_SET) -> dict:
    selected = FACTOR_SETS.get(factor_set, FACTOR_SETS[DEFAULT_FACTOR_SET])
    electricity = EmissionFactor(
        "Grid electricity",
        selected["electricity"],
        "kg CO2e / kWh",
        "Energy Commission Malaysia — Grid Emission Factor 2022–2024",
        MALAYSIA_GRID_SOURCE,
        selected["year"],
        "official provisional factor",
    )
    return {
        "selected_set": factor_set if factor_set in FACTOR_SETS else DEFAULT_FACTOR_SET,
        "selected_label": selected["label"],
        "available_sets": [
            {"id": key, "label": value["label"], "provisional": value["provisional"]}
            for key, value in FACTOR_SETS.items()
        ],
        "factors": {"electricity": asdict(electricity), **{k: asdict(v) for k, v in COMMON_FACTORS.items()}},
        "disclaimer": "Planning estimates only; not an audited greenhouse-gas inventory.",
    }


def annual_emissions(inputs: dict[str, float], factor_set: str = DEFAULT_FACTOR_SET) -> dict[str, float]:
    """Return annual tonnes CO2e by category and total."""
    selected = FACTOR_SETS.get(factor_set, FACTOR_SETS[DEFAULT_FACTOR_SET])
    factors = {
        "electricity": selected["electricity"],
        **{key: item.factor for key, item in COMMON_FACTORS.items()},
    }
    multipliers = {"electricity": 12, "driving": 12, "flights": 1, "diet": 365, "waste": 52}
    result: dict[str, float] = {}
    for key, factor in factors.items():
        value = max(0.0, float(inputs.get(key, 0)))
        result[key] = round(value * multipliers[key] * factor / 1000, 3)
    result["total"] = round(sum(result.values()), 3)
    return result


def action_score(reduction: float, cost: str, effort: str, confidence: int) -> float:
    """Prioritize impact and confidence while lightly penalizing cost and effort."""
    cost_weight = {"low": 1.0, "medium": 0.82, "high": 0.62}.get(cost, 0.75)
    effort_weight = {"low": 1.0, "medium": 0.88, "high": 0.72}.get(effort, 0.8)
    return round(reduction * cost_weight * effort_weight * max(0, min(confidence, 100)) / 100, 3)


def summarize_actions(actions: list[dict]) -> dict[str, float | int]:
    committed = [a for a in actions if a.get("status") in {"planned", "in_progress", "done"}]
    completed = [a for a in actions if a.get("status") == "done"]
    return {
        "potential_reduction": round(sum(float(a.get("reduction", 0)) for a in committed), 2),
        "verified_reduction": round(sum(float(a.get("reduction", 0)) for a in completed), 2),
        "completed": len(completed),
        "total": len(actions),
    }
