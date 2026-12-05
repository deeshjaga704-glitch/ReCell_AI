"""Second-life application matching for qualified REUSE_CANDIDATE batteries."""

APPLICATION_PROFILES = {
    "Community Microgrid Storage": {
        "min_soh": 80.0,
        "max_r_ratio": 1.40,
        "target_kwh": 20.0,
        "modules_per_pack": 4,
    },
    "Solar Energy Storage": {
        "min_soh": 75.0,
        "max_r_ratio": 1.60,
        "target_kwh": 15.0,
        "modules_per_pack": 3,
    },
    "Solar Streetlight Storage": {
        "min_soh": 72.0,
        "max_r_ratio": 1.80,
        "target_kwh": 9.0,
        "modules_per_pack": 2,
    },
    "Low-Power Backup Systems": {
        "min_soh": 70.0,
        "max_r_ratio": 2.00,
        "target_kwh": 8.0,
        "modules_per_pack": 2,
    },
}


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def match_application(battery: dict, classification: dict) -> dict:
    """Rank eligible second-life applications for a REUSE_CANDIDATE battery."""
    if classification.get("decision") != "REUSE_CANDIDATE":
        return {
            "recommended_app": None,
            "match_score": 0.0,
            "ranked_applications": [],
        }

    soh = float(classification["soh_percent"])
    health_score = float(classification["health_score"])
    metrics = classification.get("metrics", {})
    r_ratio = float(metrics.get("resistance_ratio", 1.0))

    nominal_voltage = float(battery["nominal_voltage"])
    measured_capacity_ah = float(battery["measured_capacity_ah"])
    module_kwh = (nominal_voltage * measured_capacity_ah) / 1000.0
    voltage_fit = _clamp(100.0 - (abs(nominal_voltage - 48.0) / 48.0) * 100.0)

    ranked: list[dict] = []
    for app_name, profile in APPLICATION_PROFILES.items():
        if soh < profile["min_soh"] or r_ratio > profile["max_r_ratio"]:
            continue

        estimated_pack_kwh = module_kwh * profile["modules_per_pack"]
        per_module_target = profile["target_kwh"] / profile["modules_per_pack"]
        energy_fit = _clamp(
            100.0 - (abs(module_kwh - per_module_target) / per_module_target) * 100.0
        )

        resistance_fit = _clamp(((2.5 - r_ratio) / 1.5) * 100.0)

        match_score = round(
            0.40 * health_score
            + 0.30 * energy_fit
            + 0.20 * resistance_fit
            + 0.10 * voltage_fit,
            2,
        )
        ranked.append(
            {
                "application_name": app_name,
                "match_score": match_score,
                "estimated_pack_kwh": round(estimated_pack_kwh, 2),
                "modules_per_pack": profile["modules_per_pack"],
            }
        )

    ranked.sort(key=lambda item: (item["match_score"], item["estimated_pack_kwh"]), reverse=True)

    if not ranked:
        return {
            "recommended_app": None,
            "match_score": 0.0,
            "ranked_applications": [],
        }

    top = ranked[0]
    return {
        "recommended_app": top["application_name"],
        "match_score": top["match_score"],
        "ranked_applications": ranked,
    }
