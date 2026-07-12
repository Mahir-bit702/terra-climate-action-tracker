"""OpenAI Agents SDK climate-planning agent."""

from __future__ import annotations

import json
import os

from agents import Agent, Runner, function_tool

from climate import action_score, annual_emissions


@function_tool
def calculate_annual_footprint(
    electricity_kwh_month: float,
    driving_km_month: float,
    flights_km_year: float,
    high_carbon_meals_day: float,
    landfill_kg_week: float,
    factor_set: str = "malaysia_peninsular_2024",
) -> str:
    """Calculate planning emissions in tonnes CO2e by category."""
    result = annual_emissions(
        {
            "electricity": electricity_kwh_month,
            "driving": driving_km_month,
            "flights": flights_km_year,
            "diet": high_carbon_meals_day,
            "waste": landfill_kg_week,
        },
        factor_set,
    )
    return json.dumps(result)


@function_tool
def score_climate_action(
    annual_reduction_tonnes: float,
    cost: str,
    effort: str,
    confidence_percent: int,
) -> str:
    """Return a comparable priority score for one climate action."""
    return str(action_score(annual_reduction_tonnes, cost.lower(), effort.lower(), confidence_percent))


INSTRUCTIONS = """
You are Terra, a pragmatic climate action planner. Turn an emissions baseline and
action register into a specific 90-day plan. Prioritize direct reductions over
offsets, distinguish estimated from verified impact, and never claim audit-grade
accuracy. Use the calculation tools when arithmetic is needed.

Return concise Markdown with exactly these sections:
1. Focus — the biggest source and why it matters.
2. Next 3 actions — owner, deadline, first step, and estimated annual tCO2e.
3. Measurement — what evidence should be collected.
4. Risk check — one uncertainty or rebound risk.
Do not invent regulations, grants, supplier prices, or scientific citations.
""".strip()


def build_agent(extra_tools: list | None = None) -> Agent:
    tools = [calculate_annual_footprint, score_climate_action]
    if extra_tools:
        tools.extend(extra_tools)
    return Agent(
        name="Terra Climate Planner",
        instructions=INSTRUCTIONS,
        model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
        tools=tools,
    )


async def create_plan(payload: dict, extra_tools: list | None = None) -> str:
    prompt = "Create a 90-day plan from this tracker state:\n" + json.dumps(payload, indent=2)
    result = await Runner.run(build_agent(extra_tools), prompt, max_turns=8)
    return str(result.final_output)


async def run_connected_action(instruction: str, payload: dict, tools: list) -> str:
    agent = Agent(
        name="Terra Integration Operator",
        model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
        instructions=(
            "Perform only the explicitly requested connected-app action. Use the supplied tools, "
            "do not perform additional writes, and return a concise confirmation with any resulting URL."
        ),
        tools=tools,
    )
    result = await Runner.run(agent, f"{instruction}\n\nTracker data:\n{json.dumps(payload, indent=2)}", max_turns=10)
    return str(result.final_output)
