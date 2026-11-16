from langchain_core.tools import tool
from db import get_trip
from weather import get_weather, WeatherUnavailable

@tool
def lookup_trip(trip_id: int) -> dict:
    """Retrieve saved business trip details from SQLite using the trip ID."""
    trip = get_trip(trip_id)
    if not trip:
        return {"error": f"No trip found with ID {trip_id}."}
    return trip

@tool
def fetch_destination_weather(destination: str, start_date: str, end_date: str) -> dict:
    """Fetch factual daily temperature and precipitation forecast for a destination and date range."""
    try:
        return get_weather(destination, start_date, end_date)
    except WeatherUnavailable as exc:
        return {"error": str(exc), "available": False}

TRAVEL_TOOLS = [lookup_trip, fetch_destination_weather]
