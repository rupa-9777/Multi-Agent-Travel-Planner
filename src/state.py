from typing import List, Optional, Dict, Any
from typing_extensions import TypedDict
from pydantic import BaseModel, Field


class FlightOption(BaseModel):
    airline: str = Field(..., description="Airline name, e.g., IndiGo or Delta")
    flight_number: str = Field(..., description="Flight number, e.g., 6E-204")
    departure_time: str = Field(..., description="Departure date and time")
    arrival_time: str = Field(..., description="Arrival date and time")
    duration: str = Field(..., description="Total flight duration, e.g., 2h 30m")
    stops: int = Field(0, description="Number of layovers")
    price: float = Field(..., description="Round-trip total price per person")
    booking_url: Optional[str] = Field(None, description="Link to book the flight")


class StayOption(BaseModel):
    name: str = Field(..., description="Hotel or stay name")
    neighborhood: str = Field(..., description="Area/neighborhood in the destination city")
    rating: float = Field(..., description="Guest rating out of 5")
    price_per_night: float = Field(..., description="Price per night")
    total_price: float = Field(..., description="Total price for all nights")
    booking_url: Optional[str] = Field(None, description="Link to book the stay")


class ActivityItem(BaseModel):
    day: int = Field(..., description="Day number of the trip (1, 2, 3...)")
    time_slot: str = Field(..., description="e.g., Morning, Afternoon, Evening")
    name: str = Field(..., description="Name of attraction, restaurant, or activity")
    category: str = Field(..., description="e.g., Sightseeing, Food, Culture, Adventure")
    estimated_cost: float = Field(0.0, description="Estimated cost for this activity")
    duration_hours: float = Field(..., description="How long the activity takes")
    notes: Optional[str] = Field(None, description="Helpful tip or location note")


class BudgetLedger(BaseModel):
    total_budget: float = 0.0
    flights_allocated: float = 0.0
    stays_allocated: float = 0.0
    activities_allocated: float = 0.0
    flights_actual: float = 0.0
    stays_actual: float = 0.0
    activities_actual: float = 0.0

    @property
    def total_actual(self) -> float:
        return self.flights_actual + self.stays_actual + self.activities_actual

    @property
    def remaining(self) -> float:
        return self.total_budget - self.total_actual


class TripState(TypedDict):
    # User inputs
    origin: str
    destination: str
    start_date: str
    end_date: str
    num_days: int
    total_budget: float
    interests: List[str]

    # Shared budget tracking
    budget_ledger: Dict[str, Any]

    # Agent outputs
    selected_flight: Optional[Dict[str, Any]]
    selected_stay: Optional[Dict[str, Any]]
    activities: List[Dict[str, Any]]

    # Critic & negotiation loop control
    critique: Optional[str]
    needs_revision: bool
    revision_count: int
    agent_logs: List[str]

    # Final output
    final_itinerary: Optional[str]