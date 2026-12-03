"""Start the Temporal worker that executes refund workflows and activities."""

from __future__ import annotations

import asyncio
import os

from temporalio.client import Client
from temporalio.worker import Worker

from durable_workflow.activities import evaluate_refund, issue_refund
from durable_workflow.workflow import RefundApprovalWorkflow


async def run() -> None:
    address = os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    task_queue = os.environ.get("TASK_QUEUE", "refund-approval-workflows")
    client = await Client.connect(address)
    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[RefundApprovalWorkflow],
        activities=[evaluate_refund, issue_refund],
    )
    print(f"Worker listening on {address}; task queue: {task_queue}")
    await worker.run()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
