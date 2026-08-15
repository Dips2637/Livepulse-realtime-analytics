from datetime import datetime, timezone

from .apis import (
    get_crypto_prices,
    get_weather,
    get_air_quality
)

from .config import settings

from .db import insert_observation


def current_timestamp():
    """
    Return the current UTC timestamp as an ISO string.
    """

    return datetime.now(timezone.utc).isoformat()


# ============================================================
# CRYPTO COLLECTOR
# ============================================================

def collect_crypto():
    """
    Fetch cryptocurrency data from CoinGecko
    and store it in SQLite.
    """

    data = get_crypto_prices()

    timestamp = current_timestamp()

    count = 0

    for coin, values in data.items():

        # ------------------------------------------------
        # PRICE
        # ------------------------------------------------

        price = values.get("usd")
        change = values.get("usd_24h_change")

        if price is not None:

            extra = ""
            if change is not None:
                extra = f"{change:+.2f}% 24h"

            insert_observation(
                timestamp=timestamp,
                source="crypto",
                entity=coin,
                metric="Price",
                value=float(price),
                unit="USD",
                extra=extra
            )

            count += 1

        # ------------------------------------------------
        # MARKET CAP
        # ------------------------------------------------

        market_cap = values.get("usd_market_cap")

        if market_cap is not None:
            insert_observation(
                timestamp=timestamp,
                source="crypto",
                entity=coin,
                metric="Market Cap",
                value=float(market_cap),
                unit="USD"
            )

        # ------------------------------------------------
        # 24-HOUR VOLUME
        # ------------------------------------------------

        volume = values.get("usd_24h_vol")

        if volume is not None:
            insert_observation(
                timestamp=timestamp,
                source="crypto",
                entity=coin,
                metric="24h Volume",
                value=float(volume),
                unit="USD"
            )

    return count


# ============================================================
# WEATHER COLLECTOR
# ============================================================

def collect_weather():
    """
    Fetch current weather data and store it in SQLite.
    """

    data = get_weather()

    current = data.get("current", {})
    daily = data.get("daily", {})

    timestamp = current.get("time", current_timestamp())

    count = 0

    fields = [
        ("temperature_2m", "Temperature", "°C"),
        ("relative_humidity_2m", "Humidity", "%"),
        ("wind_speed_10m", "Wind Speed", "km/h"),
        ("apparent_temperature", "Feels Like", "°C"),
        ("weather_code", "Weather Code", "code"),
    ]

    for key, metric, unit in fields:
        value = current.get(key)

        if value is not None:
            insert_observation(
                timestamp=timestamp,
                source="weather",
                entity=settings.aqi_city,
                metric=metric,
                value=float(value),
                unit=unit
            )
            count += 1

    # Sunrise / sunset (stored with a text value in `extra`,
    # numeric 0 in `value` since they aren't plottable numbers)
    sunrise_list = daily.get("sunrise") or []
    sunset_list = daily.get("sunset") or []

    if sunrise_list:
        insert_observation(
            timestamp=timestamp,
            source="weather",
            entity=settings.aqi_city,
            metric="Sunrise",
            value=0.0,
            unit="time",
            extra=sunrise_list[0]
        )
        count += 1

    if sunset_list:
        insert_observation(
            timestamp=timestamp,
            source="weather",
            entity=settings.aqi_city,
            metric="Sunset",
            value=0.0,
            unit="time",
            extra=sunset_list[0]
        )
        count += 1

    return count


# ============================================================
# AIR QUALITY COLLECTOR
# ============================================================

def collect_air_quality():
    """
    Fetch current air quality data and store it in SQLite.
    """

    data = get_air_quality()

    current = data.get("current", {})

    timestamp = current.get("time", current_timestamp())

    count = 0

    fields = [
        ("us_aqi", "US AQI", "index"),
        ("european_aqi", "European AQI", "index"),
        ("pm2_5", "PM2.5", "µg/m³"),
        ("pm10", "PM10", "µg/m³"),
        ("ozone", "O3", "ppb"),
        ("nitrogen_dioxide", "NO2", "ppb"),
    ]

    for key, metric, unit in fields:
        value = current.get(key)

        if value is not None:
            insert_observation(
                timestamp=timestamp,
                source="aqi",
                entity=settings.aqi_city,
                metric=metric,
                value=float(value),
                unit=unit
            )
            count += 1

    return count


# ============================================================
# COLLECT EVERYTHING
# ============================================================

def collect_all():
    """
    Collect crypto, weather and AQI data. Each source is
    isolated so one failing API never blocks the others.
    Returns a dict describing what succeeded / failed.
    """

    results = {}

    for name, collector in [
        ("crypto", collect_crypto),
        ("weather", collect_weather),
        ("aqi", collect_air_quality),
    ]:
        try:
            count = collector()
            results[name] = {"ok": True, "count": count, "error": None}
        except Exception as exc:
            results[name] = {"ok": False, "count": 0, "error": str(exc)}

    return results
