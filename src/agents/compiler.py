from collections import defaultdict
from src.state import TripState

SLOT_ORDER = {
    "Morning": 0,
    "Breakfast": 1,
    "Afternoon": 2,
    "Lunch": 3,
    "Evening": 4,
    "Dinner": 5,
    "Night": 6,
}


def compiler_node(state: TripState) -> dict:
    """Compiles the approved structured state into a final Markdown itinerary."""
    ledger = state["budget_ledger"]
    flight = state.get("selected_flight") or {}
    stay = state.get("selected_stay") or {}
    activities = state.get("activities") or []
    logs = list(state.get("agent_logs", []))

    total_actual = (
        ledger.get("flights_actual", 0.0)
        + ledger.get("stays_actual", 0.0)
        + ledger.get("activities_actual", 0.0)
    )
    remaining = ledger["total_budget"] - total_actual

    lines = [
        f"# Trip Itinerary: {state['origin']} → {state['destination']}",
        f"**Dates:** {state['start_date']} to {state['end_date']} ({state['num_days']} days)",
        "",
    ]

    if state.get("critique"):
        lines.append(f"> **Budget Note:** {state['critique']}")
        lines.append("")

    # Budget Summary
    lines.extend([
        "## Budget Breakdown",
        f"- **Total Budget:** ₹{ledger['total_budget']:,.2f}",
        f"- **Flights:** ₹{ledger.get('flights_actual', 0.0):,.2f}",
        f"- **Stays:** ₹{ledger.get('stays_actual', 0.0):,.2f}",
        f"- **Activities:** ₹{ledger.get('activities_actual', 0.0):,.2f}",
        f"- **Total Spent:** ₹{total_actual:,.2f}",
        f"- **Remaining:** ₹{remaining:,.2f}",
        "",
    ])

    # Flight Details
    if flight:
        lines.extend([
            "## Flight",
            f"- **{flight.get('airline', 'N/A')} ({flight.get('flight_number', 'N/A')})**",
            f"- Departure: {flight.get('departure_time', 'N/A')} | Arrival: {flight.get('arrival_time', 'N/A')}",
            f"- Duration: {flight.get('duration', 'N/A')} | Stops: {flight.get('stops', 0)} | Price: ₹{flight.get('price', 0.0):,.2f}",
            "",
        ])

    # Stay Details
    if stay:
        lines.extend([
            "## Accommodation",
            f"- **{stay.get('name', 'N/A')}** ({stay.get('neighborhood', 'N/A')}, Rating: {stay.get('rating', 'N/A')}/5)",
            f"- Rate: ₹{stay.get('price_per_night', 0.0):,.2f}/night | Total: ₹{stay.get('total_price', 0.0):,.2f}",
            "",
        ])

    # Day-by-Day Plan (sorted Morning -> Afternoon -> Evening)
    lines.append("## Day-by-Day Activities")
    by_day = defaultdict(list)
    for act in activities:
        by_day[act["day"]].append(act)

    for day in sorted(by_day.keys()):
        lines.append(f"### Day {day}")
        day_acts = sorted(by_day[day], key=lambda a: SLOT_ORDER.get(a["time_slot"], 99))
        for act in day_acts:
            lines.append(
                f"- **{act['time_slot']}:** {act['name']} "
                f"({act['category']}, ~{act['duration_hours']}h, ₹{act['estimated_cost']:,.2f}) — {act.get('notes', '')}"
            )
        lines.append("")

    itinerary = "\n".join(lines)
    logs.append("[Compiler] Final day-by-day itinerary compiled successfully.")

    return {
        "final_itinerary": itinerary,
        "agent_logs": logs,
    }