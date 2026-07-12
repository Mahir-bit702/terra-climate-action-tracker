from climate import action_score, annual_emissions, factor_catalog, summarize_actions


def test_annual_emissions_total_matches_categories():
    result = annual_emissions({"electricity": 100, "driving": 100, "flights": 1000, "diet": 1, "waste": 5})
    expected = round(sum(result[key] for key in ["electricity", "driving", "flights", "diet", "waste"]), 3)
    assert result["total"] == expected
    assert result["total"] > 0


def test_negative_inputs_are_clamped():
    result = annual_emissions({"electricity": -5})
    assert result["electricity"] == 0


def test_malaysia_regions_use_official_2024_factors():
    inputs = {"electricity": 100}
    peninsular = annual_emissions(inputs, "malaysia_peninsular_2024")["electricity"]
    sarawak = annual_emissions(inputs, "malaysia_sarawak_2024")["electricity"]
    assert peninsular == 0.888
    assert sarawak == 0.239
    assert factor_catalog()["factors"]["driving"]["source_url"].startswith("https://www.gov.uk")


def test_action_score_rewards_confident_low_cost_action():
    assert action_score(1, "low", "low", 90) > action_score(1, "high", "high", 90)


def test_summary_counts_verified_only_when_done():
    actions = [
        {"status": "planned", "reduction": 1.0},
        {"status": "done", "reduction": 0.5},
    ]
    summary = summarize_actions(actions)
    assert summary["potential_reduction"] == 1.5
    assert summary["verified_reduction"] == 0.5
