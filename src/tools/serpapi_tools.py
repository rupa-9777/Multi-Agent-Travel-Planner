import os
import re
import math
import json
import hashlib
from difflib import SequenceMatcher
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY")
USE_MOCK_DATA = os.getenv("USE_MOCK_DATA", "true").lower() == "true"

CACHE_DIR = Path("data/cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

CITY_TO_IATA = {
    "chennai": "MAA",
    "madras": "MAA",
    "goa": "GOI",
    "panaji": "GOI",
    "hyderabad": "HYD",
    "bengaluru": "BLR",
    "bangalore": "BLR",
    "mumbai": "BOM",
    "bombay": "BOM",
    "delhi": "DEL",
    "new delhi": "DEL",
    "kolkata": "CCU",
    "calcutta": "CCU",
    "kochi": "COK",
    "cochin": "COK",
    "pune": "PNQ",
    "ahmedabad": "AMD",
    "jaipur": "JAI",
    "visakhapatnam": "VTZ",
    "vizag": "VTZ",
    "vijayawada": "VGA",
    "tirupati": "TIR",
    "coimbatore": "CJB",
    "madurai": "IXM",
    "trivandrum": "TRV",
    "thiruvananthapuram": "TRV",
    "lucknow": "LKO",
    "varanasi": "VNS",
    "amritsar": "ATQ",
    "srinagar": "SXR",
    "udaipur": "UDR",
    "chandigarh": "IXC",
    "guwahati": "GAU",
    "bhubaneswar": "BBI",
    "indore": "IDR",
    "nagpur": "NAG",
    "goa north": "GOX",
    "mopa": "GOX",
    "rajahmundry": "RJA",
    "rajmundry": "RJA",
}

NIGHTLIFE_KEYWORDS = {
    "bar", "club", "nightclub", "pub", "lounge", "brewery",
    "casino", "disco", "cocktail", "rooftop", "night market",
}

FOOD_KEYWORDS = {
    "restaurant", "bakery", "cafe", "coffee", "sweet", "mithai",
    "food", "diner", "bistro", "ice cream", "tiffin", "breakfast",
    "biryani", "meals", "eatery", "hotel",
}

MALL_KEYWORDS = {"mall", "shopping", "plaza", "cineplex"}

LOW_VALUE_KEYWORDS = {
    "center", "junction", "circle", "bus stop", "railway", "colony",
    "road site", "cross", "signal", "auto stand", "playground",
}


def resolve_airport_code(location: str) -> str:
    """Converts a city name like 'Chennai' to its IATA code ('MAA'). Leaves 3-letter codes as-is."""
    cleaned = location.strip()
    if len(cleaned) == 3 and cleaned.isalpha():
        return cleaned.upper()
    return CITY_TO_IATA.get(cleaned.lower(), cleaned.upper())


def _is_nightlife_place(title: str, cat: str) -> bool:
    """Checks if a place is primarily a bar, club, lounge, or night market."""
    text = f"{title} {cat}".lower()
    return any(kw in text for kw in NIGHTLIFE_KEYWORDS)


def _is_mall_place(title: str, cat: str) -> bool:
    """Checks if a place is a shopping mall or plaza."""
    text = f"{title} {cat}".lower()
    return any(kw in text for kw in MALL_KEYWORDS)


def _is_food_place(title: str, cat: str) -> bool:
    """Checks if a place is a restaurant, cafe, bakery, or eatery."""
    text = f"{title} {cat}".lower()
    return any(kw in text for kw in FOOD_KEYWORDS)


def _is_low_value_place(title: str, cat: str) -> bool:
    """Filters out generic junctions, circles, bus stops, and random road pins."""
    text = f"{title} {cat}".lower()
    return any(kw in text for kw in LOW_VALUE_KEYWORDS)


def _is_duplicate_name(title: str, seen_names: set) -> bool:
    """Fuzzy-checks if a place name matches an already-added place (catches typos like Kakinada vs Kakinda)."""
    clean = title.lower().strip()
    for s in seen_names:
        if SequenceMatcher(None, clean, s).ratio() >= 0.80:
            return True
    return False


def _distance_km(lat1, lng1, lat2, lng2) -> float:
    """Calculates straight-line distance in km between two GPS points."""
    if None in (lat1, lng1, lat2, lng2):
        return 9999.0
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _find_nearest_food(
    target: Dict[str, Any],
    food_pool: List[Dict[str, Any]],
    used_names: set,
) -> Optional[Dict[str, Any]]:
    """Finds the closest unused restaurant/cafe to a sightseeing spot."""
    best = None
    best_dist = float("inf")
    for f in food_pool:
        if f["name"].lower() in used_names:
            continue
        d = _distance_km(target.get("lat"), target.get("lng"), f.get("lat"), f.get("lng"))
        if d < best_dist:
            best_dist = d
            best = f
    if best:
        used_names.add(best["name"].lower())
    return best


def _estimate_activity_cost(title: str, category: str, price_level: str = "") -> float:
    """Estimates realistic INR cost based on place type, name, and Google Maps price level."""
    text = f"{title} {category}".lower()

    # 1. Usually Free
    if any(kw in text for kw in ["beach", "temple", "church", "mosque", "gurudwara", "viewpoint", "point", "park", "garden", "lake", "waterfall", "street", "market", "bazaar", "bridge", "ghat", "promenade"]):
        return 0.0

    # 2. High-cost / Premium experiences
    if any(kw in text for kw in ["casino", "cruise", "yacht", "scuba", "bungee", "paraglid", "helicopter", "theme park", "water park", "resort", "nightclub", "club"]):
        return 2500.0

    # 3. Nightlife / Dining
    if any(kw in text for kw in ["bar", "pub", "lounge", "brewery", "rooftop", "shack", "cocktail"]):
        return 1800.0 if len(price_level) >= 3 else 1200.0

    # 4. Museums, Forts, Zoos, Monuments, Wildlife Sanctuaries (entry tickets)
    if any(kw in text for kw in ["museum", "fort", "palace", "zoo", "sanctuary", "safari", "aquarium", "planetarium", "monument", "eco park", "shilparamam"]):
        return 300.0

    # 5. Fallback using Google Maps price tier (if present)
    if price_level:
        return {1: 300.0, 2: 700.0, 3: 1500.0, 4: 3000.0}.get(len(price_level), 500.0)

    return 400.0


def _extract_inr_amount(text: str):
    """Extracts the first realistic INR ticket/spend amount from a Google snippet."""
    if not text:
        return None
    low = text.lower()
    if "free entry" in low or "no entry fee" in low or "entry is free" in low:
        return 0.0
    match = re.search(r"(?:₹|rs\.?|inr)\s*([\d,]+)", low)
    if match:
        amount = float(match.group(1).replace(",", ""))
        if 0 <= amount <= 15000:
            return amount
    return None


def _get_cache_path(prefix: str, params: Dict[str, Any]) -> Path:
    """Creates a unique filename for a query so we don't repeat API calls."""
    raw = f"{prefix}:{json.dumps(params, sort_keys=True)}"
    digest = hashlib.md5(raw.encode()).hexdigest()[:12]
    return CACHE_DIR / f"{prefix}_{digest}.json"


def _load_cache(path: Path):
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def _save_cache(path: Path, data: Any):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def _get_actual_or_estimated_cost(
    title: str,
    category: str,
    destination: str,
    price_field: str = "",
    allow_web_lookup: bool = False,
) -> Tuple[float, str]:
    """Returns (cost_in_inr, source_label). Checks Google Maps price first, optional Google Search second, fallback estimate third."""
    # 1. Check if Google Maps already returned an exact ₹ price
    direct_price = _extract_inr_amount(price_field)
    if direct_price is not None:
        return direct_price, "Google Maps"

    # 2. Optional live Google Search for exact entry fee (cached separately)
    if allow_web_lookup and SERPAPI_KEY and SERPAPI_KEY != "your_serpapi_key_here":
        fee_cache = _get_cache_path("ticket_fee", {"title": title, "destination": destination})
        cached_fee = _load_cache(fee_cache)
        if cached_fee is not None:
            return cached_fee["cost"], cached_fee["source"]

        try:
            from serpapi import GoogleSearch
            search = GoogleSearch({
                "engine": "google",
                "q": f"{title} {destination} entry ticket price INR",
                "api_key": SERPAPI_KEY,
            })
            res = search.get_dict()
            snippet_parts = [
                str(res.get("answer_box", {}).get("answer", "")),
                str(res.get("answer_box", {}).get("snippet", "")),
            ]
            for org in res.get("organic_results", [])[:2]:
                snippet_parts.append(org.get("snippet", ""))

            found = _extract_inr_amount(" ".join(snippet_parts))
            if found is not None:
                _save_cache(fee_cache, {"cost": found, "source": "Google Search"})
                return found, "Google Search"
        except Exception:
            pass

    # 3. Fallback smart estimate by category
    return _estimate_activity_cost(title, category, price_field), "Estimated"


def search_flights(origin: str, destination: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    """Returns round-trip flight options in INR (mock or live SerpAPI Google Flights)."""
    origin_code = resolve_airport_code(origin)
    dest_code = resolve_airport_code(destination)

    params = {
        "origin": origin_code,
        "destination": dest_code,
        "start_date": start_date,
        "end_date": end_date,
    }

    if USE_MOCK_DATA or not SERPAPI_KEY or SERPAPI_KEY == "your_serpapi_key_here":
        return [
            {
                "airline": "DirectAir",
                "flight_number": "DA-101",
                "departure_time": f"{start_date} 08:00",
                "arrival_time": f"{start_date} 10:30",
                "duration": "2h 30m",
                "stops": 0,
                "price": 14500.0,
                "booking_url": "https://example.com/book/da-101",
            },
            {
                "airline": "BudgetWings",
                "flight_number": "BW-404",
                "departure_time": f"{start_date} 06:15",
                "arrival_time": f"{start_date} 11:45",
                "duration": "5h 30m",
                "stops": 1,
                "price": 8500.0,
                "booking_url": "https://example.com/book/bw-404",
            },
            {
                "airline": "SkySaver",
                "flight_number": "SS-209",
                "departure_time": f"{start_date} 14:00",
                "arrival_time": f"{start_date} 17:15",
                "duration": "3h 15m",
                "stops": 0,
                "price": 11200.0,
                "booking_url": "https://example.com/book/ss-209",
            },
        ]

    cache_path = _get_cache_path("flights", params)
    cached = _load_cache(cache_path)
    if cached is not None:
        return cached

    try:
        from serpapi import GoogleSearch
        search = GoogleSearch({
            "engine": "google_flights",
            "departure_id": origin_code,
            "arrival_id": dest_code,
            "outbound_date": start_date,
            "return_date": end_date,
            "currency": "INR",
            "api_key": SERPAPI_KEY,
        })
        results = search.get_dict()
    except Exception as e:
        print(f"[SerpAPI] Network error in search_flights: {e}")
        return []

    raw_flights = results.get("best_flights") or results.get("other_flights") or []
    flights = []
    for item in raw_flights[:3]:
        leg = item.get("flights", [{}])[0]
        flights.append({
            "airline": leg.get("airline", "Unknown"),
            "flight_number": leg.get("flight_number", "N/A"),
            "departure_time": leg.get("departure_airport", {}).get("time", start_date),
            "arrival_time": leg.get("arrival_airport", {}).get("time", start_date),
            "duration": f"{item.get('total_duration', 0)} min",
            "stops": max(0, len(item.get("flights", [])) - 1),
            "price": float(item.get("price", 0)),
            "booking_url": results.get("search_metadata", {}).get("google_flights_url"),
        })
    _save_cache(cache_path, flights)
    return flights


def search_hotels(destination: str, start_date: str, end_date: str, num_days: int) -> List[Dict[str, Any]]:
    """Returns hotel/stay options in INR (mock or live SerpAPI Google Hotels)."""
    nights = max(1, num_days - 1)
    params = {"destination": destination, "start_date": start_date, "end_date": end_date}

    if USE_MOCK_DATA or not SERPAPI_KEY or SERPAPI_KEY == "your_serpapi_key_here":
        return [
            {
                "name": f"Grand Central Hotel {destination}",
                "neighborhood": "City Center",
                "rating": 4.6,
                "price_per_night": 6500.0,
                "total_price": 6500.0 * nights,
                "booking_url": "https://example.com/hotel/grand-central",
            },
            {
                "name": f"Comfort Inn {destination}",
                "neighborhood": "Old Town",
                "rating": 4.2,
                "price_per_night": 3800.0,
                "total_price": 3800.0 * nights,
                "booking_url": "https://example.com/hotel/comfort-inn",
            },
            {
                "name": f"Backpacker Boutique Stay",
                "neighborhood": "Arts District",
                "rating": 4.0,
                "price_per_night": 2200.0,
                "total_price": 2200.0 * nights,
                "booking_url": "https://example.com/hotel/backpacker-stay",
            },
        ]

    cache_path = _get_cache_path("hotels", params)
    cached = _load_cache(cache_path)
    if cached is not None:
        return cached

    try:
        from serpapi import GoogleSearch
        search = GoogleSearch({
            "engine": "google_hotels",
            "q": f"hotels in {destination}",
            "check_in_date": start_date,
            "check_out_date": end_date,
            "currency": "INR",
            "api_key": SERPAPI_KEY,
        })
        results = search.get_dict()
    except Exception as e:
        print(f"[SerpAPI] Network error in search_hotels: {e}")
        return []

    hotels = []
    for prop in results.get("properties", [])[:3]:
        rate = prop.get("rate_per_night", {}).get("extracted_lowest", 3000.0)
        hotels.append({
            "name": prop.get("name", "Hotel"),
            "neighborhood": prop.get("neighborhood", "Central"),
            "rating": float(prop.get("overall_rating", 4.0)),
            "price_per_night": float(rate),
            "total_price": float(rate) * nights,
            "booking_url": prop.get("link"),
        })
    _save_cache(cache_path, hotels)
    return hotels


def search_activities(destination: str, interests: List[str], num_days: int) -> List[Dict[str, Any]]:
    """Returns balanced, popularity-ranked, GPS-paired activities (Morning + Breakfast, Afternoon + Lunch, Evening + Dinner, Night)."""
    params = {"destination": destination, "interests": sorted(interests), "num_days": num_days}
    has_nightlife = any(i.lower() == "nightlife" for i in interests)

    if USE_MOCK_DATA or not SERPAPI_KEY or SERPAPI_KEY == "your_serpapi_key_here":
        items = []
        for day in range(1, num_days + 1):
            items.extend([
                {
                    "day": day, "time_slot": "Morning",
                    "name": f"{destination} Park / Beach Walk (Day {day})",
                    "category": "Sightseeing", "estimated_cost": 0.0,
                    "duration_hours": 2.0, "notes": "Go early to avoid crowds (Mock)",
                },
                {
                    "day": day, "time_slot": "Breakfast",
                    "name": f"Local Tiffin & Cafe near Morning Spot (Day {day})",
                    "category": "Breakfast (Nearby)", "estimated_cost": 200.0,
                    "duration_hours": 0.75, "notes": "Nearby breakfast stop (Mock)",
                },
                {
                    "day": day, "time_slot": "Afternoon",
                    "name": f"{destination} Mall / Museum (Day {day})",
                    "category": "Shopping / Culture", "estimated_cost": 300.0,
                    "duration_hours": 2.0, "notes": "Good indoor afternoon spot (Mock)",
                },
                {
                    "day": day, "time_slot": "Lunch",
                    "name": f"Popular Restaurant near Afternoon Spot (Day {day})",
                    "category": "Lunch (Nearby)", "estimated_cost": 350.0,
                    "duration_hours": 1.0, "notes": "Nearby lunch stop (Mock)",
                },
                {
                    "day": day, "time_slot": "Evening",
                    "name": f"{destination} Sunset Viewpoint (Day {day})",
                    "category": "Sightseeing", "estimated_cost": 0.0,
                    "duration_hours": 2.0, "notes": "Great sunset views (Mock)",
                },
                {
                    "day": day, "time_slot": "Dinner",
                    "name": f"Family Restaurant near Evening Spot (Day {day})",
                    "category": "Dinner (Nearby)", "estimated_cost": 450.0,
                    "duration_hours": 1.0, "notes": "Nearby dinner stop (Mock)",
                },
            ])
            if has_nightlife:
                items.append({
                    "day": day, "time_slot": "Night",
                    "name": f"{destination} Rooftop Lounge / Club (Day {day})",
                    "category": "Nightlife", "estimated_cost": 1500.0,
                    "duration_hours": 2.5, "notes": "Live music & nightlife (Mock)",
                })
        return items

    cache_path = _get_cache_path("activities", params)
    cached = _load_cache(cache_path)
    if cached is not None:
        return cached

    raw_local = []
    night_local = []
    try:
        from serpapi import GoogleSearch

        # 1. Focused multi-category queries so malls, food, and landmarks are all present
        day_queries = [
            f"top famous tourist places in {destination}",
            f"best shopping malls in {destination}",
            f"best restaurants and breakfast cafes in {destination}",
        ]
        for q in day_queries:
            res = GoogleSearch({
                "engine": "google_maps",
                "q": q,
                "type": "search",
                "api_key": SERPAPI_KEY,
            }).get_dict()
            raw_local.extend(res.get("local_results", []))

        # 2. Dedicated nightlife query (only called when Nightlife is selected)
        if has_nightlife:
            night_res = GoogleSearch({
                "engine": "google_maps",
                "q": f"best nightlife clubs bars beach shacks in {destination}",
                "type": "search",
                "api_key": SERPAPI_KEY,
            }).get_dict()
            night_local = night_res.get("local_results", [])
    except Exception as e:
        print(f"[SerpAPI] Network error in search_activities: {e}")
        return []

    # 3. Separate into 4 clean buckets: Attractions, Malls, Food (nearby pairing), Nightlife
    seen_names = set()
    attractions = []
    malls = []
    food_pool = []

    for place in raw_local:
        title = place.get("title", "Attraction")
        cat = place.get("type", "Sightseeing")
        if (
            _is_duplicate_name(title, seen_names)
            or _is_nightlife_place(title, cat)
            or _is_low_value_place(title, cat)
        ):
            continue
        seen_names.add(title.lower().strip())
        coords = place.get("gps_coordinates", {})
        cost, price_source = _get_actual_or_estimated_cost(
            title, cat, destination, place.get("price", ""), allow_web_lookup=True
        )
        addr = place.get("address", "")
        entry = {
            "name": title,
            "category": cat,
            "estimated_cost": cost,
            "duration_hours": 2.0,
            "notes": f"{addr} [{price_source}]" if addr else f"[{price_source}]",
            "lat": coords.get("latitude"),
            "lng": coords.get("longitude"),
            "rating": float(place.get("rating", 0) or 0),
            "reviews": int(place.get("reviews", 0) or 0),
        }
        if _is_mall_place(title, cat):
            malls.append(entry)
        elif _is_food_place(title, cat):
            food_pool.append(entry)
        else:
            attractions.append(entry)

    nightlife_places = []
    for place in night_local:
        title = place.get("title", "Nightlife Spot")
        cat = place.get("type", "Nightlife")
        if _is_duplicate_name(title, seen_names) or _is_low_value_place(title, cat):
            continue
        seen_names.add(title.lower().strip())
        coords = place.get("gps_coordinates", {})
        cost, price_source = _get_actual_or_estimated_cost(
            title, cat, destination, place.get("price", ""), allow_web_lookup=True
        )
        addr = place.get("address", "")
        nightlife_places.append({
            "name": title,
            "category": cat,
            "estimated_cost": cost,
            "duration_hours": 2.5,
            "notes": f"{addr} [{price_source}]" if addr else f"[{price_source}]",
            "lat": coords.get("latitude"),
            "lng": coords.get("longitude"),
            "rating": float(place.get("rating", 0) or 0),
            "reviews": int(place.get("reviews", 0) or 0),
        })

    # 4. Rank each bucket by popularity (rating * reviews) FIRST, then sort North-to-South
    attractions.sort(key=lambda p: p["rating"] * p["reviews"], reverse=True)
    attractions = attractions[: num_days * 3]
    attractions.sort(key=lambda p: p["lat"] if p["lat"] is not None else -999, reverse=True)

    malls.sort(key=lambda p: p["rating"] * p["reviews"], reverse=True)
    malls = malls[:num_days]
    malls.sort(key=lambda p: p["lat"] if p["lat"] is not None else -999, reverse=True)

    food_pool.sort(key=lambda p: p["rating"] * p["reviews"], reverse=True)

    nightlife_places.sort(key=lambda p: p["rating"] * p["reviews"], reverse=True)
    nightlife_places = nightlife_places[:num_days]
    nightlife_places.sort(key=lambda p: p["lat"] if p["lat"] is not None else -999, reverse=True)

    # 5. Build realistic days: Morning + Breakfast -> Afternoon + Lunch -> Evening + Dinner -> Night
    items = []
    att_idx = 0
    mall_idx = 0
    night_idx = 0
    used_food = set()

    for day in range(1, num_days + 1):
        # Morning: sightseeing / park / beach / landmark + closest Breakfast
        if att_idx < len(attractions):
            p = attractions[att_idx]
            att_idx += 1
            items.append({
                "day": day, "time_slot": "Morning", "name": p["name"],
                "category": p["category"], "estimated_cost": p["estimated_cost"],
                "duration_hours": 2.0, "notes": p["notes"],
            })
            b_spot = _find_nearest_food(p, food_pool, used_food)
            if b_spot:
                items.append({
                    "day": day, "time_slot": "Breakfast", "name": b_spot["name"],
                    "category": "Breakfast (Nearby)",
                    "estimated_cost": min(b_spot["estimated_cost"], 250.0),
                    "duration_hours": 0.75, "notes": b_spot["notes"],
                })

        # Afternoon: mall (preferred) or next attraction + closest Lunch
        afternoon_spot = None
        if mall_idx < len(malls):
            afternoon_spot = malls[mall_idx]
            mall_idx += 1
        elif att_idx < len(attractions):
            afternoon_spot = attractions[att_idx]
            att_idx += 1

        if afternoon_spot:
            items.append({
                "day": day, "time_slot": "Afternoon", "name": afternoon_spot["name"],
                "category": afternoon_spot["category"],
                "estimated_cost": afternoon_spot["estimated_cost"],
                "duration_hours": 2.0, "notes": afternoon_spot["notes"],
            })
            l_spot = _find_nearest_food(afternoon_spot, food_pool, used_food)
            if l_spot:
                items.append({
                    "day": day, "time_slot": "Lunch", "name": l_spot["name"],
                    "category": "Lunch (Nearby)",
                    "estimated_cost": min(l_spot["estimated_cost"], 400.0),
                    "duration_hours": 1.0, "notes": l_spot["notes"],
                })

        # Evening: second sightseeing / sunset / landmark + closest Dinner
        if att_idx < len(attractions):
            p = attractions[att_idx]
            att_idx += 1
            items.append({
                "day": day, "time_slot": "Evening", "name": p["name"],
                "category": p["category"], "estimated_cost": p["estimated_cost"],
                "duration_hours": 2.0, "notes": p["notes"],
            })
            d_spot = _find_nearest_food(p, food_pool, used_food)
            if d_spot:
                items.append({
                    "day": day, "time_slot": "Dinner", "name": d_spot["name"],
                    "category": "Dinner (Nearby)",
                    "estimated_cost": min(d_spot["estimated_cost"], 500.0),
                    "duration_hours": 1.0, "notes": d_spot["notes"],
                })

        # Night: max 1 nightlife spot
        if has_nightlife and night_idx < len(nightlife_places):
            p = nightlife_places[night_idx]
            night_idx += 1
            items.append({
                "day": day, "time_slot": "Night", "name": p["name"],
                "category": p["category"], "estimated_cost": p["estimated_cost"],
                "duration_hours": 2.5, "notes": p["notes"],
            })

    _save_cache(cache_path, items)
    return items