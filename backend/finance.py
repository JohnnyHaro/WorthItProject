"""The financial rules for WorthIt's local purchase simulator."""

import re
from collections.abc import Mapping
from decimal import Decimal
from random import choice

# Decimal keeps amounts exact to the cent. The form sends them as text.
ZERO = Decimal("0.00")
MONEY_FORMAT = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,2})?")
SURPRISE_EXPENSES = (
    ("Oil change needed", Decimal("70.00")),
    ("Flat tire replacement", Decimal("212.00")),
    ("Doctor’s physical visit copay", Decimal("20.00")),
)


class InputError(ValueError):
    """An invalid form value, with the field name used by the browser."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


def money(value: object, field: str, *, positive: bool = False) -> Decimal:
    text = value.strip() if isinstance(value, str) else ""
    if not MONEY_FORMAT.fullmatch(text):
        raise InputError(
            field, "Enter an amount from 0.00 to 999999999.99 with up to two decimal places."
        )
    amount = Decimal(text)
    if positive and amount == ZERO:
        raise InputError(field, "Enter an amount of at least 0.01.")
    return amount


def name(value: object, field: str) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not 1 <= len(text) <= 80:
        raise InputError(field, "Enter a name with 1 to 80 characters.")
    return text


def validate_purchase(purchase: Mapping[str, object]) -> tuple[str, Decimal]:
    """Return the normalized item name and a positive, exact price."""
    item_name = name(purchase.get("name"), "purchase.name")
    price = money(purchase.get("price"), "purchase.price", positive=True)
    return item_name, price


def calculate_discretionary_income(
    income: object, expenses: object, minimum_debt_payment: object
) -> Decimal:
    """Calculate monthly income left after recurring expenses and debt payments."""
    take_home_pay = money(income, "profile.income")
    bills = money(expenses, "profile.expenses")
    debt_payment = money(minimum_debt_payment, "profile.minimum_debt_payment")
    return take_home_pay - bills - debt_payment


def display_money(amount: Decimal) -> str:
    return f"{amount:.2f}"


def calculate_goal_impact(
    goal: Mapping[str, object],
    current_savings: object,
    monthly_before: Decimal,
    monthly_after: Decimal,
) -> tuple[dict, bool]:
    savings = money(current_savings, "profile.savings")
    goal_name = name(goal.get("name"), "goal.name")
    target = money(goal.get("target"), "goal.target", positive=True)
    monthly_plan = money(goal.get("contribution"), "goal.contribution")

    # A contribution cannot exceed the amount still needed or the money left this month.
    still_needed = max(ZERO, target - savings)
    contribution_due = min(monthly_plan, still_needed)
    contribution_before = min(contribution_due, max(ZERO, monthly_before))
    contribution_after = min(contribution_due, max(ZERO, monthly_after))

    # Separate any existing shortfall from the extra amount the purchase takes away.
    existing_shortfall = contribution_due - contribution_before
    purchase_reduction = contribution_before - contribution_after
    goal_impact = {
        "name": goal_name,
        "remaining_target": display_money(still_needed),
        "contribution_due": display_money(contribution_due),
        "contribution_before_purchase": display_money(contribution_before),
        "contribution_after_purchase": display_money(contribution_after),
        "existing_contribution_shortfall": display_money(existing_shortfall),
        "purchase_contribution_reduction": display_money(purchase_reduction),
    }
    return goal_impact, purchase_reduction > ZERO


def choose_verdict(
    checking_after: Decimal, monthly_after: Decimal, savings_reduced: bool, has_goal: bool
) -> tuple[str, str]:
    # Either cash limit can block the purchase. Check both before checking savings.
    if checking_after < ZERO and monthly_after < ZERO:
        return (
            "exceeds_budget",
            "The price exceeds both available checking and this month’s discretionary income.",
        )
    if checking_after < ZERO:
        return (
            "exceeds_budget",
            "The price exceeds the amount available in checking for this purchase.",
        )
    if monthly_after < ZERO:
        return (
            "exceeds_budget",
            "The price exceeds this month’s discretionary income after expenses and debt payments.",
        )
    if savings_reduced:
        return (
            "reduces_savings",
            "The purchase fits your checking and monthly limits, but leaves less for your savings goal this month.",
        )

    explanation = "The purchase fits your checking and monthly limits."
    if has_goal:
        explanation += " It preserves this month’s supported savings contribution."
    return "fits_plan", explanation


def evaluate_purchase(
    profile: Mapping[str, object],
    purchase: Mapping[str, object],
    goal: Mapping[str, object] | None = None,
    *,
    surprise_cost: Decimal = ZERO,
) -> dict:
    """Project a one-time purchase and explain the applicable trade-off."""
    item_name, price = validate_purchase(purchase)
    monthly_before = calculate_discretionary_income(
        profile.get("income"),
        profile.get("expenses"),
        profile.get("minimum_debt_payment"),
    )
    checking_before = money(profile.get("checking"), "profile.checking")
    # The surprise is paid from checking this month, so it reduces both limits.
    checking_before -= surprise_cost
    monthly_before -= surprise_cost
    reported_debt = profile.get("total_debt")
    total_debt = None
    if reported_debt not in (None, ""):
        total_debt = display_money(money(reported_debt, "profile.total_debt"))

    checking_after = checking_before - price
    monthly_after = monthly_before - price
    goal_impact = None
    savings_reduced = False
    if goal is not None:
        goal_impact, savings_reduced = calculate_goal_impact(
            goal, profile.get("savings"), monthly_before, monthly_after
        )
    status, explanation = choose_verdict(
        checking_after, monthly_after, savings_reduced, has_goal=goal is not None
    )

    return {
        "item": item_name,
        "price": display_money(price),
        "status": status,
        "explanation": explanation,
        "discretionary_income": display_money(monthly_before),
        "checking_after_purchase": display_money(checking_after),
        "monthly_after_purchase": display_money(monthly_after),
        "total_debt": total_debt,
        "goal": goal_impact,
    }


def draw_what_if(profile, purchase, goal):
    expense, cost = choice(SURPRISE_EXPENSES)
    result = evaluate_purchase(profile, purchase, goal, surprise_cost=cost)
    checking = result["checking_after_purchase"]
    monthly = result["monthly_after_purchase"]
    over_checking = Decimal(checking) < ZERO
    over_monthly = Decimal(monthly) < ZERO
    answer = "Neither"
    if over_checking and over_monthly:
        answer = "Both"
    elif over_checking:
        answer = "Checking"
    elif over_monthly:
        answer = "Monthly budget"

    return {
        "expense": expense,
        "cost": display_money(cost),
        "answer": answer,
        "checking_after_purchase": checking,
        "monthly_after_purchase": monthly,
        "goal": result["goal"],
    }
