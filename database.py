"""SQLite database initialization, seeding, and query helpers for ReCell AI."""

import csv
from datetime import datetime
from pathlib import Path
import random
import sqlite3

from core.data_validator import validate_battery

DB_PATH = Path(__file__).resolve().parent / "recell.db"

CHEMISTRY_SPECS = {
    "LFP": {"nominal_voltage": 48.0, "rated_capacity_ah": 100.0, "base_resistance_mohm": 4.2, "max_cycles": 3500},
    "NMC": {"nominal_voltage": 48.0, "rated_capacity_ah": 120.0, "base_resistance_mohm": 5.5, "max_cycles": 2500},
    "NCA": {"nominal_voltage": 48.0, "rated_capacity_ah": 110.0, "base_resistance_mohm": 5.0, "max_cycles": 2500},
}

DEGRADATION_TIERS = {
    "good": {
        "soh_range": (0.78, 0.94),
        "r_ratio_range": (1.05, 1.38),
        "cycle_ratio_range": (0.15, 0.45),
        "temp_range": (26.0, 38.0),
    },
    "moderate": {
        "soh_range": (0.65, 0.77),
        "r_ratio_range": (1.35, 1.90),
        "cycle_ratio_range": (0.40, 0.72),
        "temp_range": (33.0, 46.0),
    },
    "weak": {
        "soh_range": (0.58, 0.69),
        "r_ratio_range": (1.75, 2.35),
        "cycle_ratio_range": (0.65, 0.90),
        "temp_range": (40.0, 53.0),
    },
    "poor": {
        "soh_range": (0.38, 0.57),
        "r_ratio_range": (2.10, 2.85),
        "cycle_ratio_range": (0.80, 1.10),
        "temp_range": (45.0, 62.0),
    },
}


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Return a SQLite connection configured with sqlite3.Row."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Create the battery_modules table if it does not already exist."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS battery_modules (
                battery_id TEXT PRIMARY KEY,
                chemistry TEXT NOT NULL,
                nominal_voltage REAL NOT NULL,
                rated_capacity_ah REAL NOT NULL,
                measured_capacity_ah REAL NOT NULL,
                internal_resistance_mohm REAL NOT NULL,
                cycle_count INTEGER NOT NULL,
                max_temperature_c REAL NOT NULL,
                physical_damage INTEGER NOT NULL,
                fault_flag INTEGER NOT NULL,
                record_source TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS assessments (
                assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                battery_id TEXT UNIQUE,
                soh_percent REAL,
                health_score REAL,
                decision TEXT,
                reason TEXT,
                recommended_app TEXT,
                match_score REAL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS storage_packs (
                pack_id TEXT PRIMARY KEY,
                application_name TEXT,
                chemistry TEXT,
                nominal_voltage REAL,
                module_count INTEGER,
                total_capacity_ah REAL,
                estimated_energy_kwh REAL,
                avg_soh_percent REAL,
                resistance_spread_mohm REAL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pack_members (
                pack_id TEXT,
                battery_id TEXT,
                PRIMARY KEY (pack_id, battery_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS simulation_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_timestamp TEXT,
                total_screened INTEGER,
                reuse_count INTEGER,
                inspection_count INTEGER,
                safety_hold_count INTEGER,
                recycling_count INTEGER,
                total_packs INTEGER,
                total_energy_kwh REAL
            )
            """
        )
        conn.commit()


def seed_sample_data(total_records: int = 100, db_path: Path = DB_PATH) -> int:
    """Seed deterministic retired EV battery module records if the table is empty."""
    init_db(db_path)

    with get_connection(db_path) as conn:
        existing_count = conn.execute("SELECT COUNT(*) FROM battery_modules").fetchone()[0]
        if existing_count > 0:
            return 0

        rng = random.Random(42)
        chemistries = list(CHEMISTRY_SPECS.keys())
        tiers = ["good", "moderate", "weak", "poor"]
        tier_weights = [0.35, 0.30, 0.20, 0.15]

        records = []
        for idx in range(1, total_records + 1):
            battery_id = f"BATT-{idx:03d}"
            chemistry = rng.choice(chemistries)
            spec = CHEMISTRY_SPECS[chemistry]
            tier_name = rng.choices(tiers, weights=tier_weights, k=1)[0]
            tier = DEGRADATION_TIERS[tier_name]

            soh_fraction = rng.uniform(*tier["soh_range"])
            r_ratio = rng.uniform(*tier["r_ratio_range"])
            cycle_ratio = rng.uniform(*tier["cycle_ratio_range"])
            max_temp = round(rng.uniform(*tier["temp_range"]), 1)

            rated_capacity = spec["rated_capacity_ah"]
            measured_capacity = round(rated_capacity * soh_fraction, 2)
            internal_resistance = round(spec["base_resistance_mohm"] * r_ratio, 2)
            cycle_count = int(round(spec["max_cycles"] * cycle_ratio))

            physical_damage = 1 if rng.random() < 0.06 else 0
            fault_flag = 1 if rng.random() < 0.06 else 0

            records.append(
                (
                    battery_id,
                    chemistry,
                    spec["nominal_voltage"],
                    rated_capacity,
                    measured_capacity,
                    internal_resistance,
                    cycle_count,
                    max_temp,
                    physical_damage,
                    fault_flag,
                    f"EV_RETIRED_{tier_name.upper()}",
                )
            )

        conn.executemany(
            """
            INSERT INTO battery_modules (
                battery_id,
                chemistry,
                nominal_voltage,
                rated_capacity_ah,
                measured_capacity_ah,
                internal_resistance_mohm,
                cycle_count,
                max_temperature_c,
                physical_damage,
                fault_flag,
                record_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            records,
        )
        conn.commit()
        return len(records)


def get_batteries(db_path: Path = DB_PATH) -> list[dict]:
    """Return all battery module records sorted by battery_id as dictionaries."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM battery_modules ORDER BY battery_id ASC"
        ).fetchall()
        return [dict(row) for row in rows]


def clear_results(db_path: Path = DB_PATH) -> None:
    """Clear current assessments, pack members, and storage packs."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM pack_members")
        conn.execute("DELETE FROM storage_packs")
        conn.execute("DELETE FROM assessments")
        conn.commit()


def save_assessments(assessments: list[dict], db_path: Path = DB_PATH) -> None:
    """Persist battery assessment and application match results."""
    init_db(db_path)
    rows = [
        (
            item["battery_id"],
            item["soh_percent"],
            item["health_score"],
            item["decision"],
            item["reason"],
            item.get("recommended_app"),
            item.get("match_score", 0.0),
        )
        for item in assessments
    ]
    with get_connection(db_path) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO assessments (
                battery_id,
                soh_percent,
                health_score,
                decision,
                reason,
                recommended_app,
                match_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()


def save_packs(packs: list[dict], db_path: Path = DB_PATH) -> None:
    """Persist assembled virtual storage packs and their member battery IDs."""
    init_db(db_path)
    pack_rows = []
    member_rows = []
    for pack in packs:
        pack_rows.append(
            (
                pack["pack_id"],
                pack["application_name"],
                pack["chemistry"],
                pack["nominal_voltage"],
                pack["module_count"],
                pack["total_capacity_ah"],
                pack["estimated_energy_kwh"],
                pack["avg_soh_percent"],
                pack["resistance_spread_mohm"],
            )
        )
        for battery_id in pack["member_ids"]:
            member_rows.append((pack["pack_id"], battery_id))

    with get_connection(db_path) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO storage_packs (
                pack_id,
                application_name,
                chemistry,
                nominal_voltage,
                module_count,
                total_capacity_ah,
                estimated_energy_kwh,
                avg_soh_percent,
                resistance_spread_mohm
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            pack_rows,
        )
        conn.executemany(
            """
            INSERT OR REPLACE INTO pack_members (pack_id, battery_id)
            VALUES (?, ?)
            """,
            member_rows,
        )
        conn.commit()


def log_simulation_run(summary: dict, db_path: Path = DB_PATH) -> int:
    """Record a summary entry for the completed simulation run."""
    init_db(db_path)
    timestamp = datetime.now().isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO simulation_runs (
                run_timestamp,
                total_screened,
                reuse_count,
                inspection_count,
                safety_hold_count,
                recycling_count,
                total_packs,
                total_energy_kwh
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                timestamp,
                summary["total_screened"],
                summary["reuse_count"],
                summary["inspection_count"],
                summary["safety_hold_count"],
                summary["recycling_count"],
                summary["total_packs"],
                summary["total_energy_kwh"],
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def add_battery_module(record: dict, db_path: Path = DB_PATH) -> tuple[bool, str]:
    """Validate and insert a single battery module into battery_modules."""
    init_db(db_path)
    is_valid, errors = validate_battery(record)
    if not is_valid:
        return False, "; ".join(errors)

    battery_id = str(record["battery_id"]).strip()
    if not battery_id:
        return False, "battery_id cannot be empty."

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT 1 FROM battery_modules WHERE battery_id = ?",
            (battery_id,),
        ).fetchone()
        if existing:
            return False, f"Battery ID '{battery_id}' already exists."

        conn.execute(
            """
            INSERT INTO battery_modules (
                battery_id,
                chemistry,
                nominal_voltage,
                rated_capacity_ah,
                measured_capacity_ah,
                internal_resistance_mohm,
                cycle_count,
                max_temperature_c,
                physical_damage,
                fault_flag,
                record_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                battery_id,
                str(record["chemistry"]).strip().upper(),
                float(record["nominal_voltage"]),
                float(record["rated_capacity_ah"]),
                float(record["measured_capacity_ah"]),
                float(record["internal_resistance_mohm"]),
                int(record["cycle_count"]),
                float(record["max_temperature_c"]),
                int(record["physical_damage"]),
                int(record["fault_flag"]),
                str(record.get("record_source") or "MANUAL_ENTRY").strip(),
            ),
        )
        conn.commit()
    return True, f"Added battery '{battery_id}'."


def import_batteries_from_csv(csv_path: str, db_path: Path = DB_PATH) -> dict:
    """Read a CSV file and insert valid new battery modules into battery_modules."""
    init_db(db_path)
    inserted = 0
    skipped = 0
    errors: list[str] = []

    path = Path(csv_path)
    if not path.exists():
        return {"inserted": 0, "skipped": 0, "errors": [f"File not found: {csv_path}"]}

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row_num, raw in enumerate(reader, start=2):
            try:
                record = {
                    "battery_id": (raw.get("battery_id") or "").strip(),
                    "chemistry": (raw.get("chemistry") or "").strip().upper(),
                    "nominal_voltage": float(raw["nominal_voltage"]),
                    "rated_capacity_ah": float(raw["rated_capacity_ah"]),
                    "measured_capacity_ah": float(raw["measured_capacity_ah"]),
                    "internal_resistance_mohm": float(raw["internal_resistance_mohm"]),
                    "cycle_count": int(float(raw["cycle_count"])),
                    "max_temperature_c": float(raw["max_temperature_c"]),
                    "physical_damage": int(float(raw.get("physical_damage", 0) or 0)),
                    "fault_flag": int(float(raw.get("fault_flag", 0) or 0)),
                    "record_source": (raw.get("record_source") or "CSV_IMPORT").strip(),
                }
            except (KeyError, TypeError, ValueError) as exc:
                skipped += 1
                errors.append(f"Row {row_num}: invalid or missing numeric field ({exc})")
                continue

            ok, msg = add_battery_module(record, db_path=db_path)
            if ok:
                inserted += 1
            else:
                skipped += 1
                errors.append(f"Row {row_num} ({record['battery_id'] or '?'}): {msg}")

    return {"inserted": inserted, "skipped": skipped, "errors": errors}


def get_latest_assessments(db_path: Path = DB_PATH) -> list[dict]:
    """Return battery_modules joined with latest assessments ordered by battery_id."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                b.*,
                a.soh_percent,
                a.health_score,
                a.decision,
                a.reason,
                a.recommended_app,
                a.match_score
            FROM battery_modules b
            LEFT JOIN assessments a ON b.battery_id = a.battery_id
            ORDER BY b.battery_id ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def get_stored_packs(db_path: Path = DB_PATH) -> list[dict]:
    """Return all assembled storage packs along with their member battery IDs."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        pack_rows = conn.execute(
            "SELECT * FROM storage_packs ORDER BY pack_id ASC"
        ).fetchall()
        member_rows = conn.execute(
            "SELECT pack_id, battery_id FROM pack_members ORDER BY pack_id ASC, battery_id ASC"
        ).fetchall()

    members_by_pack: dict[str, list[str]] = {}
    for row in member_rows:
        members_by_pack.setdefault(row["pack_id"], []).append(row["battery_id"])

    packs: list[dict] = []
    for row in pack_rows:
        pack = dict(row)
        pack["member_ids"] = members_by_pack.get(pack["pack_id"], [])
        packs.append(pack)
    return packs


def get_simulation_runs(limit: int = 10, db_path: Path = DB_PATH) -> list[dict]:
    """Return recent simulation run summaries ordered by run_id descending."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM simulation_runs ORDER BY run_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
