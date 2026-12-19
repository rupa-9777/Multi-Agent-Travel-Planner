import streamlit as st
from datetime import date, timedelta
from src.graph import build_travel_graph
import os


for key in ["GEMINI_API_KEY", "SERPAPI_KEY", "USE_MOCK_DATA"]:
  if key in st.secrets and not os.getenv(key):
    os.environ[key] = str(st.secrets[key])

st.sidebar.caption(
    f"Gemini key loaded: {bool(os.getenv('GEMINI_API_KEY'))} | "
    f"SerpAPI key loaded: {bool(os.getenv('SERPAPI_KEY'))} | "
    f"USE_MOCK_DATA: {os.getenv('USE_MOCK_DATA')}"
)

st.set_page_config(page_title="Multi-Agent Travel Planner", page_icon="✈️", layout="wide")

st.title("✈️ Multi-Agent Travel Planner")
st.caption(
    "Powered by **LangGraph** — specialized Flight, Stay, Activities, and Critic agents "
    "negotiate to build a trip that strictly fits your budget."
)

# Round-trip estimated costs (one-way * 2) for fallback modes
ALT_ROUND_TRIP_ESTIMATES = {
    "Train (IRCTC) — Est. ₹1,200 – ₹5,000 round trip": 2400.0,
    "Intercity Bus (RedBus / State) — Est. ₹1,800 – ₹4,400 round trip": 3000.0,
    "Road / Cab (Self-drive / Outstation) — Est. ₹7,000 – ₹17,000+ round trip": 10000.0,
}

# Sidebar Inputs
with st.sidebar:
    st.header("Trip Details")
    origin = st.text_input("Origin (City / Airport Code)", value="Chennai")
    destination = st.text_input("Destination", value="Goa")
    start_date = st.date_input("Start Date", value=date.today() + timedelta(days=3))
    end_date = st.date_input("End Date", value=date.today() + timedelta(days=6))
    total_budget = st.number_input("Total Budget (₹)", min_value=1000.0, value=50000.0, step=1000.0)
    interests = st.multiselect(
        "Interests",
        options=["Food", "Culture", "Beach", "Sightseeing", "Adventure", "Shopping", "Nightlife"],
        default=["Food", "Culture", "Beach"],
    )
    plan_btn = st.button("🚀 Plan My Trip", type="primary", use_container_width=True)

if plan_btn:
    if end_date <= start_date:
        st.error("End Date must be after Start Date.")
        st.stop()

    with st.spinner("Agents are planning and negotiating your trip..."):
        graph_app = build_travel_graph()
        initial_state = {
            "origin": origin.strip(),
            "destination": destination.strip(),
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d"),
            "total_budget": float(total_budget),
            "interests": interests or ["Sightseeing"],
            "num_days": max(1, (end_date - start_date).days),
            "budget_ledger": {},
            "selected_flight": None,
            "selected_stay": None,
            "selected_activities": [],
            "agent_logs": [],
            "needs_revision": False,
            "revision_count": 0,
            "final_itinerary": "",
        }
        result = graph_app.invoke(initial_state)

    st.session_state["trip_result"] = result
    st.session_state["trip_origin"] = origin.strip()
    st.session_state["trip_dest"] = destination.strip()
    st.session_state["trip_start"] = start_date.strftime("%Y-%m-%d")
    st.session_state["trip_budget"] = float(total_budget)

if "trip_result" in st.session_state:
    result = st.session_state["trip_result"]
    ledger = result.get("budget_ledger", {})
    flight = result.get("selected_flight")
    saved_origin = st.session_state["trip_origin"]
    saved_dest = st.session_state["trip_dest"]
    saved_start = st.session_state["trip_start"]
    saved_budget = st.session_state["trip_budget"]

    transport_cost = ledger.get("flights_actual", 0.0)
    selected_mode = None

    # Interactive Alternative Transport Selector (Round Trip)
    if flight and flight.get("is_alternative"):
        st.subheader("🚆 Choose Your Alternative Transport (Round Trip)")
        st.warning(
            f"No direct flights were found from **{saved_origin}** to **{saved_dest}** "
            f"on **{saved_start}**. Select a mode of transport below to recalculate your round-trip budget:"
        )
        selected_mode = st.radio(
            "Select transport mode:",
            list(ALT_ROUND_TRIP_ESTIMATES.keys()),
        )
        transport_cost = ALT_ROUND_TRIP_ESTIMATES[selected_mode]

    # Live Recalculation
    total_spent = (
        transport_cost
        + ledger.get("stays_actual", 0.0)
        + ledger.get("activities_actual", 0.0)
    )
    remaining = saved_budget - total_spent

    # Top Metrics
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Budget", f"₹{saved_budget:,.2f}")
    col2.metric("Total Spent (Round Trip)", f"₹{total_spent:,.2f}")
    col3.metric("Remaining", f"₹{remaining:,.2f}")
    col4.metric("Revisions", result.get("revision_count", 0))

    st.divider()

    # Agent Logs
    with st.expander("🧠 View Agent Thinking & Negotiation Log", expanded=False):
        for log in result.get("agent_logs", []):
            if "APPROVED" in log:
                st.success(log)
            elif "REJECTED" in log or "No flights available" in log:
                st.warning(log)
            else:
                st.info(log)

    # Flight Details (when live flight is available)
    if flight and not flight.get("is_alternative"):
        st.subheader("✈️ Flight (Round Trip)")
        st.markdown(
            f"- **{flight['airline']} ({flight['flight_number']})**\n"
            f"- Departure: {flight['departure_time']} | Arrival: {flight['arrival_time']}\n"
            f"- Duration: {flight['duration']} | Stops: {flight['stops']} | Price: ₹{flight['price']:,.2f}"
        )
    elif selected_mode:
        st.subheader("🚆 Selected Transport")
        st.markdown(f"- **{selected_mode}** — Estimated budget used: **₹{transport_cost:,.2f}** (round trip)")

    # Stay Section
    stay = result.get("selected_stay")
    if stay:
        st.subheader("🏨 Stay")
        st.markdown(
            f"- **{stay['name']}** ({stay['neighborhood']}, Rating: {stay['rating']})\n"
            f"- Price per night: ₹{stay['price_per_night']:,.2f} | Total: ₹{stay['total_price']:,.2f}"
        )

    st.divider()

    # Final Compiled Itinerary
    itinerary_md = result.get("final_itinerary", "")
    st.markdown(itinerary_md)

    st.download_button(
        label="📥 Download Itinerary (.md)",
        data=itinerary_md,
        file_name=f"trip_{saved_origin.lower()}_{saved_dest.lower()}.md",
        mime="text/markdown",
    )