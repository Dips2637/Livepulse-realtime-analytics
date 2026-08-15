import requests

from .config import settings


def get_json(url, params=None, headers=None):
    """
    Send a GET request and return the JSON response.
    Raises for any non-2xx response so callers can catch
    and report the failure per data source.
    """

    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=settings.request_timeout
    )

    response.raise_for_status()

    return response.json()


# ============================================================
# CRYPTOCURRENCY API (CoinGecko)
# ============================================================

def get_crypto_prices():
    """
    Fetch current cryptocurrency prices and
    24-hour changes from CoinGecko.
    """

    url = (
        "https://api.coingecko.com/"
        "api/v3/simple/price"
    )

    params = {
        "ids": settings.crypto_ids,
        "vs_currencies": "usd",
        "include_24hr_change": "true",
        "include_market_cap": "true",
        "include_24hr_vol": "true"
    }

    headers = {}

    # Add API key only if one is configured.
    if settings.coingecko_api_key:
        headers["x-cg-demo-api-key"] = settings.coingecko_api_key

    return get_json(
        url,
        params=params,
        headers=headers
    )


# ============================================================
# WEATHER API (Open-Meteo)
# ============================================================

def get_weather():
    """
    Fetch current weather data from Open-Meteo.
    """

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": settings.aqi_lat,
        "longitude": settings.aqi_lon,
        "current": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "wind_speed_10m,"
            "apparent_temperature,"
            "weather_code"
        ),
        "daily": "sunrise,sunset",
        "timezone": "auto"
    }

    return get_json(
        url,
        params=params
    )


# ============================================================
# AIR QUALITY API (Open-Meteo)
# ============================================================

def get_air_quality():
    """
    Fetch current air quality data from Open-Meteo.
    """

    url = "https://air-quality-api.open-meteo.com/v1/air-quality"

    params = {
        "latitude": settings.aqi_lat,
        "longitude": settings.aqi_lon,
        "current": (
            "us_aqi,"
            "european_aqi,"
            "pm2_5,"
            "pm10,"
            "ozone,"
            "nitrogen_dioxide"
        ),
        "timezone": "auto"
    }

    return get_json(
        url,
        params=params
    )
