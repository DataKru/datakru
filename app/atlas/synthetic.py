"""Generate synthetic auto-v0 CSVs that fire the three v1 motifs."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import pandas as pd

from app.atlas.paths import ensure_dirs


def write_auto_v0_csvs(user_id: int, base: str | None = None) -> Dict[str, str]:
    """Write deterministic demo CSVs. Returns map of table name → path."""
    out = ensure_dirs(user_id, "auto_v0", base)
    tables: Dict[str, pd.DataFrame] = {}

    tables["geo_area"] = pd.DataFrame(
        [
            {"id": "geo_kor", "pincode": "560034", "name": "Koramangala"},
            {"id": "geo_ind", "pincode": "560038", "name": "Indiranagar"},
            {"id": "geo_whf", "pincode": "560066", "name": "Whitefield"},
        ]
    )
    tables["household"] = pd.DataFrame(
        [
            {"id": "hh_1", "geo_id": "geo_kor"},
            {"id": "hh_2", "geo_id": "geo_ind"},
            {"id": "hh_3", "geo_id": "geo_whf"},
        ]
    )
    tables["person"] = pd.DataFrame(
        [
            # Replacement + stock match
            {
                "id": "person_arjun",
                "email_hash": "eh_arjun",
                "phone_hash": "ph_arjun",
                "consent": True,
                "last_seen": "2026-11-20",
                "household_id": "hh_1",
                "geo_id": "geo_kor",
            },
            # Finance-ready
            {
                "id": "person_meera",
                "email_hash": "eh_meera",
                "phone_hash": "ph_meera",
                "consent": True,
                "last_seen": "2026-11-18",
                "household_id": "hh_2",
                "geo_id": "geo_ind",
            },
            # No consent — must never appear as a lead
            {
                "id": "person_no_consent",
                "email_hash": "eh_x",
                "phone_hash": "ph_x",
                "consent": False,
                "last_seen": "2026-11-19",
                "household_id": "hh_3",
                "geo_id": "geo_whf",
            },
            # Views but young bike — should not hit replacement
            {
                "id": "person_ravi",
                "email_hash": "eh_ravi",
                "phone_hash": "ph_ravi",
                "consent": True,
                "last_seen": "2026-11-15",
                "household_id": "hh_3",
                "geo_id": "geo_whf",
            },
        ]
    )
    tables["dealer"] = pd.DataFrame(
        [
            {
                "id": "dealer_south",
                "brand": "Multi",
                "location": "Koramangala",
                "geo_id": "geo_kor",
                "territory": "south_blr",
            },
            {
                "id": "dealer_east",
                "brand": "Multi",
                "location": "Indiranagar",
                "geo_id": "geo_ind",
                "territory": "east_blr",
            },
        ]
    )
    tables["vehicle"] = pd.DataFrame(
        [
            {
                "id": "veh_arjun_city",
                "make": "Honda",
                "model": "Activa",
                "segment": "city_scooter",
                "age_years": 6,
                "odometer_km": 42000,
            },
            {
                "id": "veh_ravi_city",
                "make": "TVS",
                "model": "Jupiter",
                "segment": "city_scooter",
                "age_years": 2,
                "odometer_km": 8000,
            },
            {
                "id": "veh_noconsent",
                "make": "Hero",
                "model": "Splendor",
                "segment": "city_bike",
                "age_years": 8,
                "odometer_km": 55000,
            },
        ]
    )
    tables["listing"] = pd.DataFrame(
        [
            {
                "id": "list_adv_1",
                "model": "Himalayan",
                "segment": "adventure",
                "price_band": "mid",
                "dealer_id": "dealer_south",
            },
            {
                "id": "list_adv_2",
                "model": "XPulse",
                "segment": "adventure",
                "price_band": "entry",
                "dealer_id": "dealer_east",
            },
            {
                "id": "list_scooter",
                "model": "Ather",
                "segment": "electric_scooter",
                "price_band": "mid",
                "dealer_id": "dealer_east",
            },
        ]
    )
    tables["loan_inquiry"] = pd.DataFrame(
        [
            {
                "id": "loan_meera",
                "person_id": "person_meera",
                "amount_band": "2-3L",
                "model_interest": "Ather",
                "status": "open",
            },
            {
                "id": "loan_closed",
                "person_id": "person_ravi",
                "amount_band": "1-2L",
                "model_interest": "Jupiter",
                "status": "closed",
            },
        ]
    )
    tables["service_visit"] = pd.DataFrame(
        [
            {
                "id": "svc_arjun",
                "vehicle_id": "veh_arjun_city",
                "workshop": "Honda Koramangala",
                "visited_on": "2026-10-01",
            }
        ]
    )
    tables["ad_click"] = pd.DataFrame(
        [
            {
                "id": "ad_1",
                "person_id": "person_arjun",
                "campaign": "festive_adv",
                "landing_model": "Himalayan",
                "clicked_at": "2026-11-10",
            }
        ]
    )
    tables["campaign"] = pd.DataFrame(
        [{"id": "camp_festive", "channel": "meta", "offer": "exchange_bonus"}]
    )
    tables["search_session"] = pd.DataFrame(
        [
            {
                "id": "sess_1",
                "person_id": "person_arjun",
                "models_viewed": "Himalayan|XPulse",
                "duration_sec": 420,
                "channel": "web",
                "started_at": "2026-11-19",
            }
        ]
    )

    # Edges
    tables["owns"] = pd.DataFrame(
        [
            {"person_id": "person_arjun", "vehicle_id": "veh_arjun_city", "observed_at": "2026-01-01"},
            {"person_id": "person_ravi", "vehicle_id": "veh_ravi_city", "observed_at": "2025-06-01"},
            {
                "person_id": "person_no_consent",
                "vehicle_id": "veh_noconsent",
                "observed_at": "2024-01-01",
            },
        ]
    )
    tables["viewed"] = pd.DataFrame(
        [
            {
                "person_id": "person_arjun",
                "listing_id": "list_adv_1",
                "view_count": 4,
                "observed_at": "2026-11-19",
            },
            {
                "person_id": "person_arjun",
                "listing_id": "list_adv_2",
                "view_count": 2,
                "observed_at": "2026-11-18",
            },
            {
                "person_id": "person_meera",
                "listing_id": "list_scooter",
                "view_count": 5,
                "observed_at": "2026-11-17",
            },
            {
                "person_id": "person_ravi",
                "listing_id": "list_adv_1",
                "view_count": 1,
                "observed_at": "2026-11-12",
            },
            {
                "person_id": "person_no_consent",
                "listing_id": "list_adv_1",
                "view_count": 6,
                "observed_at": "2026-11-20",
            },
        ]
    )
    tables["lives_in"] = pd.DataFrame(
        [
            {"person_id": "person_arjun", "geo_id": "geo_kor", "observed_at": "2026-01-01"},
            {"person_id": "person_meera", "geo_id": "geo_ind", "observed_at": "2026-01-01"},
            {"person_id": "person_ravi", "geo_id": "geo_whf", "observed_at": "2026-01-01"},
            {"person_id": "person_no_consent", "geo_id": "geo_whf", "observed_at": "2026-01-01"},
        ]
    )
    tables["inquired"] = pd.DataFrame(
        [
            {"person_id": "person_meera", "loan_inquiry_id": "loan_meera", "observed_at": "2026-11-16"},
            {"person_id": "person_ravi", "loan_inquiry_id": "loan_closed", "observed_at": "2026-10-01"},
        ]
    )
    tables["has_member"] = pd.DataFrame(
        [
            {"household_id": "hh_1", "person_id": "person_arjun", "observed_at": "2026-01-01"},
            {"household_id": "hh_2", "person_id": "person_meera", "observed_at": "2026-01-01"},
            {"household_id": "hh_3", "person_id": "person_ravi", "observed_at": "2026-01-01"},
            {"household_id": "hh_3", "person_id": "person_no_consent", "observed_at": "2026-01-01"},
        ]
    )
    tables["stocked_at"] = pd.DataFrame(
        [
            {"listing_id": "list_adv_1", "dealer_id": "dealer_south", "observed_at": "2026-11-01"},
            {"listing_id": "list_adv_2", "dealer_id": "dealer_east", "observed_at": "2026-11-01"},
            {"listing_id": "list_scooter", "dealer_id": "dealer_east", "observed_at": "2026-11-01"},
        ]
    )
    tables["clicked"] = pd.DataFrame(
        [{"person_id": "person_arjun", "ad_click_id": "ad_1", "observed_at": "2026-11-10"}]
    )
    tables["serviced_at"] = pd.DataFrame(
        [
            {
                "vehicle_id": "veh_arjun_city",
                "service_visit_id": "svc_arjun",
                "observed_at": "2026-10-01",
            }
        ]
    )

    written: Dict[str, str] = {}
    for name, frame in tables.items():
        path = out / f"{name}.csv"
        frame.to_csv(path, index=False)
        written[name] = str(path)
    return written


def synthetic_ready(user_id: int, base: str | None = None) -> bool:
    path = ensure_dirs(user_id, "auto_v0", base) / "person.csv"
    return path.is_file()
