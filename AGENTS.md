# AGENTS.md — Chai Corner Café Refund Checker

## Project overview

This is a **Python** project that implements the customer refund decision process for
**Chai Corner Café**. The authoritative specification is `Cafe refund SOP.pdf` in the
repository root. Read that PDF before changing any business logic; if a rule here and
the PDF ever disagree, the PDF wins and this file must be updated to match.

The scope of the project is to accept refund request details, apply the SOP rules in
order, return one of three decisions (`REJECT`, `ASK_MANAGER`, `APPROVE`), and state
the refund payout method. It does **not** issue payments or grant manager approval
automatically.

## Business rules (from `Cafe refund SOP.pdf`)

Purpose: tell staff when a customer gets a refund.

1. A refund is allowed only **within 7 days of purchase**.
2. The customer **must show the bill**.
3. **Opened** food or drink gets **no refund**.
4. Refunds **above ₹500** need **manager approval**.

### Decision order (must be preserved)

| Condition | Decision |
| --- | --- |
| Any of rules 1–3 fails | `REJECT` |
| Rules 1–3 pass **and** amount > ₹500 | `ASK_MANAGER` |
| Otherwise (rules 1–3 pass and amount ≤ ₹500) | `APPROVE` |

Rules 1–3 are hard eligibility gates: a failed gate always rejects, even if the
amount is above ₹500, and a manager cannot override them under this SOP.

### Payout method

Refunds are paid back **the same way the customer paid** (`cash` or `UPI`). Preserve
the original payment method on the result; never substitute another method. Only
`cash` and `UPI` are defined by the SOP — reject or raise on unknown methods rather
than guessing.

## Interpretation of boundaries

- "Within 7 days": the interactive checker asks for **days since purchase as a
  non-negative integer** (`days_since_purchase`), not calendar dates. Day 0 through
  day 7 are eligible (`days_since_purchase <= 7`); day 8 is `REJECT`.
- "Above ₹500": strictly greater than 500 (`amount > 500`). Exactly ₹500 is
  `APPROVE` (no manager needed).
- Monetary amounts are in Indian rupees (₹). Use `Decimal` (or integer paise) for
  money to avoid floating-point rounding issues around the ₹500 threshold.
- `ASK_MANAGER` is a distinct pending state, not an approval — callers must not treat
  it as a payout authorization.

## Python project guidelines

- Target **Python 3.11+**, standard library only unless a dependency is explicitly
  justified and recorded in `requirements.txt` / `pyproject.toml`.
- Keep pure decision logic in a separate module (e.g. `refund_checker/rules.py` or
  `refund_checker.py`) with **no** file, database, network, or print side effects, so
  it is trivially testable. Put CLI/UI adapters in a thin entry point (e.g. `main.py`).
- Model decisions and payment methods with `enum.Enum`; model a refund request and
  result with `@dataclass(frozen=True)`.
- Suggested public contract:

  ```python
  class Decision(Enum):
      REJECT = "REJECT"
      ASK_MANAGER = "ASK_MANAGER"
      APPROVE = "APPROVE"

  class PaymentMethod(Enum):
      CASH = "cash"
      UPI = "UPI"

  @dataclass(frozen=True)
  class RefundRequest:
      days_since_purchase: int  # asked as an integer in the CLI
      has_bill: bool
      is_opened: bool
      amount: Decimal
      payment_method: PaymentMethod

  @dataclass(frozen=True)
  class RefundResult:
      decision: Decision
      payout_method: PaymentMethod | None
      reasons: tuple[str, ...]
  ```

  Adapt signatures as needed, but keep decision evaluation deterministic and
  independent of I/O, and always evaluate rules 1–3 before rule 4.
- Export named constants for the SOP thresholds (`REFUND_WINDOW_DAYS = 7`,
  `MANAGER_APPROVAL_THRESHOLD = Decimal("500")`), with comments citing the SOP rule
  number. Never scatter magic numbers across the code.
- Validate inputs explicitly (e.g. `days_since_purchase >= 0` as an `int`,
  non-negative finite amount) and raise clear `ValueError`s for malformed data
  instead of silently returning a decision.
- Include the human-readable reason(s) for the decision in the result so staff can
  explain it to the customer.

## Testing expectations

- Use `unittest` (stdlib) or `pytest`; add tests alongside the code in `tests/`.
- Cover a table-driven matrix of every rule and the decision precedence:
  - each of rules 1–3 failing on its own → `REJECT`
  - multiple failures → `REJECT`
  - rule 1–3 pass, amount ₹500 exactly → `APPROVE`
  - rule 1–3 pass, amount ₹500.01 / ₹501 → `ASK_MANAGER`
  - rule 1–3 fail **and** amount > ₹500 → `REJECT` (gates take precedence)
  - boundary day 7 → eligible; day 8 → `REJECT`
  - payout method equals payment method for both `cash` and `UPI`
  - invalid inputs (negative or non-integer days, negative amount, unknown payment method)
- Run tests before finishing any change:

  ```powershell
  python -m unittest discover -s tests -v   # or: python -m pytest -q
  ```

## Working conventions

- Follow PEP 8, add type hints to all functions, and use `ruff` / `black` formatting
  if configured.
- Keep changes focused; do not modify `Cafe refund SOP.pdf`.
- If a requirement is missing from the SOP (e.g. partial refunds, receipts without a
  date, non-cash/UPI methods, manager override workflow), flag the ambiguity or ask
  the user instead of inventing policy.
- Update this `AGENTS.md` whenever the SOP or the project's Python conventions change.
