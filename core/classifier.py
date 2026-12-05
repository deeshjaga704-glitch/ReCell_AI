"""Safety-first routing and second-life classification for battery modules."""

from core.battery_analyzer import analyze_battery
from core.data_validator import validate_battery


def classify_battery(battery: dict) -> dict:
    """Validate, analyze, and route a battery module into its disposition queue."""
    battery_id = battery.get("battery_id", "UNKNOWN") if isinstance(battery, dict) else "UNKNOWN"
    is_valid, errors = validate_battery(battery)

    if not is_valid:
        return {
            "battery_id": battery_id,
            "decision": "INSPECTION_REQUIRED",
            "reason": f"Validation failed: {'; '.join(errors)}",
            "soh_percent": 0.0,
            "health_score": 0.0,
            "metrics": {"validation_errors": errors},
        }

    metrics = analyze_battery(battery)
    soh = metrics["soh_percent"]
    health_score = metrics["health_score"]
    r_ratio = metrics["resistance_ratio"]

    if int(battery["physical_damage"]) == 1 or int(battery["fault_flag"]) == 1:
        flags = []
        if int(battery["physical_damage"]) == 1:
            flags.append("physical damage")
        if int(battery["fault_flag"]) == 1:
            flags.append("active fault flag")
        return {
            "battery_id": battery_id,
            "decision": "SAFETY_HOLD",
            "reason": f"Safety override triggered ({', '.join(flags)}).",
            "soh_percent": soh,
            "health_score": 0.0,
            "metrics": metrics,
        }

    if soh >= 65.0 and r_ratio > 2.0:
        return {
            "battery_id": battery_id,
            "decision": "INSPECTION_REQUIRED",
            "reason": f"Elevated internal resistance ratio ({r_ratio:.2f}x > 2.0x) despite {soh:.2f}% SoH.",
            "soh_percent": soh,
            "health_score": health_score,
            "metrics": metrics,
        }

    if soh >= 70.0 and health_score >= 60.0:
        return {
            "battery_id": battery_id,
            "decision": "REUSE_CANDIDATE",
            "reason": f"Meets second-life thresholds (SoH {soh:.2f}% >= 70%, Score {health_score:.2f} >= 60).",
            "soh_percent": soh,
            "health_score": health_score,
            "metrics": metrics,
        }

    if 60.0 <= soh < 70.0 and health_score >= 50.0:
        return {
            "battery_id": battery_id,
            "decision": "INSPECTION_REQUIRED",
            "reason": f"Borderline SoH ({soh:.2f}%) with moderate health score ({health_score:.2f}).",
            "soh_percent": soh,
            "health_score": health_score,
            "metrics": metrics,
        }

    return {
        "battery_id": battery_id,
        "decision": "RECYCLING_ASSESSMENT",
        "reason": f"Below reuse/inspection thresholds (SoH {soh:.2f}%, Score {health_score:.2f}).",
        "soh_percent": soh,
        "health_score": health_score,
        "metrics": metrics,
    }
