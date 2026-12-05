"""CLI entry point for ReCell AI Day 2: Matching, Pack Assembly & Persistence."""

from collections import Counter
import sys

from core import build_virtual_packs, classify_battery, match_application
from database import (
    clear_results,
    get_batteries,
    init_db,
    log_simulation_run,
    save_assessments,
    save_packs,
    seed_sample_data,
)

QUEUE_ORDER = (
    "REUSE_CANDIDATE",
    "INSPECTION_REQUIRED",
    "SAFETY_HOLD",
    "RECYCLING_ASSESSMENT",
)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("=" * 82)
    print("  RECELL AI | TEAM REGENX — Day 2: Application Matching & Virtual Pack Assembly")
    print("=" * 82)

    init_db()
    inserted = seed_sample_data(total_records=100)
    batteries = get_batteries()

    status_msg = f"Seeded {inserted} new records" if inserted else "Loaded existing records"
    print(f"\n[Database] {status_msg} | Total battery modules: {len(batteries)}")

    assessments: list[dict] = []
    matched_candidates: list[dict] = []
    app_counts: Counter[str] = Counter()

    for battery in batteries:
        classification = classify_battery(battery)
        match_result = match_application(battery, classification)

        assessment_record = {
            "battery_id": classification["battery_id"],
            "soh_percent": classification["soh_percent"],
            "health_score": classification["health_score"],
            "decision": classification["decision"],
            "reason": classification["reason"],
            "recommended_app": match_result["recommended_app"],
            "match_score": match_result["match_score"],
        }
        assessments.append(assessment_record)

        if classification["decision"] == "REUSE_CANDIDATE":
            app_label = match_result["recommended_app"] or "UNMATCHED"
            app_counts[app_label] += 1
            if match_result["recommended_app"]:
                matched_candidates.append(
                    {
                        **battery,
                        "soh_percent": classification["soh_percent"],
                        "health_score": classification["health_score"],
                        "recommended_app": match_result["recommended_app"],
                        "match_score": match_result["match_score"],
                    }
                )

    assembled_packs, unassigned_modules = build_virtual_packs(matched_candidates)
    total_energy_kwh = round(
        sum(pack["estimated_energy_kwh"] for pack in assembled_packs), 2
    )

    queue_counts = Counter(item["decision"] for item in assessments)
    run_summary = {
        "total_screened": len(batteries),
        "reuse_count": queue_counts.get("REUSE_CANDIDATE", 0),
        "inspection_count": queue_counts.get("INSPECTION_REQUIRED", 0),
        "safety_hold_count": queue_counts.get("SAFETY_HOLD", 0),
        "recycling_count": queue_counts.get("RECYCLING_ASSESSMENT", 0),
        "total_packs": len(assembled_packs),
        "total_energy_kwh": total_energy_kwh,
    }

    clear_results()
    save_assessments(assessments)
    save_packs(assembled_packs)
    run_id = log_simulation_run(run_summary)

    print("\n--- Classification Breakdown ---")
    for queue in QUEUE_ORDER:
        print(f"  {queue:<22}: {queue_counts.get(queue, 0):>3}")

    print("\n--- Application Matching Distribution (REUSE_CANDIDATE) ---")
    if app_counts:
        for app_name, count in app_counts.most_common():
            print(f"  {app_name:<30}: {count:>3}")
    else:
        print("  No reuse candidates matched.")

    print(f"\n--- Assembled Virtual Storage Packs ({len(assembled_packs)} Packs) ---")
    for pack in assembled_packs:
        members = ", ".join(pack["member_ids"])
        print(
            f"  {pack['pack_id']} | {pack['application_name']:<27} | "
            f"{pack['chemistry']} | {pack['estimated_energy_kwh']:>5.2f} kWh | "
            f"Avg SoH: {pack['avg_soh_percent']:>5.2f}% | "
            f"R-Spread: {pack['resistance_spread_mohm']:>4.2f} mOhm | "
            f"Members: [{members}]"
        )

    print(
        f"\n[Summary] Run #{run_id} saved to recell.db | "
        f"Packs: {len(assembled_packs)} | "
        f"Unassigned Reuse Modules: {len(unassigned_modules)} | "
        f"Total Recoverable Energy: {total_energy_kwh:.2f} kWh"
    )


if __name__ == "__main__":
    main()
