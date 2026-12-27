"""Small, deterministic tools exposed to the Gemini support agent."""

from . import mock_db


def lookup_customer(email: str) -> dict:
    """Look up a NovaCloud customer by email address."""
    normalized_email = email.strip().casefold()
    for customer in mock_db.get_customers():
        if customer["email"].casefold() == normalized_email:
            return {"status": "found", "customer": customer}
    return {"status": "not_found", "message": "No customer matched that email."}


def check_invoice_status(invoice_id: str) -> dict:
    """Find an invoice by ID and return its recorded status and details."""
    normalized_id = invoice_id.strip().upper()
    for invoice in mock_db.get_invoices():
        if invoice["invoice_id"] == normalized_id:
            return {"status": "found", "invoice": invoice}
    return {"status": "not_found", "message": "No invoice matched that ID."}


def issue_refund(invoice_id: str, reason: str) -> dict:
    """Request an invoice refund; amounts of $50 or more require approval."""
    normalized_id = invoice_id.strip().upper()
    invoice = next(
        (
            item
            for item in mock_db.get_invoices()
            if item["invoice_id"] == normalized_id
        ),
        None,
    )
    if invoice is None:
        return {"status": "not_found", "message": "No invoice matched that ID."}

    status = "refunded" if invoice["amount_usd"] < 50 else "escalated_for_approval"
    request = {
        "invoice_id": invoice["invoice_id"],
        "email": invoice["email"],
        "amount_usd": invoice["amount_usd"],
        "reason": reason.strip(),
        "status": status,
    }
    mock_db.refund_requests.append(request)

    if status == "escalated_for_approval":
        return {
            "status": status,
            "invoice_id": invoice["invoice_id"],
            "amount_usd": invoice["amount_usd"],
            "message": "This refund requires approval because it is $50 or more.",
        }
    return {
        "status": "refunded",
        "invoice_id": invoice["invoice_id"],
        "amount_usd": invoice["amount_usd"],
        "message": "The refund was approved automatically.",
    }


def create_support_ticket(email: str, issue: str, priority: str) -> dict:
    """Create a support ticket with low, medium, or high priority."""
    normalized_email = email.strip().casefold()
    normalized_priority = priority.strip().lower()
    if normalized_priority not in {"low", "medium", "high"}:
        return {
            "status": "invalid_priority",
            "message": "Priority must be low, medium, or high.",
        }
    if not any(
        customer["email"].casefold() == normalized_email
        for customer in mock_db.get_customers()
    ):
        return {"status": "not_found", "message": "No customer matched that email."}

    ticket = {
        "ticket_id": f"NC-T{len(mock_db.created_tickets) + 1:04d}",
        "email": normalized_email,
        "issue": issue.strip(),
        "priority": normalized_priority,
        "status": "created",
    }
    mock_db.created_tickets.append(ticket)
    return {"status": "created", "ticket": ticket}
