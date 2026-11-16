import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Never

from dotenv import load_dotenv
from openai import AsyncOpenAI
from agent_framework import (
    Agent,
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    executor,
    handler,
    response_handler,
)
from agent_framework.openai import OpenAIChatClient


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

@dataclass
class ManagerApprovalRequest:
    return_request: dict
    prompt: str


class ApprovalGateway(Executor):

    def __init__(self):
        super().__init__(id="approval_gateway")

    @handler
    async def review(
        self,
        return_request: dict,
        ctx: WorkflowContext[dict],
    ) -> None:

        needs_approval = (
            return_request["amount_inr"] >= 25_000
            or return_request["risk"] == "HIGH"
        )

        if not needs_approval:

            return_request["decision"] = "AUTO_APPROVED"
            return_request["decision_by"] = "Demo approval policy"

            print("  ApprovalGateway: automatic approval")

            await ctx.send_message(return_request)
            return

        # PAUSE THE WORKFLOW FOR HUMAN APPROVAL
        print("  ApprovalGateway: PAUSED - awaiting manager")

        await ctx.request_info(
            request_data=ManagerApprovalRequest(
                return_request=return_request,
                prompt=(
                    f"Review {return_request['request_id']} | "
                    f"{return_request['product']} | "
                    f"INR {return_request['amount_inr']:,} | "
                    f"Risk: {return_request['risk']}"
                ),
            ),
            response_type=str,
        )

    @response_handler
    async def on_manager_decision(
        self,
        original_request: ManagerApprovalRequest,
        response: str,
        ctx: WorkflowContext[dict],
    ) -> None:

        return_request = dict(original_request.return_request)

        decision = response.strip().lower()

        if decision not in {"approve", "reject"}:
            decision = "reject"

        return_request["decision"] = (
            "MANAGER_APPROVED"
            if decision == "approve"
            else "MANAGER_REJECTED"
        )

        return_request["decision_by"] = "Human manager"

        # RESUME THE WORKFLOW
        await ctx.send_message(return_request)


def build_workflow(chat_client: OpenAIChatClient):

    eligibility_agent = Agent(
        client=chat_client,
        name="EligibilityAgent",
        instructions=(
            "You review return or refund request from customer"
            "Verify that the return request is within 30 days of delivery. "
            "Confirm that the customer invoice is available. "
            "Approve the condition check only if the item is "
            "UNOPENED or DAMAGED with supporting photographs. "
            "Confirm that previous returns in the last 90 days are fewer than 3. "
        ),
    )

    risk_agent = Agent(
        client=chat_client,
        name="RiskAgent",
        instructions=(
            "You assess procurement risk using only "
            "the supplied data. "
            "Analyze potential risks using return frequency, missing "
            "evidence, refund amount, and inconsistent request details. "
            "Flag customers with unusual return patterns, "
            "especially three or more returns within 90 days. "
            "Flag high-value requests and missing required supporting photographs. "
            "Identify inconsistencies between product condition, "
            "return reason, and available evidence. "
            "Assign LOW or HIGH risk based only on supplied facts. "
            "Never automatically reject requests; "
            "flag HIGH-risk concerns for human review. "
            "Reply with one word only: HIGH or LOW."
        ),
    )

    customer_response_agent = Agent(
        client=chat_client,
        name="CustomerResponseAgent",
        instructions=(
            "Generate customer-facing messages using the final decision from the Orchestrator Agent. "
            "Respect the exact decision supplied by the "
            "workflow; you cannot override it. "
            "Use polite, professional, concise, and empathetic language. "
            "Never expose internal risk scores or claim that a refund or "
            "replacement has been processed or completed without verified confirmation. "
            "Say this is a simulation. Do not process actual payments, "
            "send messages, or initiate product replacements. "
            "Include request ID and order ID, product and requested amount "
            "Eligibility findings, Risk assessment, human or automatic decision, and "
            "brief next steps."
        ),
    )

    @executor(id="eligibility_review")
    async def eligibility_review(
        return_request: dict,
        ctx: WorkflowContext[dict],
    ) -> None:

        print(" EligibilityAgent: checking justification")
        result = await eligibility_agent.run(
            json.dumps(return_request)
        )

        await ctx.send_message({
            **return_request,
            "review": result.text.strip(),
        })
    
    @executor(id="risk_review")
    async def risk_review(
        return_request: dict,
        ctx: WorkflowContext[dict],
    ) -> None:
        print(" RiskAgent: assessing query")

        result = await risk_agent.run(
            json.dumps(return_request)
        )

        risk = result.text.strip().upper()

        if risk not in {"HIGH", "LOW"}:
            risk = "HIGH"
        
        if return_request.get(
            "previous_returns_90_days", ""
        ) > 3:
            risk = "HIGH"
        
        if not return_request.get(
            "invoice_available", ""
        ):
            risk = "HIGH"
        
        if return_request.get("item_condition", "") not in {"UNOPENED", "DAMAGED"} and not return_request.get("photo_evidence_available"):
            risk = "HIGH"

        print(f" RiskAgent: {risk}")

        await ctx.send_message({
            **return_request,
            "risk": risk,
        })
    
    @executor(id="final_summary")
    async def final_summary(
        return_request: dict,
        ctx: WorkflowContext[Never, str],
    ) -> None:

        print(" CustomerResponseAgent: preparing decision record")

        result = await customer_response_agent.run(
            json.dumps(return_request)
        )

        await ctx.yield_output(
            f"{return_request["request_id"]} -> "
            f"{return_request["decision"]}\n"
            f"{result.text.strip()}"
        )
        
    gateway = ApprovalGateway()

    return (
        WorkflowBuilder(
            start_executor = eligibility_review
        )
        .add_edge(
            eligibility_review,
            risk_review,
        )
        .add_edge(
            risk_review,
            gateway,
        )
        .add_edge(
            gateway,
            final_summary,
        )
        .build()
    )

