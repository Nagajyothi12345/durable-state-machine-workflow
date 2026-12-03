"""Side-effect boundary for the example workflow.

The SQLite ledger stands in for a payment-provider API. It deliberately does not
move money. Its unique idempotency key demonstrates how an activity can be
retried without creating a second logical refund record.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import os
import sqlite3
from pathlib import Path

from temporalio import activity

from durable_workflow.models import (
    PolicyDecision,
    RefundReceipt,
    RefundRequest,
    ReviewDecision,
)

MAX_REFUND_AMOUNT = 2_000.00
MANAGER_REVIEW_THRESHOLD = 250.00


@activity.defn
async def evaluate_refund(request: RefundRequest) -> PolicyDecision:
    """Apply simple demo policy; replace with a versioned business rule service."""
    if not request.case_id.strip() or not request.requester.strip():
        return PolicyDecision(False, False, "A case ID and requester are required.")
    if not math.isfinite(request.amount) or request.amount <= 0:
        return PolicyDecision(False, False, "The requested amount must be positive.")
    if request.amount > MAX_REFUND_AMOUNT:
        return PolicyDecision(
            False,
            False,
            f"The demo policy caps a refund at ${MAX_REFUND_AMOUNT:,.2f}.",
        )
    if request.amount > MANAGER_REVIEW_THRESHOLD:
        return PolicyDecision(
            True,
            True,
            f"${request.amount:,.2f} is eligible but exceeds the "
            f"${MANAGER_REVIEW_THRESHOLD:,.2f} manager-review threshold.",
        )
    return PolicyDecision(True, False, "Eligible under the automatic demo policy.")


def _ledger_path() -> Path:
    return Path(os.environ.get("REFUND_LEDGER_PATH", "./refund-ledger.sqlite3")).resolve()


@activity.defn
async def issue_refund(
    request: RefundRequest,
    review: ReviewDecision | None,
    idempotency_key: str,
) -> RefundReceipt:
    """Write one simulated refund receipt using an idempotent SQLite transaction."""
    return await asyncio.to_thread(_issue_refund, request, review, idempotency_key)


def _issue_refund(
    request: RefundRequest,
    review: ReviewDecision | None,
    idempotency_key: str,
) -> RefundReceipt:
    if not idempotency_key:
        raise ValueError("An idempotency key is required.")
    if review is not None and review.decision != "approve":
        raise ValueError("The simulated refund activity only accepts approved reviews.")

    path = _ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    refund_id = "demo_" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:16]

    with sqlite3.connect(path, timeout=30) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS refunds (
                   idempotency_key TEXT PRIMARY KEY,
                   case_id TEXT NOT NULL,
                   amount REAL NOT NULL,
                   refund_id TEXT NOT NULL,
                   status TEXT NOT NULL
               )"""
        )
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT case_id, amount, refund_id, status FROM refunds "
            "WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if existing:
            old_case, old_amount, old_refund_id, old_status = existing
            if old_case != request.case_id or float(old_amount) != request.amount:
                raise ValueError("Idempotency key was reused for different refund details.")
            return RefundReceipt(
                request.case_id, old_refund_id, float(old_amount), old_status, idempotency_key
            )

        connection.execute(
            "INSERT INTO refunds (idempotency_key, case_id, amount, refund_id, status) "
            "VALUES (?, ?, ?, ?, ?)",
            (idempotency_key, request.case_id, request.amount, refund_id, "simulated"),
        )

    return RefundReceipt(
        request.case_id, refund_id, request.amount, "simulated", idempotency_key
    )
