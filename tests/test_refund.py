"""Tests for the Chai Corner Cafe refund decision logic and CLI."""

from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import refund  # noqa: E402
from refund import (  # noqa: E402
    Decision,
    PaymentMethod,
    RefundRequest,
    collect_request,
    evaluate_refund,
    main,
)


def make_request(**overrides) -> RefundRequest:
    """Default request passes all gates and stays under the manager threshold."""
    values = {
        "days_since_purchase": 7,  # day 7, still within the window
        "has_bill": True,
        "is_opened": False,
        "amount": Decimal("200"),
        "payment_method": PaymentMethod.CASH,
    }
    values.update(overrides)
    return RefundRequest(**values)


class EvaluateRefundTests(unittest.TestCase):
    def test_within_window_with_bill_unopened_approves(self):
        result = evaluate_refund(make_request())
        self.assertEqual(result.decision, Decision.APPROVE)
        self.assertEqual(result.payout_method, PaymentMethod.CASH)
        self.assertTrue(result.reasons)

    def test_purchase_day_approves(self):
        result = evaluate_refund(make_request(days_since_purchase=0))
        self.assertEqual(result.decision, Decision.APPROVE)

    def test_day_8_rejects(self):
        result = evaluate_refund(make_request(days_since_purchase=8))
        self.assertEqual(result.decision, Decision.REJECT)
        self.assertEqual(result.payout_method, None)
        self.assertTrue(any("Rule 1" in reason for reason in result.reasons))

    def test_missing_bill_rejects(self):
        result = evaluate_refund(make_request(has_bill=False))
        self.assertEqual(result.decision, Decision.REJECT)
        self.assertTrue(any("Rule 2" in reason for reason in result.reasons))

    def test_opened_item_rejects(self):
        result = evaluate_refund(make_request(is_opened=True))
        self.assertEqual(result.decision, Decision.REJECT)
        self.assertTrue(any("Rule 3" in reason for reason in result.reasons))

    def test_multiple_gate_failures_reject_with_all_reasons(self):
        result = evaluate_refund(
            make_request(
                days_since_purchase=20,
                has_bill=False,
                is_opened=True,
                amount=Decimal("900"),
            )
        )
        self.assertEqual(result.decision, Decision.REJECT)
        self.assertEqual(result.payout_method, None)
        self.assertEqual(len(result.reasons), 3)

    def test_exact_500_approves_without_manager(self):
        result = evaluate_refund(make_request(amount=Decimal("500")))
        self.assertEqual(result.decision, Decision.APPROVE)

    def test_above_500_asks_manager(self):
        for amount in (Decimal("500.01"), Decimal("501")):
            with self.subTest(amount=amount):
                result = evaluate_refund(make_request(amount=amount))
                self.assertEqual(result.decision, Decision.ASK_MANAGER)
                self.assertTrue(any("Rule 4" in reason for reason in result.reasons))

    def test_gates_take_precedence_over_manager_threshold(self):
        result = evaluate_refund(make_request(has_bill=False, amount=Decimal("1000")))
        self.assertEqual(result.decision, Decision.REJECT)
        self.assertEqual(result.payout_method, None)

    def test_payout_method_matches_payment_method(self):
        for method in PaymentMethod:
            with self.subTest(method=method):
                result = evaluate_refund(make_request(payment_method=method))
                self.assertEqual(result.decision, Decision.APPROVE)
                self.assertEqual(result.payout_method, method)

                manager_result = evaluate_refund(
                    make_request(payment_method=method, amount=Decimal("750"))
                )
                self.assertEqual(manager_result.decision, Decision.ASK_MANAGER)
                self.assertEqual(manager_result.payout_method, method)

    def test_invalid_inputs_raise_value_error(self):
        cases = [
            {"days_since_purchase": -1},
            {"days_since_purchase": 7.5},
            {"days_since_purchase": True},
            {"amount": Decimal("-1")},
            {"amount": Decimal("NaN")},
            {"payment_method": "UPI"},
            {"has_bill": "yes"},
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                evaluate_refund(make_request(**overrides))


class InteractiveCliTests(unittest.TestCase):
    def test_collect_request_asks_questions_one_by_one(self):
        answers = [
            "7",
            "yes",
            "no",
            "500.50",
            "UPI",
        ]
        with patch("builtins.input", side_effect=answers), redirect_stdout(io.StringIO()):
            request = collect_request()
        self.assertEqual(
            request,
            make_request(amount=Decimal("500.50"), payment_method=PaymentMethod.UPI),
        )

    def test_cli_reprompts_on_invalid_input_and_prints_decision(self):
        answers = [
            "abc",  # not an integer -> reprompt
            "-2",  # negative -> reprompt
            "8",  # day 8 -> reject
            "yes",
            "no",
            "600",
            "cash",
            "no",  # do not check another
        ]
        output = io.StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(output):
            main()
        text = output.getvalue()
        self.assertEqual(text.count("Invalid input"), 2)
        self.assertIn("Decision: REJECT", text)
        self.assertIn("Rule 1", text)


if __name__ == "__main__":
    unittest.main()
