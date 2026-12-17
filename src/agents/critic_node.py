from src.state import TripState

MAX_REVISIONS = 3


def critic_node(state: TripState) -> dict:
    """Validates total cost in pure Python and triggers revision if over budget."""
    ledger = state["budget_ledger"]
    total_budget = ledger["total_budget"]
    flights_cost = ledger.get("flights_actual", 0.0)
    stays_cost = ledger.get("stays_actual", 0.0)
    activities_cost = ledger.get("activities_actual", 0.0)

    total_actual = round(flights_cost + stays_cost + activities_cost, 2)
    diff = round(total_actual - total_budget, 2)
    revision_count = state.get("revision_count", 0)
    logs = list(state.get("agent_logs", []))

    if total_actual <= total_budget:
        logs.append(
            f"[Critic] APPROVED! Total cost ${total_actual:.2f} is within "
            f"${total_budget:.2f} budget (${total_budget - total_actual:.2f} remaining)."
        )
        return {
            "needs_revision": False,
            "critique": None,
            "agent_logs": logs,
        }

    if revision_count >= MAX_REVISIONS:
        critique = (
            f"Best-effort plan: exceeded ${total_budget:.2f} budget by ${diff:.2f} "
            f"after {MAX_REVISIONS} revision attempts."
        )
        logs.append(f"[Critic] MAX RETRIES REACHED. {critique}")
        return {
            "needs_revision": False,
            "critique": critique,
            "agent_logs": logs,
        }

    new_count = revision_count + 1
    critique = (
        f"Total cost ${total_actual:.2f} exceeds budget ${total_budget:.2f} by ${diff:.2f}. "
        f"(Flights: ${flights_cost:.2f}, Stays: ${stays_cost:.2f}, Activities: ${activities_cost:.2f}). "
        f"Agents: please downgrade to cheaper options."
    )
    logs.append(f"[Critic] REJECTED (attempt {new_count}/{MAX_REVISIONS}): {critique}")

    return {
        "needs_revision": True,
        "revision_count": new_count,
        "critique": critique,
        "agent_logs": logs,
    }