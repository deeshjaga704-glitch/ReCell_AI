"""Input validation for battery module telemetry records."""

REQUIRED_FIELDS = (
    "battery_id",
    "chemistry",
    "nominal_voltage",
    "rated_capacity_ah",
    "measured_capacity_ah",
    "internal_resistance_mohm",
    "cycle_count",
    "max_temperature_c",
    "physical_damage",
    "fault_flag",
)


def validate_battery(battery: dict) -> tuple[bool, list[str]]:
    """Validate required fields and physical sanity bounds for a battery record."""
    errors: list[str] = []

    if not isinstance(battery, dict):
        return False, ["Battery record must be a dictionary."]

    for field in REQUIRED_FIELDS:
        if field not in battery or battery[field] is None:
            errors.append(f"Missing required field: {field}")

    if errors:
        return False, errors

    rated_cap = battery["rated_capacity_ah"]
    measured_cap = battery["measured_capacity_ah"]
    nominal_voltage = battery["nominal_voltage"]
    internal_resistance = battery["internal_resistance_mohm"]
    cycle_count = battery["cycle_count"]

    if not isinstance(rated_cap, (int, float)) or rated_cap <= 0:
        errors.append("rated_capacity_ah must be greater than 0.")

    if not isinstance(measured_cap, (int, float)) or measured_cap <= 0:
        errors.append("measured_capacity_ah must be greater than 0.")

    if (
        isinstance(rated_cap, (int, float))
        and isinstance(measured_cap, (int, float))
        and rated_cap > 0
        and measured_cap > rated_cap * 1.05
    ):
        errors.append("measured_capacity_ah cannot exceed 105% of rated_capacity_ah.")

    if not isinstance(nominal_voltage, (int, float)) or not (12.0 <= nominal_voltage <= 800.0):
        errors.append("nominal_voltage must be between 12.0V and 800.0V.")

    if not isinstance(internal_resistance, (int, float)) or internal_resistance <= 0:
        errors.append("internal_resistance_mohm must be greater than 0.")

    if not isinstance(cycle_count, (int, float)) or cycle_count < 0:
        errors.append("cycle_count must be non-negative.")

    return len(errors) == 0, errors
