import os
import json
import re
from collections import defaultdict
from google import genai
from google.genai import types
from src.state import TripState
from src.tools.serpapi_tools import search_activities
from dotenv import load_dotenv

load_dotenv()
SLOT_ORDER = {
    "Morning": 0,
    "Breakfast": 1,
    "Afternoon": 2,
    "Lunch": 3,
    "Evening": 4,
    "Dinner": 5,
    "Night": 6,
}

MAIN_SLOTS = {"Morning", "Afternoon", "Evening"}


def _curate_with_gemini(
    destination: str,
    num_days: int,
    interests: list[str],
    activity_budget: float,
    raw_activities: list[dict],
) -> list[dict] | None:
    """Uses Gemini to turn raw Google Maps results into a realistic, balanced, accurately priced itinerary."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return None

    client = genai.Client(api_key=api_key)

    prompt = f"""You are an expert local travel planner for India.
Create a realistic, balanced, day-by-day itinerary for **{destination}** ({num_days} days).

Interests: {', '.join(interests) if interests else 'Sightseeing, Food'}
Total Activities + Meals Budget: ₹{activity_budget:,.0f}

Here are candidate places fetched from Google Maps (may contain duplicates, grocery stores, junctions, or inaccurate scraped prices):
{json.dumps(raw_activities, ensure_ascii=False, indent=2)}

RULES (follow strictly):
1. Every day (Day 1 to Day {num_days}) MUST be balanced and include:
   - Morning (real sightseeing/nature/temple/park/wildlife sanctuary)
   - Breakfast (real cafe/tiffin center/restaurant near the Morning spot)
   - Afternoon (mall like SRMT Mall, museum, or indoor spot)
   - Lunch (real restaurant near the Afternoon spot)
   - Evening (beach, park, sunset point, or landmark)
   - Dinner (real restaurant near the Evening spot)
   - Night (only if "Nightlife" is in Interests; max 1 spot per day)
2. REMOVE junk/non-tourist pins (e.g., DMart, grocery stores, supermarkets, junctions, bus stops, colonies, random playgrounds).
3. You MAY add iconic must-visit landmarks or malls in {destination} if missing from the candidate list (e.g., Coringa Wildlife Sanctuary or SRMT Mall in Kakinada).
4. Fix unrealistic prices:
   - Beaches, parks, temples, malls (entry) = ₹0
   - Museums, wildlife sanctuaries, lighthouses = ₹20–₹200
   - Breakfast = ₹100–₹250 | Lunch/Dinner = ₹250–₹500
   - Keep the total sum across all days reasonably within ₹{activity_budget:,.0f}.
5. Never repeat the same place twice across days.
6. Return ONLY a valid JSON array (no markdown fences, no extra text) where each object has:
   "day" (int), "time_slot" (one of "Morning","Breakfast","Afternoon","Lunch","Evening","Dinner","Night"),
   "name" (str), "category" (str), "estimated_cost" (float), "duration_hours" (float), "notes" (str).
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.3,
                response_mime_type="application/json",
            ),
        )
        text = response.text.strip()
        # Strip accidental markdown fences if present
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.MULTILINE).strip()
        curated = json.loads(text)
        if isinstance(curated, list) and len(curated) > 0:
            return curated
    except Exception as e:
        print(f"[Activities Agent] Gemini curation failed, falling back to rules: {e}")

    return None


def activities_agent_node(state: TripState) -> dict:
    """Curates balanced daily activities using Gemini (with rule-based fallback)."""
    raw_activities = search_activities(
        destination=state["destination"],
        interests=state.get("interests", []),
        num_days=state["num_days"],
    )

    ledger = dict(state["budget_ledger"])
    activity_budget = ledger["activities_allocated"]
    logs = list(state.get("agent_logs", []))

    # 1. Try Gemini LLM curation first
    curated = _curate_with_gemini(
        destination=state["destination"],
        num_days=state["num_days"],
        interests=state.get("interests", []),
        activity_budget=activity_budget,
        raw_activities=raw_activities,
    )

    if curated is not None:
        selected = sorted(
            curated,
            key=lambda a: (a["day"], SLOT_ORDER.get(a["time_slot"], 9)),
        )
        running_total = sum(float(a.get("estimated_cost", 0)) for a in selected)
        reason = f"curated {len(selected)} realistic slots via Gemini"
    elif state.get("needs_revision", False):
        # 2. Fallback rule-based trimming (sightseeing first, round-robin balanced)
        by_day = defaultdict(list)
        for act in raw_activities:
            by_day[act["day"]].append(act)
        for day in by_day:
            by_day[day].sort(
                key=lambda a: (0 if a["time_slot"] in MAIN_SLOTS else 1, a["estimated_cost"])
            )

        selected = []
        running_total = 0.0
        max_slots = max((len(v) for v in by_day.values()), default=0)
        for slot_idx in range(max_slots):
            for day in range(1, state["num_days"] + 1):
                if slot_idx < len(by_day[day]):
                    act = by_day[day][slot_idx]
                    if running_total + act["estimated_cost"] <= activity_budget or len(selected) < state["num_days"]:
                        selected.append(act)
                        running_total += act["estimated_cost"]

        selected.sort(key=lambda a: (a["day"], SLOT_ORDER.get(a["time_slot"], 9)))
        reason = "fallback balanced trimming due to budget critique"
    else:
        selected = sorted(
            raw_activities,
            key=lambda a: (a["day"], SLOT_ORDER.get(a["time_slot"], 9)),
        )
        running_total = sum(a["estimated_cost"] for a in selected)
        reason = f"fallback raw SerpAPI ({len(selected)} slots)"

    ledger["activities_actual"] = round(running_total, 2)
    logs.append(
        f"[Activities Agent] Selected {len(selected)} activities totaling "
        f"₹{running_total:,.2f} (budget: ₹{activity_budget:,.2f}) - {reason}."
    )

    return {
        "activities": selected,
        "budget_ledger": ledger,
        "agent_logs": logs,
    }