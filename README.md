# Durable Refund Approval Workflow

A small Python and Temporal project that demonstrates how a business process can pause for a human decision, survive worker restarts, and continue from its recorded state.

The example handles a **synthetic refund request**. It evaluates a sample policy, waits for manager review when the request crosses a threshold, and records an idempotent receipt in a local SQLite ledger. It does not issue a real payment.

## Architecture

```mermaid
flowchart LR
    CLI[Command-line client] -->|start workflow| TS[Temporal service]
    TS -->|task queue| W[Python worker]
    W --> A[Policy and refund activities]
    A --> DB[(SQLite demo ledger)]
    CLI -->|approval signal| TS
    CLI -->|status query| TS
    TS -->|resume after decision| W
```

The workflow owns the process state. Activities perform work that can be retried. The CLI starts a case, sends an approval or rejection signal, and queries progress.

## What it demonstrates

- **Durable waiting:** a manager can take time to respond without holding a web request open.
- **Recovery:** Temporal retains workflow history so another worker can resume the process.
- **Signals and queries:** a signal changes workflow input; a query reads a status snapshot.
- **Idempotent side effects:** the SQLite demo uses a stable case key so activity retries do not create duplicate ledger rows.
- **Explicit states:** cases move through policy review, human review, processing, and a terminal result.

## Run locally

Requirements: Python 3.11 or later, [`uv`](https://docs.astral.sh/uv/), and the Temporal CLI.

```bash
uv sync
```

Start a local Temporal development server in one terminal:

```bash
temporal server start-dev
```

Start the worker in a second terminal:

```bash
uv run refund-worker
```

Create and inspect a request in a third terminal:

```bash
uv run refund-start case-100 80 --requester sam --reason "Duplicate charge"
uv run refund-status refund-case-100
```

A larger request waits for review:

```bash
uv run refund-start case-200 600 --requester sam --reason "Service outage"
uv run refund-status refund-case-200
uv run refund-review refund-case-200 approve --reviewer alex --notes "Evidence checked"
uv run refund-status refund-case-200
```

The defaults use `localhost:7233`, task queue `refund-approval-workflows`, and a local ignored SQLite ledger. Set `TEMPORAL_ADDRESS`, `TASK_QUEUE`, or `REFUND_LEDGER_PATH` to override them.

## Project structure

```text
durable-state-machine-workflow/
├── README.md
├── pyproject.toml              # Package metadata, Temporal dependency, CLI commands
├── uv.lock                     # Reproducible dependency versions
├── .env.example                # Local service and ledger settings
├── src/durable_workflow/
│   ├── models.py               # Requests, decisions, receipts, and status types
│   ├── activities.py           # Policy evaluation and simulated ledger write
│   ├── workflow.py             # Durable workflow, signal, query, and activity calls
│   ├── worker.py               # Temporal connection and task-queue registration
│   └── cli.py                  # Start, review, and status commands
```

## Production boundary

This is a learning example with fictional policy and data. It does not authenticate reviewers or connect to a payment provider. A real integration needs authenticated approval, role checks, an audit trail, provider-side idempotency, reconciliation for uncertain outcomes, and operational monitoring. Temporal makes workflow progress durable; it does not make an external payment happen exactly once.

## License

MIT. See [LICENSE](LICENSE).
