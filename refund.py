"""Interactive customer refund checker for Chai Corner Cafe.

Business logic follows ``Cafe refund SOP.pdf``:

1. A refund is allowed only within 7 days of purchase.
2. The customer must show the bill.
3. Opened food or drink gets no refund.
4. Refunds above INR 500 need manager approval.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import TypeVar

# SOP rule 1: a refund is allowed only within 7 days of purchase.
REFUND_WINDOW_DAYS = 7
# SOP rule 4: refunds above INR 500 need manager approval.
MANAGER_APPROVAL_THRESHOLD = Decimal("500")

T = TypeVar("T")


class Decision(Enum):
    """Outcome of applying the SOP to a refund request."""

    REJECT = "REJECT"
    ASK_MANAGER = "ASK_MANAGER"
    APPROVE = "APPROVE"


class PaymentMethod(Enum):
    """Payment methods recognised by the SOP (refunds use the same method)."""

    CASH = "cash"
    UPI = "UPI"


@dataclass(frozen=True)
class RefundRequest:
    """All facts needed to decide whether a customer gets a refund."""

    days_since_purchase: int
    has_bill: bool
    is_opened: bool
    amount: Decimal
    payment_method: PaymentMethod

    def __post_init__(self) -> None:
        if isinstance(self.days_since_purchase, bool) or not isinstance(
            self.days_since_purchase, int
        ):
            raise ValueError("Days since purchase must be an integer.")
        if self.days_since_purchase < 0:
            raise ValueError("Days since purchase cannot be negative.")
        if not isinstance(self.has_bill, bool) or not isinstance(self.is_opened, bool):
            raise ValueError("has_bill and is_opened must be booleans.")
        if isinstance(self.amount, bool):
            raise ValueError("Refund amount must be a number.")
        if not isinstance(self.amount, Decimal):
            try:
                object.__setattr__(self, "amount", Decimal(str(self.amount)))
            except (InvalidOperation, ValueError) as exc:
                raise ValueError("Refund amount must be a valid number.") from exc
        if not self.amount.is_finite() or self.amount < 0:
            raise ValueError("Refund amount must be finite and non-negative.")
        if not isinstance(self.payment_method, PaymentMethod):
            raise ValueError("Payment method must be a PaymentMethod (cash or UPI).")


@dataclass(frozen=True)
class RefundResult:
    """Decision, payout method (if any), and staff-facing reasons."""

    decision: Decision
    payout_method: PaymentMethod | None
    reasons: tuple[str, ...]


def evaluate_refund(request: RefundRequest) -> RefundResult:
    """Apply the SOP rules in order. Pure function: no input, print, or I/O."""
    reasons: list[str] = []

    # Rules 1-3 are hard eligibility gates; any failure rejects outright.
    if request.days_since_purchase > REFUND_WINDOW_DAYS:
        reasons.append(
            f"Rule 1: Purchase was {request.days_since_purchase} days ago; refunds are "
            f"allowed only within {REFUND_WINDOW_DAYS} days."
        )
    if not request.has_bill:
        reasons.append("Rule 2: The customer must show the bill.")
    if request.is_opened:
        reasons.append("Rule 3: Opened food or drink gets no refund.")
    if reasons:
        return RefundResult(Decision.REJECT, None, tuple(reasons))

    # Rule 4: only reached when rules 1-3 all pass.
    if request.amount > MANAGER_APPROVAL_THRESHOLD:
        return RefundResult(
            Decision.ASK_MANAGER,
            request.payment_method,
            (f"Rule 4: Refunds above INR {MANAGER_APPROVAL_THRESHOLD} need manager approval.",),
        )

    return RefundResult(
        Decision.APPROVE,
        request.payment_method,
        ("Rules 1-3 passed and the amount does not need manager approval.",),
    )


def _prompt_until_valid(prompt: str, parser: Callable[[str], T]) -> T:
    """Ask until ``parser`` accepts the answer or the user cancels."""
    while True:
        try:
            raw = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            raise
        try:
            return parser(raw)
        except ValueError as exc:
            print(f"Invalid input ({exc}); please try again.")


def _parse_days(raw: str) -> int:
    try:
        days = int(raw)
    except ValueError:
        raise ValueError("enter a whole number of days, e.g. 3") from None
    if days < 0:
        raise ValueError("days cannot be negative")
    return days


def _parse_yes_no(raw: str) -> bool:
    value = raw.lower()
    if value in {"y", "yes"}:
        return True
    if value in {"n", "no"}:
        return False
    raise ValueError("answer 'yes' or 'no'")


def _parse_amount(raw: str) -> Decimal:
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        raise ValueError("enter a number, e.g. 250 or 500.50") from None
    if not amount.is_finite() or amount < 0:
        raise ValueError("amount must be a non-negative number")
    return amount


def _parse_payment_method(raw: str) -> PaymentMethod:
    value = raw.lower()
    if value == "cash":
        return PaymentMethod.CASH
    if value == "upi":
        return PaymentMethod.UPI
    raise ValueError("enter 'cash' or 'UPI'")


def collect_request() -> RefundRequest:
    """Ask the refund questions one by one and build a validated request."""
    print("\n--- New refund check ---")
    days_since_purchase = _prompt_until_valid("1. Days since purchase (integer): ", _parse_days)
    has_bill = _prompt_until_valid("2. Did the customer show the bill? (yes/no): ", _parse_yes_no)
    is_opened = _prompt_until_valid("3. Is the food or drink opened? (yes/no): ", _parse_yes_no)
    amount = _prompt_until_valid("4. Refund amount (INR): ", _parse_amount)
    payment_method = _prompt_until_valid(
        "5. How did the customer pay (cash/UPI): ", _parse_payment_method
    )

    return RefundRequest(
        days_since_purchase=days_since_purchase,
        has_bill=has_bill,
        is_opened=is_opened,
        amount=amount,
        payment_method=payment_method,
    )


def display_result(result: RefundResult) -> None:
    """Print the decision, its reasons, and the payout method."""
    print(f"\nDecision: {result.decision.name}")
    for reason in result.reasons:
        print(f"  - {reason}")
    if result.payout_method is not None:
        print(f"Payout method: {result.payout_method.value} (same as payment method)")


def main() -> None:
    """Run the interactive refund checker until the user quits."""
    print("Chai Corner Cafe - Customer Refund Checker")
    try:
        while True:
            result = evaluate_refund(collect_request())
            display_result(result)
            if not _prompt_until_valid("\nCheck another refund? (yes/no): ", _parse_yes_no):
                print("Goodbye.")
                break
    except (EOFError, KeyboardInterrupt):
        print("\nExiting refund checker.")


if __name__ == "__main__":
    main()
