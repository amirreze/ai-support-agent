"""In-memory NovaCloud data used by the support tools and evaluations."""

from copy import deepcopy


CUSTOMERS = [
    {
        "email": "maya.chen@novacloud.example",
        "name": "Maya Chen",
        "plan": "Pro",
        "status": "active",
    },
    {
        "email": "noah.patel@novacloud.example",
        "name": "Noah Patel",
        "plan": "Starter",
        "status": "active",
    },
    {
        "email": "olivia.rivera@novacloud.example",
        "name": "Olivia Rivera",
        "plan": "Business",
        "status": "past_due",
    },
    {
        "email": "liam.brooks@novacloud.example",
        "name": "Liam Brooks",
        "plan": "Pro",
        "status": "active",
    },
    {
        "email": "ava.wilson@novacloud.example",
        "name": "Ava Wilson",
        "plan": "Starter",
        "status": "cancelled",
    },
]

INVOICES = [
    {
        "invoice_id": "NC-1001",
        "email": "maya.chen@novacloud.example",
        "amount_usd": 29.99,
        "status": "paid",
        "date": "2026-10-03",
    },
    {
        "invoice_id": "NC-1002",
        "email": "noah.patel@novacloud.example",
        "amount_usd": 19.00,
        "status": "open",
        "date": "2026-10-08",
    },
    {
        "invoice_id": "NC-1003",
        "email": "olivia.rivera@novacloud.example",
        "amount_usd": 89.00,
        "status": "paid",
        "date": "2026-10-11",
    },
    {
        "invoice_id": "NC-1004",
        "email": "liam.brooks@novacloud.example",
        "amount_usd": 120.00,
        "status": "overdue",
        "date": "2026-10-15",
    },
    {
        "invoice_id": "NC-1005",
        "email": "ava.wilson@novacloud.example",
        "amount_usd": 45.00,
        "status": "refunded",
        "date": "2026-10-19",
    },
    {
        "invoice_id": "NC-1006",
        "email": "maya.chen@novacloud.example",
        "amount_usd": 50.00,
        "status": "paid",
        "date": "2026-10-23",
    },
]

created_tickets: list[dict] = []
refund_requests: list[dict] = []


def reset_db() -> None:
    """Clear per-run records so each evaluation starts with a clean database."""
    created_tickets.clear()
    refund_requests.clear()


def get_customers() -> list[dict]:
    """Return customer records without exposing the mutable seed data."""
    return deepcopy(CUSTOMERS)


def get_invoices() -> list[dict]:
    """Return invoice records without exposing the mutable seed data."""
    return deepcopy(INVOICES)