async def run_one(workflow, return_request: dict) -> None:

    responses = None
    first_run = True

    while True:

        if first_run:
            stream = workflow.run(
                return_request,
                stream=True,
            )
            first_run = False
        else:
            stream = workflow.run(
                stream=True,
                responses=responses,
            )
        
        pending = {}
        completed = False

        async for event in stream:

            if event.type == "request_info":
                pending[event.request_id] = event.data
            
            elif event.type == "output":
                print(
                    "\nFINAL RECORD\n"
                    + str(event.data)
                )
                completed = True
        
        if completed:
            return
        
        if not pending:
            raise RuntimeError(
                "Workflow stopped without output "
                "or approval request"
            )
        
        responses = {}

        for request_id, request in pending.items():
            print("\n" + "-"*40)
            print("MANAGER APPROVAL REQUIRED")
            print(request.prompt)

            print(
                "Query review:",
                request.return_request["review"],
            )

            while True:

                answer = input(
                    "Type approve or rejected: "
                ).strip().lower()

                if answer in {"approve", "reject"}:
                    break
                
                print("Please type approve or reject.")

            responses[request_id] = answer


async def main() -> None:

    api_key = os.environ[
        "AZURE_OPENAI_API_KEY"
    ]

    base_url = os.environ[
        "AZURE_OPENAI_BASE_URL"
    ]

    model = os.environ[
        "AZURE_OPENAI_MODEL"
    ]

    with (
        BASE_DIR / "returns.json"
    ).open(encoding="utf-8") as file:
        return_requests = json.load(file)
    

    async with AsyncOpenAI(
        api_key=api_key,
        base_url=base_url,
    ) as client:
        chat_client = OpenAIChatClient(
            model=model,
            async_client=client,
        )

        for return_request in return_requests:

            print("\n"+"-"*40)

            print(
                f'REUQEST {return_request["request_id"]}: '
                f'{return_request['product']}'
            )

            workflow = build_workflow(chat_client)

            await run_one(workflow, return_request)


if __name__ == "__main__":
    asyncio.run(main())