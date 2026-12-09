"""Assignment 5 unit tests for WorthIt's three core functions."""

from copy import deepcopy
from decimal import Decimal

import pytest

from finance import InputError, calculate_discretionary_income, evaluate_purchase, validate_purchase


@pytest.fixture
def profile():
    return {
        "income": "2000.00",
        "expenses": "1650.00",
        "minimum_debt_payment": "100.00",
        "checking": "400.00",
        "savings": "450.00",
        "total_debt": "1200.00",
    }


@pytest.fixture
def goal():
    return {"name": "Emergency fund", "target": "1000.00", "contribution": "100.00"}


@pytest.mark.parametrize(
    ("item", "price", "expected_item", "expected_price"),
    [
        pytest.param(" Headphones ", "19.99", "Headphones", "19.99", id="PV-01"),
        pytest.param("Pen", "0.01", "Pen", "0.01", id="PV-02"),
        pytest.param("a" * 80, "999999999.99", "a" * 80, "999999999.99", id="PV-03"),
    ],
)
def test_validate_purchase_accepts_values(item, price, expected_item, expected_price):
    """Return a trimmed name and exact positive price at valid boundaries."""
    assert validate_purchase({"name": item, "price": price}) == (
        expected_item,
        Decimal(expected_price),
    )


@pytest.mark.parametrize(
    ("purchase", "field"),
    [
        pytest.param({"name": "Pen", "price": "0.00"}, "purchase.price", id="PV-04"),
        pytest.param({"name": "Pen", "price": "1000000000.00"}, "purchase.price", id="PV-05"),
        pytest.param({"name": "Pen", "price": "12.345"}, "purchase.price", id="PV-06"),
        pytest.param({"name": "Pen", "price": "abc"}, "purchase.price", id="PV-07"),
        pytest.param({"price": "12.00"}, "purchase.name", id="PV-08"),
        pytest.param({"name": "a" * 81, "price": "1.00"}, "purchase.name", id="PV-09"),
    ],
)
def test_validate_purchase_rejects_invalid_values(purchase, field):
    """Identify the field for invalid, missing or out-of-range inputs."""
    with pytest.raises(InputError) as error:
        validate_purchase(purchase)
    assert error.value.field == field


@pytest.mark.parametrize(
    ("income", "expenses", "payment", "expected"),
    [
        pytest.param("2000.56", "1650.43", "100.01", "250.12", id="DI-01"),
        pytest.param("300.00", "250.00", "50.00", "0.00", id="DI-02"),
        pytest.param("300.00", "250.01", "50.00", "-0.01", id="DI-03"),
        pytest.param("0.00", "0.00", "0.00", "0.00", id="DI-04"),
        pytest.param("999999999.99", "0", "0", "999999999.99", id="DI-09"),
    ],
)
def test_calculate_discretionary_income_returns_exact_amount(income, expenses, payment, expected):
    """Calculate exact income left, including a valid zero and shortfall."""
    assert calculate_discretionary_income(income, expenses, payment) == Decimal(expected)


@pytest.mark.parametrize(
    ("income", "expenses", "payment", "field"),
    [
        pytest.param("300", "250", "-0.01", "profile.minimum_debt_payment", id="DI-05"),
        pytest.param("300", None, "0", "profile.expenses", id="DI-06"),
        pytest.param(300.25, "250", "0", "profile.income", id="DI-07"),
        pytest.param("-0.01", "0", "0", "profile.income", id="DI-08"),
        pytest.param("1000000000.00", "0", "0", "profile.income", id="DI-10"),
    ],
)
def test_calculate_discretionary_income_rejects_invalid_inputs(income, expenses, payment, field):
    """Report a field error for impossible or incorrectly typed amounts."""
    with pytest.raises(InputError) as error:
        calculate_discretionary_income(income, expenses, payment)
    assert error.value.field == field


