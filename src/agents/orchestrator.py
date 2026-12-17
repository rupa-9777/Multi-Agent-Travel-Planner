from datetime import datetime
from src.state import TripState


def orchestrator_node(state: TripState) -> dict:
    """Initializes the trip duration, budget ledger, and agent logs."""
    start = datetime.strptime(state["start_date"], "%Y-%m-%d")
    end = datetime.strptime(state["end_date"], "%Y-%m-%d")
    num_days = max(1, (end - start).days)

    total_budget = float(state["total_budget"])
    flights_alloc = round(total_budget * 0.40, 2)
    stays_alloc = round(total_budget * 0.35, 2)
    activities_alloc = round(total_budget * 0.25, 2)

    ledger = {
        "total_budget": total_budget,
        "flights_allocated": flights_alloc,
        "stays_allocated": stays_alloc,
        "activities_allocated": activities_alloc,
        "flights_actual": 0.0,
        "stays_actual": 0.0,
        "activities_actual": 0.0,
    }

    logs = list(state.get("agent_logs", []))
    logs.append(
        f"[Orchestrator] Initialized trip to {state['destination']} "
        f"({num_days} days, ₹{total_budget:,.2f} total). "
        f"Budget split -> Flights: ₹{flights_alloc:,.2f}, "
        f"Stays: ₹{stays_alloc:,.2f}, Activities: ₹{activities_alloc:,.2f}"
    )

    return {
        "num_days": num_days,
        "budget_ledger": ledger,
        "agent_logs": logs,
        "needs_revision": False,
        "revision_count": 0,
    }