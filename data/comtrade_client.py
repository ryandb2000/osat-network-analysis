"""
Comtrade API client with disk-based Parquet caching.

Fetches annual commodity trade data for the 12 focus countries
and caches responses as Parquet files to avoid repeated API calls.
"""

import time
import logging
from pathlib import Path

import pandas as pd

try:
    import comtradeapicall
except ImportError:
    comtradeapicall = None

import os

from config import (
    FOCUS_COUNTRIES,
    OSAT_CAPITAL_HS,
    ALL_YEARS,
    CACHE_DIR,
)

def _get_api_key():
    """Get API key from environment (supports lazy loading after dotenv)."""
    return os.environ.get("COMTRADE_API_KEY", "")

logger = logging.getLogger(__name__)

# Comtrade flow codes
FLOW_CODES = {"Export": "X", "Import": "M"}

# Delay between API calls to respect rate limits (seconds)
API_DELAY = 0.6

# Maximum retries per call
MAX_RETRIES = 3


def _cache_path(reporter_code: int, year: int, flow_code: str) -> Path:
    """Return the cache file path for a given query."""
    return CACHE_DIR / f"{reporter_code}_{year}_{flow_code}.parquet"


def fetch_single(
    reporter_code: int,
    year: int,
    flow_code: str,
    subscription_key: str = "",
) -> pd.DataFrame:
    """
    Fetch one (reporter, year, flow) slice from Comtrade.
    Returns a DataFrame or empty DataFrame on failure.
    """
    if comtradeapicall is None:
        logger.error("comtradeapicall not installed")
        return pd.DataFrame()

    key = subscription_key or _get_api_key()
    if not key:
        logger.error("No COMTRADE_API_KEY set")
        return pd.DataFrame()

    cmd_codes = ",".join(OSAT_CAPITAL_HS)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            df = comtradeapicall.getFinalData(
                subscription_key=key,
                typeCode="C",
                freqCode="A",
                clCode="HS",
                period=str(year),
                reporterCode=str(reporter_code),
                cmdCode=cmd_codes,
                flowCode=flow_code,
                partnerCode=None,
                partner2Code=None,
                customsCode=None,
                motCode=None,
                maxRecords=50000,
                format_output="JSON",
                aggregateBy=None,
                breakdownMode="classic",
                countOnly=None,
                includeDesc=True,
            )
            if df is not None and not df.empty:
                return df
            return pd.DataFrame()
        except Exception as e:
            wait = API_DELAY * (2 ** (attempt - 1))
            logger.warning(
                "API call failed (attempt %d/%d) for reporter=%s year=%s flow=%s: %s. "
                "Retrying in %.1fs",
                attempt, MAX_RETRIES, reporter_code, year, flow_code, e, wait,
            )
            time.sleep(wait)

    logger.error(
        "All retries exhausted for reporter=%s year=%s flow=%s",
        reporter_code, year, flow_code,
    )
    return pd.DataFrame()


def fetch_and_cache(
    reporter_code: int,
    year: int,
    flow_code: str,
    subscription_key: str = "",
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Fetch with disk caching. Returns cached Parquet if available."""
    cache_file = _cache_path(reporter_code, year, flow_code)

    if cache_file.exists() and not force_refresh:
        try:
            return pd.read_parquet(cache_file)
        except Exception:
            logger.warning("Corrupt cache file %s, re-fetching", cache_file)

    df = fetch_single(reporter_code, year, flow_code, subscription_key)

    if not df.empty:
        df.to_parquet(cache_file, index=False)
        logger.info("Cached %d rows -> %s", len(df), cache_file.name)
    else:
        # Write empty parquet so we don't re-fetch known-empty queries
        pd.DataFrame().to_parquet(cache_file, index=False)

    return df


def load_all_data(
    subscription_key: str = "",
    force_refresh: bool = False,
) -> pd.DataFrame:
    """
    Load all trade data for focus countries across all years and flows.
    Uses disk cache, only calls API for missing data.

    Returns a combined DataFrame with columns:
        year, reporting_country_code, flow_code, partner_code,
        partner_name, hs_code, trade_value_usd
    """
    frames = []
    total_calls = len(FOCUS_COUNTRIES) * len(ALL_YEARS) * len(FLOW_CODES)
    completed = 0

    for country_name, country_code in FOCUS_COUNTRIES.items():
        for year in ALL_YEARS:
            for flow_name, flow_code in FLOW_CODES.items():
                completed += 1
                cache_file = _cache_path(country_code, year, flow_code)

                if cache_file.exists() and not force_refresh:
                    df = pd.read_parquet(cache_file)
                else:
                    logger.info(
                        "[%d/%d] Fetching %s %d %s ...",
                        completed, total_calls, country_name, year, flow_name,
                    )
                    df = fetch_and_cache(
                        country_code, year, flow_code, subscription_key, force_refresh
                    )
                    time.sleep(API_DELAY)

                if not df.empty:
                    frames.append(df)

    if not frames:
        logger.warning("No data loaded from Comtrade API or cache")
        return pd.DataFrame()

    combined = pd.concat(frames, ignore_index=True)
    logger.info("Total rows loaded: %d", len(combined))
    return combined


def standardise_raw_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Standardise Comtrade API output columns to a consistent schema.
    Maps from Comtrade column names to our internal names.
    """
    if df.empty:
        return pd.DataFrame(columns=[
            "year", "reporting_country", "flow_direction",
            "trade_partner", "hs_code", "trade_value_usd",
        ])

    # Comtrade v2 column names (may vary; handle common variants)
    col_map = {}
    for orig, target in [
        ("period", "year"),
        ("refYear", "year"),
        ("reporterDesc", "reporting_country"),
        ("reporterDescription", "reporting_country"),
        ("flowDesc", "flow_direction"),
        ("flowDescription", "flow_direction"),
        ("partnerDesc", "trade_partner"),
        ("partnerDescription", "trade_partner"),
        ("cmdCode", "hs_code"),
        ("primaryValue", "trade_value_usd"),
        ("TradeValue", "trade_value_usd"),
        ("fobvalue", "trade_value_usd"),
    ]:
        if orig in df.columns and target not in col_map.values():
            col_map[orig] = target

    df = df.rename(columns=col_map)

    needed = ["year", "reporting_country", "flow_direction",
              "trade_partner", "hs_code", "trade_value_usd"]

    for col in needed:
        if col not in df.columns:
            df[col] = None

    df = df[needed].copy()
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    df["hs_code"] = df["hs_code"].astype(str).str.strip()
    df["trade_value_usd"] = pd.to_numeric(df["trade_value_usd"], errors="coerce")

    return df
