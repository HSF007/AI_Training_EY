import requests
from datetime import date

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

class WeatherUnavailable(Exception):
    pass

def get_weather(destination: str, start_date: str, end_date: str) -> dict:
    """Resolve a city and retrieve its daily forecast from Open-Meteo."""
    try:
        geo = requests.get(GEOCODING_URL, params={
            "name": destination, "count": 1, "language": "en", "format": "json"
        }, timeout=15)
        geo.raise_for_status()
        results = geo.json().get("results") or []
        if not results:
            raise WeatherUnavailable(f"Could not find destination '{destination}'.")
        place = results[0]

        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        today = date.today()
        # Open-Meteo forecast horizon is limited; do not fabricate future values.
        if start < today:
            raise WeatherUnavailable("Forecast unavailable: trip start date is in the past.")
        if (end - today).days > 15:
            raise WeatherUnavailable(
                "Forecast unavailable: requested dates are beyond the supported "
                "Open-Meteo forecast horizon (approximately 16 days)."
            )

        response = requests.get(FORECAST_URL, params={
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "auto",
            "start_date": start_date,
            "end_date": end_date
        }, timeout=20)
        response.raise_for_status()
        daily = response.json().get("daily")
        if not daily or not daily.get("time"):
            raise WeatherUnavailable("The weather provider returned no forecast for those dates.")

        days = []
        for i, day in enumerate(daily["time"]):
            days.append({
                "date": day,
                "weather_code": daily.get("weather_code", [None])[i],
                "temperature_max_c": daily.get("temperature_2m_max", [None])[i],
                "temperature_min_c": daily.get("temperature_2m_min", [None])[i],
                "precipitation_mm": daily.get("precipitation_sum", [None])[i],
            })
        return {
            "location": place.get("name", destination),
            "country": place.get("country"),
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "days": days,
            "source": "Open-Meteo"
        }
    except WeatherUnavailable:
        raise
    except requests.RequestException as exc:
        raise WeatherUnavailable("Weather service request failed. Please try again later.") from exc
    except (ValueError, KeyError, IndexError) as exc:
        raise WeatherUnavailable("Weather service returned an unexpected response.") from exc
