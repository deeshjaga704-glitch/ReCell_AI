"""State-of-Health and multi-factor health scoring for retired EV batteries."""

CHEMISTRY_BASELINES = {
    "LFP": {"base_resistance_mohm": 4.2, "max_cycles": 3500},
    "NMC": {"base_resistance_mohm": 5.5, "max_cycles": 2500},
    "NCA": {"base_resistance_mohm": 5.0, "max_cycles": 2500},
}
DEFAULT_BASELINE = {"base_resistance_mohm": 5.0, "max_cycles": 2500}


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def analyze_battery(battery: dict) -> dict:
    """Compute SoH percentage, normalized sub-scores (S, R, C, T), and weighted health score."""
    chemistry = str(battery.get("chemistry", "")).upper()
    baseline = CHEMISTRY_BASELINES.get(chemistry, DEFAULT_BASELINE)

    rated_cap = float(battery["rated_capacity_ah"])
    measured_cap = float(battery["measured_capacity_ah"])
    internal_resistance = float(battery["internal_resistance_mohm"])
    cycle_count = float(battery["cycle_count"])
    max_temp = float(battery["max_temperature_c"])

    soh_percent = round((measured_cap / rated_cap) * 100.0, 2)
    r_ratio = round(internal_resistance / baseline["base_resistance_mohm"], 3)

    s_score = round(_clamp((soh_percent - 50.0) * 2.5), 2)
    r_score = round(_clamp(((2.5 - r_ratio) / 1.5) * 100.0), 2)
    c_score = round(_clamp((1.0 - (cycle_count / baseline["max_cycles"])) * 100.0), 2)
    t_score = round(_clamp(((60.0 - max_temp) / 25.0) * 100.0), 2)

    health_score = round(
        0.50 * s_score + 0.25 * r_score + 0.15 * c_score + 0.10 * t_score,
        2,
    )

    return {
        "soh_percent": soh_percent,
        "resistance_ratio": r_ratio,
        "health_score": health_score,
        "sub_scores": {
            "S": s_score,
            "R": r_score,
            "C": c_score,
            "T": t_score,
        },
    }
