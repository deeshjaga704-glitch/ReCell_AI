"""Sustainability and second-life energy recovery analytics for ReCell AI."""

from collections import Counter

from core.application_matcher import APPLICATION_PROFILES

ESTIMATED_KG_PER_KWH = 11.5

DISCLAIMER_TEXT = (
    "Scope & Disclaimer: ReCell AI is an educational decision-support simulation "
    "inspired by UL 1974 screening principles. Mass diversion and energy recovery figures "
    "are conservative engineering simulation estimates and do not constitute certified "
    "battery safety testing or a certified LCA claim."
)


def compute_sustainability_metrics(
    batteries: list[dict],
    assessments: list[dict],
    packs: list[dict],
) -> dict:
    """Compute fleet disposition, recoverable kWh, chemistry split, and mass diversion."""
    total_screened = len(batteries)
    decision_counts = Counter(
        item.get("decision") or "PENDING" for item in assessments
    )

    reuse_count = decision_counts.get("REUSE_CANDIDATE", 0)
    inspection_count = decision_counts.get("INSPECTION_REQUIRED", 0)
    safety_hold_count = decision_counts.get("SAFETY_HOLD", 0)
    recycling_count = decision_counts.get("RECYCLING_ASSESSMENT", 0)

    def _pct(count: int) -> float:
        return round((count / total_screened) * 100.0, 2) if total_screened else 0.0

    decision_percentages = {
        "REUSE_CANDIDATE": _pct(reuse_count),
        "INSPECTION_REQUIRED": _pct(inspection_count),
        "SAFETY_HOLD": _pct(safety_hold_count),
        "RECYCLING_ASSESSMENT": _pct(recycling_count),
    }

    pack_energy_kwh = round(
        sum(float(p["estimated_energy_kwh"]) for p in packs), 2
    )

    battery_by_id = {b["battery_id"]: b for b in batteries}
    reuse_ids = {
        a["battery_id"] for a in assessments if a.get("decision") == "REUSE_CANDIDATE"
    }
    recycling_ids = {
        a["battery_id"]
        for a in assessments
        if a.get("decision") == "RECYCLING_ASSESSMENT"
    }

    reuse_candidate_kwh = round(
        sum(
            (float(battery_by_id[bid]["nominal_voltage"]) * float(battery_by_id[bid]["measured_capacity_ah"])) / 1000.0
            for bid in reuse_ids
            if bid in battery_by_id
        ),
        2,
    )

    app_energy_kwh = {app_name: 0.0 for app_name in APPLICATION_PROFILES}
    for pack in packs:
        app_name = pack["application_name"]
        app_energy_kwh[app_name] = round(
            app_energy_kwh.get(app_name, 0.0) + float(pack["estimated_energy_kwh"]), 2
        )

    chemistry_reuse = Counter(
        battery_by_id[bid]["chemistry"] for bid in reuse_ids if bid in battery_by_id
    )
    chemistry_recycling = Counter(
        battery_by_id[bid]["chemistry"]
        for bid in recycling_ids
        if bid in battery_by_id
    )

    diverted_rated_kwh = sum(
        (float(battery_by_id[bid]["nominal_voltage"]) * float(battery_by_id[bid]["rated_capacity_ah"])) / 1000.0
        for bid in reuse_ids
        if bid in battery_by_id
    )
    estimated_mass_diverted_kg = round(diverted_rated_kwh * ESTIMATED_KG_PER_KWH, 1)

    return {
        "total_screened": total_screened,
        "decision_counts": {
            "REUSE_CANDIDATE": reuse_count,
            "INSPECTION_REQUIRED": inspection_count,
            "SAFETY_HOLD": safety_hold_count,
            "RECYCLING_ASSESSMENT": recycling_count,
        },
        "decision_percentages": decision_percentages,
        "diversion_rate_percent": _pct(reuse_count),
        "total_packs": len(packs),
        "total_recoverable_kwh": pack_energy_kwh,
        "reuse_candidate_kwh": reuse_candidate_kwh,
        "app_energy_kwh": app_energy_kwh,
        "chemistry_reuse": dict(chemistry_reuse),
        "chemistry_recycling": dict(chemistry_recycling),
        "estimated_mass_diverted_kg": estimated_mass_diverted_kg,
        "disclaimer": DISCLAIMER_TEXT,
    }