@pytest.mark.parametrize(
    ("price", "status", "checking_after", "monthly_after", "contribution_after"),
    [
        pytest.param("80.00", "fits_plan", "320.00", "170.00", "100.00", id="PI-01"),
        pytest.param("180.00", "reduces_savings", "220.00", "70.00", "70.00", id="PI-02"),
        pytest.param("300.00", "exceeds_budget", "100.00", "-50.00", "0.00", id="PI-03"),
        pytest.param("150.00", "fits_plan", "250.00", "100.00", "100.00", id="PI-04"),
        pytest.param("150.01", "reduces_savings", "249.99", "99.99", "99.99", id="PI-05"),
    ],
)
def test_evaluate_purchase_with_goal(profile, goal, price, status, checking_after, monthly_after, contribution_after):
    """Test the three statuses and the cent at which the goal is affected."""
    analysis = evaluate_purchase(profile, {"name": "Headphones", "price": price}, goal)
    assert analysis["status"] == status
    assert analysis["checking_after_purchase"] == checking_after
    assert analysis["monthly_after_purchase"] == monthly_after
    assert analysis["goal"]["contribution_after_purchase"] == contribution_after


@pytest.mark.parametrize(
    ("checking", "price", "status", "expected_checking"),
    [
        pytest.param("80.00", "80.00", "fits_plan", "0.00", id="PI-06"),
        pytest.param("80.00", "80.01", "exceeds_budget", "-0.01", id="PI-07"),
        pytest.param("400.00", "250.00", "fits_plan", "150.00", id="PI-08"),
        pytest.param("400.00", "250.01", "exceeds_budget", "149.99", id="PI-09"),
    ],
)
def test_evaluate_purchase_without_goal(profile, checking, price, status, expected_checking):
    """Treat exactly available checking or monthly income as within the limit."""
    profile["checking"] = checking
    analysis = evaluate_purchase(profile, {"name": "Item", "price": price})
    assert analysis["status"] == status
    assert analysis["checking_after_purchase"] == expected_checking
    assert analysis["goal"] is None


def test_evaluate_purchase_caps_due_at_remaining_target(profile, goal):
    """PI-10. A goal requiring only $5 more has a $5 contribution due."""
    goal["target"] = "455.00"
    result = evaluate_purchase(profile, {"name": "Item", "price": "240.00"}, goal)
    assert result["status"] == "fits_plan"
    assert result["goal"]["contribution_due"] == "5.00"
    assert result["goal"]["contribution_after_purchase"] == "5.00"


def test_evaluate_purchase_for_completed_goal(profile, goal):
    """PI-11. A reached target needs no further contribution."""
    goal["target"] = "450.00"
    result = evaluate_purchase(profile, {"name": "Item", "price": "250.00"}, goal)
    assert result["status"] == "fits_plan"
    assert result["goal"]["remaining_target"] == "0.00"
    assert result["goal"]["contribution_due"] == "0.00"


def test_evaluate_purchase_identifies_shortfall_before_purchase(profile, goal):
    """PI-12. Keep the existing savings shortfall separate from the effect of buying."""
    profile["expenses"] = "1850.00"
    result = evaluate_purchase(profile, {"name": "Item", "price": "20.00"}, goal)
    assert result["status"] == "reduces_savings"
    assert result["goal"]["existing_contribution_shortfall"] == "50.00"
    assert result["goal"]["purchase_contribution_reduction"] == "20.00"


def test_evaluate_purchase_is_repeatable_and_leaves_inputs_intact(profile, goal):
    """PI-13. Equal inputs yield equal results without changing profile, goal or purchase."""
    purchase = {"name": " Headphones ", "price": "80.00"}
    original_inputs = deepcopy((profile, purchase, goal))
    first = evaluate_purchase(profile, purchase, goal)
    assert evaluate_purchase(profile, purchase, goal) == first
    assert (profile, purchase, goal) == original_inputs


def test_evaluate_purchase_rejects_missing_profile_amount(profile, goal):
    """PI-14. A missing checking amount prevents evaluation."""
    del profile["checking"]
    with pytest.raises(InputError) as error:
        evaluate_purchase(profile, {"name": "Item", "price": "80.00"}, goal)
    assert error.value.field == "profile.checking"


def test_evaluate_purchase_rejects_invalid_goal(profile, goal):
    """PI-15. A zero target prevents evaluation when a goal is enabled."""
    goal["target"] = "0.00"
    with pytest.raises(InputError) as error:
        evaluate_purchase(profile, {"name": "Item", "price": "80.00"}, goal)
    assert error.value.field == "goal.target"
