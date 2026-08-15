import os
from dataclasses import dataclass

from dotenv import load_dotenv


# Load variables from .env (if present)
load_dotenv()


@dataclass(frozen=True)
class Settings:

    # Dashboard settings
    refresh_seconds: int = int(
        os.getenv("REFRESH_SECONDS", "60")
    )

    # API request timeout
    request_timeout: int = int(
        os.getenv("REQUEST_TIMEOUT", "15")
    )

    # Database location (relative to project root)
    db_path: str = os.getenv(
        "DB_PATH",
        "data/livepulse.db"
    )

    # AQI / Weather location
    aqi_city: str = os.getenv(
        "AQI_CITY",
        "Pimpri-Chinchwad, Maharashtra"
    )

    aqi_lat: float = float(
        os.getenv("AQI_LAT", "18.6298")
    )

    aqi_lon: float = float(
        os.getenv("AQI_LON", "73.7997")
    )

    # Cryptocurrencies (CoinGecko ids)
    crypto_ids: str = os.getenv(
        "CRYPTO_IDS",
        "bitcoin,ethereum,solana,binancecoin"
    )

    # API keys (optional)
    coingecko_api_key: str = os.getenv(
        "COINGECKO_API_KEY",
        ""
    )


# Create one settings object for the entire project
settings = Settings()
