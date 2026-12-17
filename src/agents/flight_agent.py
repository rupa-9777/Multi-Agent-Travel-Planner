from src.state import TripState
from src.tools.serpapi_tools import search_flights


def _build_alternative_transport(origin: str, destination: str, start_date: str) -> dict:
    """Returns a fallback transport suggestion with estimated INR budgets when no flights are available."""
    return {
        "airline": "No Flights Available",
        "flight_number": "ALT-MODE",
        "departure_time": start_date,
        "arrival_time": "Check schedule",
        "duration": "Varies by mode",
        "stops": 0,
        "price": 1200.0,  # Conservative baseline estimate (e.g., Train 3A/Sleeper)
        "booking_url": "https://www.irctc.co.in/",
        "is_alternative": True,
        "alternatives": [
            f"**Train (IRCTC):** Check direct/overnight trains from {origin} to {destination} — *Est. ₹600 – ₹2,500* (Sleeper / 3AC / 2AC).",
            f"**Intercity Bus:** Check AC sleeper/seater buses via RedBus or state transport (APSRTC / KSRTC / SETC) — *Est. ₹900 – ₹2,200*.",
            f"**Road / Cab:** Consider a self-drive rental or outstation cab (best if under ~400 km) — *Est. ₹3,500 – ₹8,500+* depending on distance & fuel.",
        ],
    }


def flight_agent_node(state: TripState) -> dict:
    """Selects a flight option based on budget and critic feedback, or suggests alternatives."""
    flights = search_flights(
        origin=state["origin"],
        destination=state["destination"],
        start_date=state["start_date"],
        end_date=state["end_date"],
    )

    ledger = dict(state["budget_ledger"])
    flight_budget = ledger["flights_allocated"]
    logs = list(state.get("agent_logs", []))

    if not flights:
        alt = _build_alternative_transport(
            state["origin"], state["destination"], state["start_date"]
        )
        ledger["flights_actual"] = alt["price"]
        logs.append(
            f"[Flight Agent] No flights available from {state['origin']} to {state['destination']} "
            f"on {state['start_date']}. Suggesting alternative transport (Est. ₹{alt['price']:,.2f} baseline for Train)."
        )
        return {
            "selected_flight": alt,
            "budget_ledger": ledger,
            "agent_logs": logs,
        }

    # Sort flights cheapest first
    flights_by_price = sorted(flights, key=lambda f: f["price"])

    if state.get("needs_revision", False):
        chosen = flights_by_price[0]
        reason = "switched to cheapest option due to budget critique"
    else:
        affordable = [f for f in flights if f["price"] <= flight_budget]
        if affordable:
            chosen = sorted(affordable, key=lambda f: (f["stops"], f["price"]))[0]
            reason = f"best flight within ₹{flight_budget:,.2f} allocation"
        else:
            chosen = flights_by_price[0]
            reason = f"no flight under ₹{flight_budget:,.2f}, picked cheapest available"

    ledger["flights_actual"] = chosen["price"]
    logs.append(
        f"[Flight Agent] Selected {chosen['airline']} {chosen['flight_number']} "
        f"(₹{chosen['price']:,.2f}, {chosen['stops']} stops) - {reason}."
    )

    return {
        "selected_flight": chosen,
        "budget_ledger": ledger,
        "agent_logs": logs,
    }