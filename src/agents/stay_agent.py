from src.state import TripState
from src.tools.serpapi_tools import search_hotels


def stay_agent_node(state: TripState) -> dict:
    """Selects a hotel/stay based on rating, budget allocation, and critic feedback."""
    hotels = search_hotels(
        destination=state["destination"],
        start_date=state["start_date"],
        end_date=state["end_date"],
        num_days=state["num_days"],
    )

    ledger = dict(state["budget_ledger"])
    stay_budget = ledger["stays_allocated"]
    logs = list(state.get("agent_logs", []))

    if not hotels:
        logs.append("[Stay Agent] No hotels returned by API. Using fallback ₹0 placeholder.")
        return {
            "selected_stay": None,
            "budget_ledger": ledger,
            "agent_logs": logs,
        }

    # Sort hotels cheapest first
    hotels_by_price = sorted(hotels, key=lambda h: h["total_price"])

    if state.get("needs_revision", False):
        # Critic flagged a budget issue -> downgrade to the cheapest stay
        chosen = hotels_by_price[0]
        reason = "switched to cheapest stay due to budget critique"
    else:
        # First pass -> pick the highest-rated stay within allocation
        affordable = [h for h in hotels if h["total_price"] <= stay_budget]
        if affordable:
            chosen = sorted(affordable, key=lambda h: (-h["rating"], h["total_price"]))[0]
            reason = f"highest-rated stay within ₹{stay_budget:,.2f} allocation"
        else:
            chosen = hotels_by_price[0]
            reason = f"no stay under ₹{stay_budget:,.2f}, picked cheapest available"

    ledger["stays_actual"] = chosen["total_price"]
    logs.append(
        f"[Stay Agent] Selected {chosen['name']} ({chosen['neighborhood']}, "
        f"rating {chosen['rating']}) for ₹{chosen['total_price']:,.2f} total - {reason}."
    )

    return {
        "selected_stay": chosen,
        "budget_ledger": ledger,
        "agent_logs": logs,
    }