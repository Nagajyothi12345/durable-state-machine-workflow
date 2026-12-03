"""Data contracts shared by the workflow, activities, and command-line client."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RefundRequest:
    case_id: str
    requester: str
    amount: float
    reason: str


@dataclass(frozen=True)
class PolicyDecision:
    eligible: bool
    requires_review: bool
    explanation: str


@dataclass(frozen=True)
class ReviewDecision:
    decision: str
    reviewer: str
    notes: str = ""


@dataclass(frozen=True)
class RefundReceipt:
    case_id: str
    refund_id: str
    amount: float
    status: str
    idempotency_key: str


@dataclass(frozen=True)
class WorkflowResult:
    state: str
    case_id: str
    message: str
    receipt: RefundReceipt | None


@dataclass(frozen=True)
class WorkflowSnapshot:
    workflow_id: str
    state: str
    case_id: str | None
    amount: float | None
    explanation: str | None
    review: ReviewDecision | None
    receipt: RefundReceipt | None
