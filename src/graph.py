from langgraph.graph import StateGraph, END
from src.state import TripState
from src.agents.orchestrator import orchestrator_node
from src.agents.flight_agent import flight_agent_node
from src.agents.stay_agent import stay_agent_node
from src.agents.activities_agent import activities_agent_node
from src.agents.critic_node import critic_node
from src.agents.compiler import compiler_node


def should_revise(state: TripState) -> str:
    """Conditional edge: loops back if Critic rejected the plan, else compiles."""
    if state.get("needs_revision", False):
        return "revise"
    return "compile"


def build_travel_graph():
    """Constructs and compiles the LangGraph multi-agent workflow."""
    workflow = StateGraph(TripState)

    # Register all agent nodes
    workflow.add_node("orchestrator", orchestrator_node)
    workflow.add_node("flight_agent", flight_agent_node)
    workflow.add_node("stay_agent", stay_agent_node)
    workflow.add_node("activities_agent", activities_agent_node)
    workflow.add_node("critic", critic_node)
    workflow.add_node("compiler", compiler_node)

    # Define entry point and sequential flow
    workflow.set_entry_point("orchestrator")
    workflow.add_edge("orchestrator", "flight_agent")
    workflow.add_edge("flight_agent", "stay_agent")
    workflow.add_edge("stay_agent", "activities_agent")
    workflow.add_edge("activities_agent", "critic")

    # Conditional negotiation/retry loop
    workflow.add_conditional_edges(
        "critic",
        should_revise,
        {
            "revise": "flight_agent",
            "compile": "compiler",
        },
    )

    workflow.add_edge("compiler", END)
    return workflow.compile()


if __name__ == "__main__":
    app = build_travel_graph()

    # Deliberately tight budget ($650) so you can watch the Critic reject & re-plan!
    initial_state = {
        "origin": "MAA",
        "destination": "GOI",
        "start_date": "2026-12-20",
        "end_date": "2026-12-23",
        "num_days": 3,
        "total_budget": 50000.0,
        "interests": ["Food", "Culture", "Beach"],
    }

    result = app.invoke(initial_state)

    print("\n=== AGENT THINKING LOG ===")
    for log in result["agent_logs"]:
        print(log)

    print("\n=== FINAL ITINERARY ===\n")
    print(result["final_itinerary"])