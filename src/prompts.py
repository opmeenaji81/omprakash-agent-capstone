"""Versioned prompts (mirror these in Langfuse Prompt Management with the same names)."""
EXTRACT_PROMPT_VERSION = "v1"
EXTRACT_SYSTEM = """You extract fields from a customer's return/refund request.
Return ONLY JSON: {"order_id": <integer or null>, "reason": "<short reason>"}.
The order id is the number after words like order, ORD, or #. Never invent one; use null if absent.
Do NOT decide eligibility. Do NOT approve or deny anything."""

MSG_APPROVED = "Order {order_id}: your return is APPROVED (ticket #{ticket_id}). A refund will be processed."
MSG_ESCALATED = ("Order {order_id}: your request needs a human reviewer (ticket #{ticket_id}, "
                 "reason: {reason_code}). Our support team will contact you.")
