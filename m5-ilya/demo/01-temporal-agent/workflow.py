"""The workflow: deterministic orchestration. No I/O, no clock, no random: only decisions over activity results.

The agent loop lives here; the model's choice of the next step arrives as an activity result,
so on replay it is read from the event history instead of being asked again.
"""
import asyncio
import json
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from activities import llm_step, lookup_payments, update_ticket

SYSTEM = ("You are the support Operator. Check the customer's payments with lookup_payments before "
          "deciding. If a payment is duplicated, call propose_refund with the duplicate payment id and "
          "a one-sentence reply to the customer. A human approves every refund.")


@workflow.defn
class RefundTicket:
    def __init__(self) -> None:
        self.stage = "starting"
        self.decision = None

    @workflow.run
    async def run(self, ticket: dict) -> dict:
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"Ticket {ticket['id']} from {ticket['customer']}: {ticket['text']}"}]
        proposal = None
        for _ in range(4):                                   # the loop cap is code, as in M3
            self.stage = "thinking"
            msg = await workflow.execute_activity(
                llm_step, messages, start_to_close_timeout=timedelta(seconds=60),
                retry_policy=RetryPolicy(maximum_attempts=3))
            messages.append(msg)
            calls = msg.get("tool_calls") or []
            if not calls:
                break
            for call in calls:
                args = json.loads(call["function"]["arguments"])
                if call["function"]["name"] == "lookup_payments":
                    self.stage = "waiting for the payment provider"
                    rows = await workflow.execute_activity(
                        lookup_payments, args["customer"], start_to_close_timeout=timedelta(seconds=60),
                        heartbeat_timeout=timedelta(seconds=3))
                    messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(rows)})
                elif call["function"]["name"] == "propose_refund":
                    proposal = args
            if proposal:
                break
        if not proposal:
            return {"ticket": ticket["id"], "result": "escalated: no proposal within 4 turns"}

        self.stage = f"waiting for a human: refund {proposal['payment_id']}"
        try:
            await workflow.wait_condition(lambda: self.decision is not None, timeout=timedelta(days=3))
        except asyncio.TimeoutError:
            return {"ticket": ticket["id"], "result": "escalated: nobody approved within 3 days"}
        if self.decision != "approve":
            return {"ticket": ticket["id"], "result": "rejected by a human"}

        self.stage = "writing the ticket"
        key = f"{workflow.info().workflow_id}:update_ticket"
        written = await workflow.execute_activity(
            update_ticket, {"key": key, "ticket": ticket["id"], **proposal},
            start_to_close_timeout=timedelta(seconds=5))
        self.stage = "done"
        return {"ticket": ticket["id"], "result": f"refund {proposal['payment_id']} {written}"}

    @workflow.signal
    def approve(self, by: str) -> None:
        self.decision = "approve"

    @workflow.query
    def status(self) -> str:
        return self.stage
