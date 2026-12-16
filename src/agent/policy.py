"""Pure, deterministic return-eligibility rules (no LLM). Shared by MCP server and eval."""
from datetime import date, datetime

RETURN_WINDOW_DAYS = 30
HIGH_VALUE_LIMIT = 10_000          # INR; strictly above -> human review
MAX_RETURNS_90D = 3                # >= this -> abuse flag
NON_RETURNABLE = {"innerwear", "perishables", "digital", "personalised"}

def check_policy(status, category, amount, delivered_date, prior_returns_90d, is_final_sale, as_of=None):
    today = datetime.strptime(as_of, "%Y-%m-%d").date() if as_of else date.today()
    if status == "refunded":
        return "escalated", "ALREADY_REFUNDED"
    if status != "delivered" or not delivered_date:
        return "escalated", "NOT_DELIVERED"
    if is_final_sale or (category or "").lower() in NON_RETURNABLE:
        return "escalated", "NON_RETURNABLE_ITEM"
    days = (today - datetime.strptime(delivered_date, "%Y-%m-%d").date()).days
    if days > RETURN_WINDOW_DAYS:
        return "escalated", "WINDOW_EXPIRED"
    if amount > HIGH_VALUE_LIMIT:
        return "escalated", "HIGH_VALUE"
    if prior_returns_90d >= MAX_RETURNS_90D:
        return "escalated", "RETURN_ABUSE_FLAG"
    return "approved", "ELIGIBLE"
