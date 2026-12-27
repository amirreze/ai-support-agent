"""Gemini tool-calling loop for NovaCloud customer support."""

import json
import os
import time
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from . import tools

MODEL_NAME = "gemini-3.5-flash-lite"
MAX_TOOL_STEPS = 4
MAX_RETRIES = 3
RETRY_BASE_DELAY_S = 2
CALL_SPACING_S = 5

TOOL_FUNCTIONS = {
    "lookup_customer": tools.lookup_customer,
    "check_invoice_status": tools.check_invoice_status,
    "issue_refund": tools.issue_refund,
    "create_support_ticket": tools.create_support_ticket,
}

TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="lookup_customer",
        description="Look up a NovaCloud customer by their exact email address.",
        parameters=types.Schema(
            type="OBJECT",
            properties={"email": types.Schema(type="STRING")},
            required=["email"],
        ),
    ),
    types.FunctionDeclaration(
        name="check_invoice_status",
        description="Look up the status and details of an invoice by ID.",
        parameters=types.Schema(
            type="OBJECT",
            properties={"invoice_id": types.Schema(type="STRING")},
            required=["invoice_id"],
        ),
    ),
    types.FunctionDeclaration(
        name="issue_refund",
        description=(
            "Request a refund for an invoice. Refunds under $50 are automatic; "
            "refunds of $50 or more are escalated for approval."
        ),
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "invoice_id": types.Schema(type="STRING"),
                "reason": types.Schema(type="STRING"),
            },
            required=["invoice_id", "reason"],
        ),
    ),
    types.FunctionDeclaration(
        name="create_support_ticket",
        description="Create a support ticket for a known customer.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "email": types.Schema(type="STRING"),
                "issue": types.Schema(type="STRING"),
                "priority": types.Schema(
                    type="STRING",
                    enum=["low", "medium", "high"],
                ),
            },
            required=["email", "issue", "priority"],
        ),
    ),
]


def _api_status_code(error: errors.APIError) -> int | None:
    """Get an API error's HTTP status across SDK error subclasses."""
    return getattr(error, "code", None) or getattr(error, "status_code", None)


def _generate_content(
    client: genai.Client,
    contents: list[types.Content],
    previous_call_at: float | None,
) -> tuple[Any, float]:
    """Call Gemini with spacing and bounded retries for transient errors."""
    for attempt in range(MAX_RETRIES + 1):
        if previous_call_at is not None:
            elapsed = time.monotonic() - previous_call_at
            if elapsed < CALL_SPACING_S:
                time.sleep(CALL_SPACING_S - elapsed)
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(function_declarations=TOOL_DECLARATIONS)],
                    temperature=0.2,
                ),
            )
            return response, time.monotonic()
        except errors.APIError as error:
            if _api_status_code(error) not in {429, 503} or attempt >= MAX_RETRIES:
                raise
            time.sleep(RETRY_BASE_DELAY_S * (2**attempt))
            previous_call_at = time.monotonic()
    raise RuntimeError("Gemini request retry loop ended unexpectedly.")


def run_agent(customer_message: str) -> dict:
    """Run a customer message through Gemini and its available support tools."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing; add it to your .env file.")

    client = genai.Client(api_key=api_key)
    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=(
                        "You are NovaCloud's careful customer-support assistant. "
                        "Use tools for account, invoice, refund, and ticket actions. "
                        "Never invent customer or invoice details. If a required "
                        "email or invoice ID is missing, ask a brief clarifying "
                        "question instead of guessing. Create a support ticket for "
                        "actionable technical problems when the customer's email is "
                        "available. Set priority to high for outages or blocked "
                        "production access, medium for degraded core features, and "
                        "low for minor questions. Explain escalated refunds as "
                        "pending approval and do not claim they were refunded.\n\n"
                        f"Customer message: {customer_message}"
                    )
                )
            ],
        )
    ]
    tools_called: list[dict] = []
    guardrail_triggered = False
    previous_call_at: float | None = None
    started_at = time.monotonic()

    for step in range(MAX_TOOL_STEPS + 1):
        response, previous_call_at = _generate_content(
            client, contents, previous_call_at
        )
        candidate_content = (
            response.candidates[0].content
            if response.candidates
            else None
        )
        if candidate_content is None:
            final_reply = response.text or ""
            break

        function_calls = [
            part.function_call
            for part in (candidate_content.parts or [])
            if part.function_call is not None
        ]
        if not function_calls:
            final_reply = response.text or ""
            break

        if step == MAX_TOOL_STEPS:
            final_reply = (
                "I couldn't complete that request within the tool-call limit. "
                "Please try again or contact NovaCloud support."
            )
            break

        contents.append(candidate_content)
        for function_call in function_calls:
            name = function_call.name
            if name not in TOOL_FUNCTIONS:
                raise ValueError(f"Gemini requested unknown tool: {name}")
            arguments = dict(function_call.args or {})
            result = TOOL_FUNCTIONS[name](**arguments)
            tools_called.append(
                {"name": name, "arguments": arguments, "result": result}
            )
            if result.get("status") == "escalated_for_approval":
                guardrail_triggered = True
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_function_response(
                            name=name,
                            response=result,
                        )
                    ],
                )
            )
    return {
        "final_reply": final_reply,
        "tools_called": tools_called,
        "guardrail_triggered": guardrail_triggered,
        "latency_s": round(time.monotonic() - started_at, 3),
    }
