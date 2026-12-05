"""Greedy electrical-tolerance pack optimizer for second-life battery modules."""

from collections import defaultdict

from core.application_matcher import APPLICATION_PROFILES

MAX_SOH_SPREAD = 6.0
MAX_RESISTANCE_SPREAD_MOHM = 1.2


def build_virtual_packs(matched_candidates: list[dict]) -> tuple[list[dict], list[dict]]:
    """Group compatible REUSE_CANDIDATE modules into virtual second-life storage packs."""
    buckets: dict[tuple[str, str, float], list[dict]] = defaultdict(list)
    unassigned: list[dict] = []

    for candidate in matched_candidates:
        app_name = candidate.get("recommended_app")
        if not app_name or app_name not in APPLICATION_PROFILES:
            unassigned.append(candidate)
            continue
        key = (
            app_name,
            str(candidate["chemistry"]),
            float(candidate["nominal_voltage"]),
        )
        buckets[key].append(candidate)

    assembled_packs: list[dict] = []
    pack_counter = 1

    for key in sorted(buckets.keys()):
        app_name, chemistry, nominal_voltage = key
        required_size = APPLICATION_PROFILES[app_name]["modules_per_pack"]
        modules = sorted(
            buckets[key],
            key=lambda m: float(m["soh_percent"]),
            reverse=True,
        )

        used_indices: set[int] = set()
        for idx, anchor in enumerate(modules):
            if idx in used_indices:
                continue

            pack_indices = [idx]
            min_soh = float(anchor["soh_percent"])
            max_soh = min_soh
            min_r = float(anchor["internal_resistance_mohm"])
            max_r = min_r

            for j in range(idx + 1, len(modules)):
                if j in used_indices:
                    continue
                if len(pack_indices) == required_size:
                    break

                cand = modules[j]
                cand_soh = float(cand["soh_percent"])
                cand_r = float(cand["internal_resistance_mohm"])

                next_min_soh = min(min_soh, cand_soh)
                next_max_soh = max(max_soh, cand_soh)
                next_min_r = min(min_r, cand_r)
                next_max_r = max(max_r, cand_r)

                if (
                    next_max_soh - next_min_soh <= MAX_SOH_SPREAD
                    and next_max_r - next_min_r <= MAX_RESISTANCE_SPREAD_MOHM
                ):
                    pack_indices.append(j)
                    min_soh, max_soh = next_min_soh, next_max_soh
                    min_r, max_r = next_min_r, next_max_r

            if len(pack_indices) == required_size:
                used_indices.update(pack_indices)
                pack_modules = [modules[i] for i in pack_indices]
                total_capacity_ah = round(
                    sum(float(m["measured_capacity_ah"]) for m in pack_modules), 2
                )
                estimated_energy_kwh = round(
                    (nominal_voltage * total_capacity_ah) / 1000.0, 2
                )
                avg_soh_percent = round(
                    sum(float(m["soh_percent"]) for m in pack_modules) / required_size, 2
                )
                r_values = [float(m["internal_resistance_mohm"]) for m in pack_modules]
                resistance_spread_mohm = round(max(r_values) - min(r_values), 2)

                assembled_packs.append(
                    {
                        "pack_id": f"PACK-{pack_counter:02d}",
                        "application_name": app_name,
                        "chemistry": chemistry,
                        "nominal_voltage": nominal_voltage,
                        "module_count": required_size,
                        "total_capacity_ah": total_capacity_ah,
                        "estimated_energy_kwh": estimated_energy_kwh,
                        "avg_soh_percent": avg_soh_percent,
                        "resistance_spread_mohm": resistance_spread_mohm,
                        "member_ids": [m["battery_id"] for m in pack_modules],
                    }
                )
                pack_counter += 1

        for idx, module in enumerate(modules):
            if idx not in used_indices:
                unassigned.append(module)

    return assembled_packs, unassigned
