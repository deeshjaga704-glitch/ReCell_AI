"""Flask web application wrapper for ReCell AI (Vercel-ready)."""

import csv
import io
from pathlib import Path
import sys

from flask import Flask, render_template, request

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core import (  # noqa: E402
    APPLICATION_PROFILES,
    build_virtual_packs,
    classify_battery,
    compute_sustainability_metrics,
    match_application,
)

V4_CSV_PATH = ROOT_DIR / "data" / "recell_simulation_batch_v4.csv"
SAMPLE_CSV_PATH = ROOT_DIR / "data" / "sample_batch.csv"

app = Flask(
    __name__,
    template_folder="../templates",
    static_folder="../static",
)

_SESSION_BATTERIES: list[dict] | None = None
_SESSION_SOURCE: str = "sample_batch.csv"


def _parse_csv_text(csv_text: str) -> tuple[list[dict], list[str]]:
    """Parse 11-column battery CSV telemetry into a list of dicts."""
    batteries: list[dict] = []
    warnings: list[str] = []

    reader = csv.DictReader(io.StringIO(csv_text))
    for row_num, raw in enumerate(reader, start=2):
        try:
            batteries.append(
                {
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
                    "record_source": (raw.get("record_source") or "CSV_UPLOAD").strip(),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            warnings.append(f"Row {row_num} skipped: {exc}")

    return batteries, warnings


def _load_default_batteries() -> tuple[list[dict], str, list[str]]:
    """Load recell_simulation_batch_v4.csv by default, falling back to sample_batch.csv."""
    path = V4_CSV_PATH if V4_CSV_PATH.exists() else SAMPLE_CSV_PATH
    csv_text = path.read_text(encoding="utf-8-sig")
    batteries, warnings = _parse_csv_text(csv_text)
    return batteries, path.name, warnings


def _run_pipeline(batteries: list[dict]) -> dict:
    """Execute core/ classification, matching, pack assembly, and sustainability metrics."""
    assessments: list[dict] = []
    matched_candidates: list[dict] = []

    for battery in batteries:
        classification = classify_battery(battery)
        match_result = match_application(battery, classification)

        assessments.append(
            {
                **battery,
                "soh_percent": classification["soh_percent"],
                "health_score": classification["health_score"],
                "decision": classification["decision"],
                "reason": classification["reason"],
                "recommended_app": match_result["recommended_app"],
                "match_score": match_result["match_score"],
            }
        )

        if classification["decision"] == "REUSE_CANDIDATE" and match_result["recommended_app"]:
            matched_candidates.append(
                {
                    **battery,
                    "soh_percent": classification["soh_percent"],
                    "health_score": classification["health_score"],
                    "recommended_app": match_result["recommended_app"],
                    "match_score": match_result["match_score"],
                }
            )

    packs, unassigned = build_virtual_packs(matched_candidates)
    metrics = compute_sustainability_metrics(batteries, assessments, packs)

    app_labels = list(APPLICATION_PROFILES.keys())
    app_values = [metrics["app_energy_kwh"].get(name, 0.0) for name in app_labels]

    return {
        "assessments": assessments,
        "packs": packs,
        "unassigned_count": len(unassigned),
        "metrics": metrics,
        "app_labels": app_labels,
        "app_values": app_values,
    }


@app.route("/", methods=["GET", "POST"])
@app.route("/upload", methods=["POST"])
def index():
    """Render dashboard and handle CSV batch uploads or manual module additions."""
    global _SESSION_BATTERIES, _SESSION_SOURCE

    warnings: list[str] = []
    status_message: str | None = None
    active_tab = "dashboard"

    if request.args.get("reset") == "1" or _SESSION_BATTERIES is None:
        _SESSION_BATTERIES, _SESSION_SOURCE, warnings = _load_default_batteries()

        if request.method == "GET" and request.args.get("reset") == "1":
        modules = []
        source_name = "Empty Workspace (Reset)"
        status_msg = "Workspace cleared — 0 modules screened. Upload a CSV or add a module manually."
    if request.method == "POST":
        action = request.form.get("action", "")
        uploaded_file = request.files.get("file")

        if action == "upload_csv" or (uploaded_file and uploaded_file.filename):
            if uploaded_file and uploaded_file.filename:
                csv_text = uploaded_file.read().decode("utf-8-sig", errors="replace")
                parsed, parse_warnings = _parse_csv_text(csv_text)
                warnings.extend(parse_warnings)
                if parsed:
                    _SESSION_BATTERIES = parsed
                    _SESSION_SOURCE = uploaded_file.filename
                    status_message = f"Loaded {len(parsed)} modules from {uploaded_file.filename}."
                else:
                    warnings.append("Uploaded CSV contained no valid battery rows.")
            else:
                warnings.append("Please select a CSV file to upload.")

        elif action == "manual_add":
            active_tab = "manual"
            try:
                battery_id = (request.form.get("battery_id") or "BATT-127").strip()
                new_mod = {
                    "battery_id": battery_id,
                    "chemistry": (request.form.get("chemistry") or "LFP").strip().upper(),
                    "nominal_voltage": float(request.form.get("nominal_voltage") or 48.0),
                    "rated_capacity_ah": float(request.form.get("rated_capacity_ah") or 100.0),
                    "measured_capacity_ah": float(request.form.get("measured_capacity_ah") or 88.0),
                    "internal_resistance_mohm": float(
                        request.form.get("internal_resistance_mohm") or 4.8
                    ),
                    "cycle_count": int(float(request.form.get("cycle_count") or 750)),
                    "max_temperature_c": float(request.form.get("max_temperature_c") or 33.5),
                    "physical_damage": 1 if request.form.get("physical_damage") else 0,
                    "fault_flag": 1 if request.form.get("fault_flag") else 0,
                    "record_source": "WEB_MANUAL_ADD",
                }
                _SESSION_BATTERIES = [
                    b for b in _SESSION_BATTERIES if b["battery_id"] != battery_id
                ]
                _SESSION_BATTERIES.append(new_mod)
                status_message = f"Added module {battery_id} and re-ran ReCell AI pipeline."
            except (TypeError, ValueError) as exc:
                warnings.append(f"Invalid manual input: {exc}")

    result = _run_pipeline(_SESSION_BATTERIES)
    return render_template(
        "index.html",
        source_label=_SESSION_SOURCE,
        status_message=status_message,
        warnings=warnings,
        active_tab=active_tab,
        metrics=result["metrics"],
        packs=result["packs"],
        assessments=result["assessments"],
        app_labels=result["app_labels"],
        app_values=result["app_values"],
    )

