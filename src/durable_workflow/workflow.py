"""Temporal workflow: evaluate, wait for review when required, and finish safely."""

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from durable_workflow.activities import evaluate_refund, issue_refund
    from durable_workflow.models import (
        PolicyDecision,
        RefundReceipt,
        RefundRequest,
        ReviewDecision,
        WorkflowResult,
        WorkflowSnapshot,
    )


@workflow.defn
class RefundApprovalWorkflow:
    """A single refund request with a durable, queryable approval pause."""

    def __init__(self) -> None:
        self._state = "created"
        self._request: RefundRequest | None = None
        self._policy: PolicyDecision | None = None
        self._review: ReviewDecision | None = None
        self._receipt: RefundReceipt | None = None

    @workflow.signal
    def submit_review(self, review: ReviewDecision) -> None:
        """Accept an approval or rejection signal from an authorized application."""
        if review.decision not in {"approve", "reject"}:
            workflow.logger.warning("Ignoring unsupported review decision")
            return
        if self._state in {"awaiting_review", "created", "checking_policy"}:
            self._review = review
        else:
            workflow.logger.warning("Ignoring review signal while workflow is %s", self._state)

    @workflow.query
    def snapshot(self) -> WorkflowSnapshot:
        """Expose current progress for a support UI without changing workflow state."""
        info = workflow.info()
        return WorkflowSnapshot(
            workflow_id=info.workflow_id,
            state=self._state,
            case_id=self._request.case_id if self._request else None,
            amount=self._request.amount if self._request else None,
            explanation=self._policy.explanation if self._policy else None,
            review=self._review,
            receipt=self._receipt,
        )

    @workflow.run
    async def run(self, request: RefundRequest) -> WorkflowResult:
        self._request = request
        self._state = "checking_policy"
        self._policy = await workflow.execute_activity(
            evaluate_refund,
            request,
            result_type=PolicyDecision,
            start_to_close_timeout=timedelta(seconds=20),
            retry_policy=RetryPolicy(maximum_attempts=3),
        )

        if not self._policy.eligible:
            self._state = "declined_by_policy"
            return WorkflowResult(self._state, request.case_id, self._policy.explanation, None)

        if self._policy.requires_review:
            self._state = "awaiting_review"
            # Temporal records this wait in workflow history. A worker restart does
            # not lose the request or require polling while a reviewer decides.
            await workflow.wait_condition(lambda: self._review is not None)
            if self._review is None or self._review.decision != "approve":
                self._state = "rejected_by_reviewer"
                reason = self._review.notes if self._review else "Review was not approved."
                return WorkflowResult(self._state, request.case_id, reason, None)

        self._state = "processing"
        self._receipt = await workflow.execute_activity(
            issue_refund,
            args=[request, self._review, f"refund:{request.case_id}"],
            result_type=RefundReceipt,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=3),
        )
        self._state = "completed"
        return WorkflowResult(self._state, request.case_id, "Simulated refund recorded.", self._receipt)
