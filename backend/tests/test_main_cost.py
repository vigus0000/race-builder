"""EstimateResult.main_cost (docs/contract.md section 6)."""

import pytest

# (metric, worse direction, limit of a single value, weight)
RULES = [
    ("v_max_mps", -1, 1.0, 1.0),
    ("ay_max_g", -1, 0.05, 1.0),
    ("brake_dist_300_0_m", 1, 2.0, 1.0),
    ("engine_temp_max_C", 1, 3.0, 0.5),
    ("reliability_index", -1, 0.02, 1.5),
]
RULE_IDS = [rule[0] for rule in RULES]


def main_cost(**changes: float):
    """The cost of a design whose delta against the base car is changes."""
    from app.schemas.sim_api import Metrics
    from app.services.estimate import main_cost as rule

    delta = {name: 0.0 for name in Metrics.model_fields}
    delta.update(changes)
    return rule(Metrics(**delta))


def test_no_change_has_no_cost():
    assert main_cost() is None


@pytest.mark.parametrize("name, worse, limit, weight", RULES, ids=RULE_IDS)
def test_a_value_past_its_limit_is_the_cost(name, worse, limit, weight):
    assert main_cost(**{name: worse * limit * 1.1}) == name


@pytest.mark.parametrize("name, worse, limit, weight", RULES, ids=RULE_IDS)
def test_one_value_within_its_limit_is_no_cost(name, worse, limit, weight):
    assert main_cost(**{name: worse * limit * 0.9}) is None


@pytest.mark.parametrize("name, worse, limit, weight", RULES, ids=RULE_IDS)
def test_an_improvement_is_never_a_cost(name, worse, limit, weight):
    assert main_cost(**{name: -worse * limit * 50}) is None


def test_the_heaviest_value_past_its_limit_wins():
    # Scores 1.5 and 3.0.
    assert main_cost(v_max_mps=-1.5, reliability_index=-0.04) == "reliability_index"
    # Scores 1.5 and 2.0: the engine is further past its limit but weighs less.
    assert (
        main_cost(engine_temp_max_C=9.0, brake_dist_300_0_m=4.0)
        == "brake_dist_300_0_m"
    )


def test_a_value_past_its_limit_beats_a_higher_score_within_it():
    # Reliability scores 1.425 within its limit, top speed 1.2 past it.
    assert main_cost(reliability_index=-0.019, v_max_mps=-1.2) == "v_max_mps"


def test_many_small_losses_add_up_to_a_cost():
    # Scores 0.95, 0.8 and 0.5: 2.25 together.
    cost = main_cost(v_max_mps=-0.95, ay_max_g=-0.04, brake_dist_300_0_m=1.0)

    assert cost == "v_max_mps"


def test_small_losses_below_the_weighted_limit_are_no_cost():
    # Scores 0.9 and 0.9: 1.8 together.
    assert main_cost(v_max_mps=-0.9, ay_max_g=-0.045) is None


def test_reaching_the_weighted_limit_is_enough():
    # Scores 1.0 and 1.0, neither past its own limit. A tie takes the first rule.
    assert main_cost(brake_dist_300_0_m=2.0, v_max_mps=-1.0) == "v_max_mps"


def test_gains_do_not_pay_for_losses():
    assert main_cost(v_max_mps=20.0, reliability_index=-0.04) == "reliability_index"


def test_causes_and_overall_results_are_not_costs():
    cost = main_cost(
        lap_time_s=100.0,
        tire_temp_max_C=80.0,
        downforce_ref_N=-5000.0,
        drag_ref_N=5000.0,
        total_mass_kg=500.0,
        peak_power_W=-500_000.0,
    )

    assert cost is None
