"""Small command-line client for starting, reviewing, and inspecting demo cases."""

from __future__ import annotations

import argparse
import asyncio
import json
import os

from temporalio.client import Client

from durable_workflow.models import RefundRequest, ReviewDecision
from durable_workflow.workflow import RefundApprovalWorkflow


async def _client() -> Client:
    return await Client.connect(os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"))


async def _start_case(args: argparse.Namespace) -> None:
    client = await _client()
    workflow_id = args.workflow_id or f"refund-{args.case_id}"
    request = RefundRequest(args.case_id, args.requester, args.amount, args.reason)
    await client.start_workflow(
        RefundApprovalWorkflow.run,
        request,
        id=workflow_id,
        task_queue=os.environ.get("TASK_QUEUE", "refund-approval-workflows"),
    )
    print(json.dumps({"workflow_id": workflow_id, "state": "started"}, indent=2))


async def _review_case(args: argparse.Namespace) -> None:
    client = await _client()
    handle = client.get_workflow_handle(args.workflow_id)
    await handle.signal(
        RefundApprovalWorkflow.submit_review,
        ReviewDecision(args.decision, args.reviewer, args.notes),
    )
    print(json.dumps({"workflow_id": args.workflow_id, "review_sent": args.decision}, indent=2))


async def _show_case(args: argparse.Namespace) -> None:
    client = await _client()
    handle = client.get_workflow_handle(args.workflow_id)
    snapshot = await handle.query(RefundApprovalWorkflow.snapshot)
    print(json.dumps(snapshot.__dict__, indent=2, default=lambda value: value.__dict__))


def start_case() -> None:
    parser = argparse.ArgumentParser(description="Start a simulated refund approval workflow.")
    parser.add_argument("case_id")
    parser.add_argument("amount", type=float)
    parser.add_argument("--requester", default="demo-employee")
    parser.add_argument("--reason", default="Customer reported a duplicate charge")
    parser.add_argument("--workflow-id")
    asyncio.run(_start_case(parser.parse_args()))


def review_case() -> None:
    parser = argparse.ArgumentParser(description="Send an approval decision to a workflow.")
    parser.add_argument("workflow_id")
    parser.add_argument("decision", choices=("approve", "reject"))
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--notes", default="")
    asyncio.run(_review_case(parser.parse_args()))


def show_case() -> None:
    parser = argparse.ArgumentParser(description="Query workflow progress.")
    parser.add_argument("workflow_id")
    asyncio.run(_show_case(parser.parse_args()))
