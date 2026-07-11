"""Deterministic climate calculations used by both the API and agent."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmissionFactor:
    label: str
    factor: float
    unit: str


# Illustrative global-average factors for an MVP, not an audited inventory.
FACTORS = {
    "electricity": EmissionFactor("Electricity", 0.475, "kg CO2e / kWh"),
    "driving": EmissionFactor("Driving", 0.192, "kg CO2e / km"),
    "flights": EmissionFactor("Flights", 0.150, "kg CO2e / passenger-km"),
    "diet": EmissionFactor("Diet", 2.25, "kg CO2e / meal"),
    "waste": EmissionFactor("Landfilled waste", 0.586, "kg CO2e / kg"),
}


def annual_emissions(inputs: dict[str, float]) -> dict[str, float]:
    """Return annual tonnes CO2e by category and total."""
    multipliers = {
        "electricity": 12,
        "driving": 12,
        "flights": 1,
        "diet": 365,
        "waste": 52,
    }
    result: dict[str, float] = {}
    for key, factor in FACTORS.items():
        value = max(0.0, float(inputs.get(key, 0)))
        result[key] = round(value * multipliers[key] * factor.factor / 1000, 3)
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
