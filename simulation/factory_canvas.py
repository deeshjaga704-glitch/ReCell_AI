"""Smooth ~33 FPS Tkinter Canvas factory sorting & virtual pack assembly simulation."""

import math
import tkinter as tk
import customtkinter as ctk

from core import build_virtual_packs, classify_battery, match_application
from database import get_batteries
from ui.theme import COLORS, FONTS

LANE_CONFIG = {
    "REUSE_CANDIDATE": {
        "label": "REUSE CANDIDATE",
        "bay": "Virtual Pack Assembly Bay",
        "color": COLORS["accent"],
        "bg": "#064E3B",
        "y_frac": 0.22,
    },
    "INSPECTION_REQUIRED": {
        "label": "INSPECTION REQUIRED",
        "bay": "Secondary Inspection Zone",
        "color": COLORS["amber"],
        "bg": "#451A03",
        "y_frac": 0.44,
    },
    "SAFETY_HOLD": {
        "label": "SAFETY HOLD",
        "bay": "Isolated Safety Containment Bay",
        "color": COLORS["crimson"],
        "bg": "#450A0A",
        "y_frac": 0.66,
    },
    "RECYCLING_ASSESSMENT": {
        "label": "RECYCLING ASSESSMENT",
        "bay": "Material Recovery / Recycling Bay",
        "color": COLORS["slate"],
        "bg": "#1E293B",
        "y_frac": 0.88,
    },
}

APP_SHORT = {
    "Community Microgrid Storage": "Microgrid",
    "Solar Energy Storage": "Solar",
    "Solar Streetlight Storage": "Streetlight",
    "Low-Power Backup Systems": "Backup",
}


def _cubic_bezier_y(t: float, y0: float, y1: float) -> float:
    """Smooth cubic Bezier S-curve interpolation between y0 and y1."""
    t = max(0.0, min(1.0, t))
    u = 1.0 - t
    return (u ** 3) * y0 + 3 * (u ** 2) * t * y0 + 3 * u * (t ** 2) * y1 + (t ** 3) * y1


class FactorySimulationView(ctk.CTkFrame):
    """Animated factory floor driven by ReCell AI classification and pack optimization."""

    def __init__(self, master) -> None:
        super().__init__(master, fg_color=COLORS["bg_main"])
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._after_id: str | None = None
        self.is_running = False
        self.is_paused = False
        self.single_step_mode = False
        self.speed_mult = 1.0
        self.tread_offset = 0.0
        self.laser_phase = 0.0
        self.pulse_phase = 0.0
        self.diverter_y_frac = 0.50

        self.queue_items: list[dict] = []
        self.items_by_id: dict[str, dict] = {}
        self.active_modules: list[dict] = []
        self.spawn_index = 0
        self.spawn_cooldown = 0.0

        self.assembled_packs: list[dict] = []
        self.pack_by_member: dict[str, str] = {}
        self.pack_arrivals: dict[str, int] = {}
        self.completed_packs: set[str] = set()
        self.pack_glow_timers: dict[str, int] = {}

        self.processed_count = 0
        self.unlocked_kwh = 0.0
        self.bay_counts = {k: 0 for k in LANE_CONFIG}
        self.current_scanner_info: dict | None = None
        self.pinned_battery_id: str | None = None
        self.counter_labels: dict[str, ctk.CTkLabel] = {}

        self._build_control_bar()
        self._build_canvas()
        self._build_bottom_counters()
        self.refresh()

    def _build_control_bar(self) -> None:
        bar = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border_bright"],
            corner_radius=10,
        )
        bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 10))
        bar.grid_columnconfigure(5, weight=1)

        self.start_btn = ctk.CTkButton(
            bar,
            text="Start Simulation",
            font=FONTS["body_bold"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="#052E16",
            width=135,
            height=34,
            command=self.start_simulation,
        )
        self.start_btn.grid(row=0, column=0, padx=(12, 6), pady=10)

        self.pause_btn = ctk.CTkButton(
            bar,
            text="Pause",
            font=FONTS["body_bold"],
            fg_color=COLORS["bg_card_alt"],
            hover_color="#334155",
            width=95,
            height=34,
            command=self.toggle_pause,
        )
        self.pause_btn.grid(row=0, column=1, padx=5, pady=10)

        self.step_btn = ctk.CTkButton(
            bar,
            text="Step +1",
            font=FONTS["body_bold"],
            fg_color=COLORS["blue"],
            hover_color="#2563EB",
            width=85,
            height=34,
            command=self.step_single_module,
        )
        self.step_btn.grid(row=0, column=2, padx=5, pady=10)

        self.reset_btn = ctk.CTkButton(
            bar,
            text="Reset",
            font=FONTS["body_bold"],
            fg_color=COLORS["bg_card_alt"],
            hover_color="#334155",
            width=80,
            height=34,
            command=self.reset_simulation,
        )
        self.reset_btn.grid(row=0, column=3, padx=5, pady=10)

        self.speed_seg = ctk.CTkSegmentedButton(
            bar,
            values=["1x", "2x", "4x"],
            command=self._on_speed_change,
            fg_color=COLORS["bg_main"],
            selected_color=COLORS["blue"],
            selected_hover_color="#2563EB",
        )
        self.speed_seg.set("1x")
        self.speed_seg.grid(row=0, column=4, padx=10, pady=10)

        self.progress_label = ctk.CTkLabel(
            bar,
            text="Processed: 0 / 0 | Packs: 0 | Unlocked: 0.00 kWh",
            font=FONTS["mono"],
            text_color=COLORS["text_primary"],
            anchor="e",
        )
        self.progress_label.grid(row=0, column=5, padx=14, pady=10, sticky="e")

    def _build_canvas(self) -> None:
        canvas_frame = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border_bright"],
            corner_radius=10,
        )
        canvas_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 10))
        canvas_frame.grid_columnconfigure(0, weight=1)
        canvas_frame.grid_rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            canvas_frame,
            bg=COLORS["bg_main"],
            highlightthickness=0,
            cursor="hand2",
        )
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self.canvas.bind("<Configure>", lambda _e: self._draw_frame())
        self.canvas.bind("<Button-1>", self._on_canvas_click)

    def _build_bottom_counters(self) -> None:
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 16))

        items = [
            ("REUSE_CANDIDATE", "Reuse Candidates", COLORS["accent"]),
            ("INSPECTION_REQUIRED", "Inspection", COLORS["amber"]),
            ("SAFETY_HOLD", "Safety Hold", COLORS["crimson"]),
            ("RECYCLING_ASSESSMENT", "Recycling", COLORS["slate"]),
            ("PACKS_ASSEMBLED", "Packs Assembled", COLORS["cyan"]),
        ]
        for col, (key, label, color) in enumerate(items):
            footer.grid_columnconfigure(col, weight=1, uniform="sim_kpi")
            card = ctk.CTkFrame(
                footer,
                fg_color=COLORS["bg_card"],
                border_width=1,
                border_color=COLORS["border_bright"],
                corner_radius=8,
            )
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))

            ctk.CTkLabel(
                card,
                text=label,
                font=FONTS["small"],
                text_color=COLORS["text_secondary"],
            ).pack(anchor="w", padx=12, pady=(8, 0))

            val = ctk.CTkLabel(
                card,
                text="0",
                font=("Segoe UI", 20, "bold"),
                text_color=color,
            )
            val.pack(anchor="w", padx=12, pady=(0, 8))
            self.counter_labels[key] = val

    def _on_speed_change(self, value: str) -> None:
        self.speed_mult = float(value.replace("x", ""))

    def _on_canvas_click(self, event) -> None:
        """Pin full telemetry for a clicked battery block, or unpin on empty space."""
        hit_items = self.canvas.find_overlapping(
            event.x - 4, event.y - 4, event.x + 4, event.y + 4
        )
        clicked_id = None
        for item_id in hit_items:
            for tag in self.canvas.gettags(item_id):
                if tag.startswith("batt:"):
                    clicked_id = tag.split(":", 1)[1]
                    break
            if clicked_id:
                break

        self.pinned_battery_id = clicked_id
        self._draw_frame()

    def refresh(self) -> None:
        """Reload battery records and pre-compute classifications and virtual packs."""
        self.stop_animation()
        batteries = get_batteries()

        self.queue_items = []
        self.items_by_id = {}
        matched_candidates = []
        for battery in batteries:
            classification = classify_battery(battery)
            match_result = match_application(battery, classification)
            metrics = classification.get("metrics", {})
            item = {
                "battery_id": battery["battery_id"],
                "chemistry": battery["chemistry"],
                "nominal_voltage": battery["nominal_voltage"],
                "rated_capacity_ah": battery["rated_capacity_ah"],
                "measured_capacity_ah": battery["measured_capacity_ah"],
                "max_temperature_c": battery["max_temperature_c"],
                "r_ratio": metrics.get("resistance_ratio", 0.0),
                "soh_percent": classification["soh_percent"],
                "health_score": classification["health_score"],
                "decision": classification["decision"],
                "recommended_app": match_result["recommended_app"] or "N/A",
            }
            self.queue_items.append(item)
            self.items_by_id[item["battery_id"]] = item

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

        self.assembled_packs, _ = build_virtual_packs(matched_candidates)
        self.pack_by_member = {}
        for pack in self.assembled_packs:
            for member_id in pack["member_ids"]:
                self.pack_by_member[member_id] = pack["pack_id"]

        self.reset_simulation()

    def reset_simulation(self) -> None:
        """Reset simulation state to idle and redraw the factory floor."""
        self.stop_animation()
        self.is_running = False
        self.is_paused = False
        self.single_step_mode = False
        self.pause_btn.configure(text="Pause")
        self.active_modules = []
        self.spawn_index = 0
        self.spawn_cooldown = 0.0
        self.diverter_y_frac = 0.50
        self.processed_count = 0
        self.unlocked_kwh = 0.0
        self.current_scanner_info = None
        self.pinned_battery_id = None
        self.bay_counts = {k: 0 for k in self.bay_counts}
        self.pack_arrivals = {p["pack_id"]: 0 for p in self.assembled_packs}
        self.completed_packs = set()
        self.pack_glow_timers = {}

        self._update_counters()
        self._draw_frame()

    def start_simulation(self) -> None:
        """Start (or restart) the animated factory sorting simulation."""
        if self.processed_count >= len(self.queue_items) and self.queue_items:
            self.reset_simulation()

        self.single_step_mode = False
        self.is_running = True
        self.is_paused = False
        self.pause_btn.configure(text="Pause")
        if self._after_id is None:
            self._schedule_next_tick()

    def step_single_module(self) -> None:
        """Advance one battery module smoothly through the conveyor and sorting bay."""
        if self.processed_count >= len(self.queue_items) and self.queue_items:
            self.reset_simulation()

        if not self.active_modules and self.spawn_index < len(self.queue_items):
            item = self.queue_items[self.spawn_index]
            self.active_modules.append({**item, "x": 0.03, "y": 0.50, "scanned": False})
            self.spawn_index += 1
            self.spawn_cooldown = 0.095

        self.single_step_mode = True
        self.is_running = True
        self.is_paused = False
        self.pause_btn.configure(text="Resume")
        if self._after_id is None:
            self._schedule_next_tick()

    def toggle_pause(self) -> None:
        """Pause or resume the running simulation."""
        if not self.is_running:
            return
        self.single_step_mode = False
        self.is_paused = not self.is_paused
        self.pause_btn.configure(text="Resume" if self.is_paused else "Pause")
        if not self.is_paused and self._after_id is None:
            self._schedule_next_tick()

    def pause_if_running(self) -> None:
        """Pause animation cleanly when navigating away from the simulation tab."""
        self.stop_animation()
        if self.is_running:
            self.is_paused = True
            self.pause_btn.configure(text="Resume")

    def stop_animation(self) -> None:
        """Cancel any pending Tkinter after callback safely."""
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def destroy(self) -> None:
        self.stop_animation()
        super().destroy()

    def _schedule_next_tick(self) -> None:
        if self.is_running and not self.is_paused:
            self._after_id = self.after(30, self._tick)

    def _tick(self) -> None:
        self._after_id = None
        if not self.is_running or self.is_paused:
            return

        step = 0.0078 * self.speed_mult
        self.tread_offset = (self.tread_offset + 3.6 * self.speed_mult) % 24.0
        self.laser_phase = (self.laser_phase + 0.28 * self.speed_mult) % (2 * math.pi)
        self.pulse_phase = (self.pulse_phase + 0.22 * self.speed_mult) % (2 * math.pi)

        for pid in list(self.pack_glow_timers.keys()):
            self.pack_glow_timers[pid] -= 1
            if self.pack_glow_timers[pid] <= 0:
                del self.pack_glow_timers[pid]

        if not self.single_step_mode and self.spawn_index < len(self.queue_items):
            self.spawn_cooldown -= step
            if self.spawn_cooldown <= 0.0:
                item = self.queue_items[self.spawn_index]
                self.active_modules.append({**item, "x": 0.03, "y": 0.50, "scanned": False})
                self.spawn_index += 1
                self.spawn_cooldown = 0.095

        scanner_active_item = None
        target_diverter_y = self.diverter_y_frac
        remaining_modules: list[dict] = []
        arrived_this_tick = False

        for mod in self.active_modules:
            mod["x"] += step
            x = mod["x"]
            lane_y = LANE_CONFIG[mod["decision"]]["y_frac"]

            if 0.27 <= x <= 0.35:
                mod["scanned"] = True
                scanner_active_item = mod

            if 0.35 <= x <= 0.43:
                target_diverter_y = lane_y

            if x < 0.40:
                mod["y"] = 0.50
            elif x < 0.53:
                t = (x - 0.40) / 0.13
                mod["y"] = _cubic_bezier_y(t, 0.50, lane_y)
            else:
                mod["y"] = lane_y

            if x >= 0.72:
                self._on_module_arrived(mod)
                arrived_this_tick = True
            else:
                remaining_modules.append(mod)

        self.active_modules = remaining_modules
        self.diverter_y_frac += (target_diverter_y - self.diverter_y_frac) * 0.28
        if scanner_active_item is not None:
            self.current_scanner_info = scanner_active_item

        self._update_counters()
        self._draw_frame(scanner_active=scanner_active_item is not None, scanned_item=scanner_active_item)

        if self.single_step_mode and arrived_this_tick and not self.active_modules:
            self.is_paused = True
            self.single_step_mode = False
            self.pause_btn.configure(text="Resume")
            return

        if self.spawn_index >= len(self.queue_items) and not self.active_modules:
            self.is_running = False
            self.is_paused = False
            self.single_step_mode = False
            self.pause_btn.configure(text="Pause")
            return

        self._schedule_next_tick()

    def _on_module_arrived(self, mod: dict) -> None:
        self.processed_count += 1
        decision = mod["decision"]
        self.bay_counts[decision] += 1

        if decision == "REUSE_CANDIDATE":
            pack_id = self.pack_by_member.get(mod["battery_id"])
            if pack_id:
                self.pack_arrivals[pack_id] = self.pack_arrivals.get(pack_id, 0) + 1
                for pack in self.assembled_packs:
                    if (
                        pack["pack_id"] == pack_id
                        and pack_id not in self.completed_packs
                        and self.pack_arrivals[pack_id] >= pack["module_count"]
                    ):
                        self.completed_packs.add(pack_id)
                        self.pack_glow_timers[pack_id] = 28
                        self.unlocked_kwh = round(
                            self.unlocked_kwh + float(pack["estimated_energy_kwh"]), 2
                        )

    def _update_counters(self) -> None:
        total = len(self.queue_items)
        self.progress_label.configure(
            text=(
                f"Processed: {self.processed_count} / {total} | "
                f"Packs: {len(self.completed_packs)} | "
                f"Unlocked: {self.unlocked_kwh:.2f} kWh"
            )
        )
        for key, count in self.bay_counts.items():
            self.counter_labels[key].configure(text=str(count))
        self.counter_labels["PACKS_ASSEMBLED"].configure(text=str(len(self.completed_packs)))

    def _draw_frame(self, scanner_active: bool = False, scanned_item: dict | None = None) -> None:
        c = self.canvas
        c.delete("all")

        w = max(c.winfo_width(), 920)
        h = max(c.winfo_height(), 460)

        # Stage 1: Intake Conveyor Belt
        conv_y = 0.50 * h
        c.create_rectangle(
            0.02 * w, conv_y - 22, 0.40 * w, conv_y + 22,
            fill="#1E293B", outline="#334155", width=2
        )
        tx = 0.02 * w + self.tread_offset
        while tx < 0.40 * w - 4:
            c.create_line(tx, conv_y - 18, tx, conv_y + 18, fill="#475569", width=2)
            tx += 24
        c.create_text(
            0.13 * w, conv_y - 34,
            text="STAGE 1: INTAKE CONVEYOR",
            fill=COLORS["text_secondary"], font=("Segoe UI", 10, "bold")
        )

        # Stage 3: Curved Bezier Diversion Paths & 4 Color-Coded Lanes
        for decision, cfg in LANE_CONFIG.items():
            ly = cfg["y_frac"] * h
            pts = []
            for s in range(13):
                t = s / 12.0
                px = (0.40 + 0.13 * t) * w
                py = _cubic_bezier_y(t, 0.50, cfg["y_frac"]) * h
                pts.extend([px, py])
            c.create_line(*pts, fill=cfg["color"], width=3, dash=(6, 4), smooth=True)
            c.create_rectangle(
                0.53 * w, ly - 16, 0.72 * w, ly + 16,
                fill=cfg["bg"], outline=cfg["color"], width=2
            )
            c.create_text(
                0.625 * w, ly - 25,
                text=cfg["label"],
                fill=cfg["color"], font=("Segoe UI", 9, "bold")
            )

        # Pivoting Mechanical Diverter Arm
        div_x = 0.40 * w
        div_y = self.diverter_y_frac * h
        c.create_line(div_x - 8, conv_y, div_x + 32, div_y, fill="#38BDF8", width=6, capstyle=tk.ROUND)
        c.create_oval(div_x - 7, conv_y - 7, div_x + 7, conv_y + 7, fill="#F8FAFC", outline="#38BDF8", width=2)

        # Stage 2: Dynamic Diagnostic Scanner Gantry & Laser Sweep
        scan_x1, scan_x2 = 0.27 * w, 0.35 * w
        laser_color = (
            LANE_CONFIG[scanned_item["decision"]]["color"]
            if scanner_active and scanned_item
            else "#22D3EE"
        )
        c.create_rectangle(
            scan_x1, conv_y - 48, scan_x2, conv_y + 48,
            fill="", outline=laser_color if scanner_active else "#0E7490", width=3
        )
        sweep_ratio = 0.5 + 0.42 * math.sin(self.laser_phase)
        beam_x = scan_x1 + (scan_x2 - scan_x1) * sweep_ratio
        c.create_line(
            beam_x, conv_y - 44, beam_x, conv_y + 44,
            fill=laser_color, width=3 if scanner_active else 1.5
        )
        c.create_text(
            (scan_x1 + scan_x2) / 2, conv_y - 60,
            text="DIAGNOSTIC SCANNER",
            fill=laser_color, font=("Segoe UI", 9, "bold")
        )

        # Scanner Telemetry HUD (shows pinned module or live scanned module)
        hud_info = (
            self.items_by_id.get(self.pinned_battery_id)
            if self.pinned_battery_id
            else self.current_scanner_info
        )
        hud_border = (
            COLORS["cyan"]
            if self.pinned_battery_id
            else (laser_color if scanner_active else COLORS["border_bright"])
        )
        c.create_rectangle(
            0.02 * w, 0.03 * h, 0.38 * w, 0.33 * h,
            fill=COLORS["bg_card"], outline=hud_border, width=2
        )
        hud_title = (
            f"TELEMETRY HUD [PINNED: {self.pinned_battery_id}]"
            if self.pinned_battery_id
            else "SCANNER TELEMETRY HUD (Click battery to inspect)"
        )
        c.create_text(
            0.032 * w, 0.065 * h, anchor="w",
            text=hud_title,
            fill=COLORS["cyan"], font=("Segoe UI", 9, "bold")
        )
        if hud_info:
            dec_color = LANE_CONFIG[hud_info["decision"]]["color"]
            l1 = (
                f"ID: {hud_info['battery_id']} | {hud_info['chemistry']} | "
                f"{hud_info['nominal_voltage']:.0f}V | "
                f"{hud_info['measured_capacity_ah']:.1f}/{hud_info['rated_capacity_ah']:.0f}Ah"
            )
            l2 = (
                f"SoH: {hud_info['soh_percent']:.1f}% | R-Ratio: {hud_info['r_ratio']:.2f}x | "
                f"Temp: {hud_info['max_temperature_c']:.1f}°C | Score: {hud_info['health_score']:.1f}"
            )
            l3 = f"Decision: {hud_info['decision']}  ->  {hud_info['recommended_app']}"
            c.create_text(0.032 * w, 0.13 * h, anchor="w", text=l1, fill=COLORS["text_primary"], font=("Consolas", 9))
            c.create_text(0.032 * w, 0.195 * h, anchor="w", text=l2, fill=COLORS["text_secondary"], font=("Consolas", 9))
            c.create_text(0.032 * w, 0.265 * h, anchor="w", text=l3, fill=dec_color, font=("Segoe UI", 9, "bold"))
        else:
            c.create_text(
                0.032 * w, 0.18 * h, anchor="w",
                text="Awaiting module entry into scanner arch...",
                fill=COLORS["text_muted"], font=("Segoe UI", 10)
            )

        # Stage 4: Virtual Pack Assembly Bay (Top Right)
        c.create_rectangle(
            0.73 * w, 0.03 * h, 0.98 * w, 0.42 * h,
            fill=COLORS["bg_card"], outline=COLORS["accent"], width=2
        )
        c.create_text(
            0.855 * w, 0.065 * h,
            text=f"VIRTUAL PACK ASSEMBLY BAY ({len(self.completed_packs)}/{len(self.assembled_packs)})",
            fill=COLORS["accent"], font=("Segoe UI", 10, "bold")
        )
        self._draw_pack_grid(c, 0.742 * w, 0.10 * h, 0.968 * w, 0.405 * h)

        # Lower 3 Destination Bays
        lower_bays = [
            ("INSPECTION_REQUIRED", 0.45 * h, 0.60 * h),
            ("SAFETY_HOLD", 0.63 * h, 0.78 * h),
            ("RECYCLING_ASSESSMENT", 0.81 * h, 0.96 * h),
        ]
        for decision, y1, y2 in lower_bays:
            cfg = LANE_CONFIG[decision]
            c.create_rectangle(
                0.73 * w, y1, 0.98 * w, y2,
                fill=cfg["bg"], outline=cfg["color"], width=2
            )
            c.create_text(
                0.855 * w, (y1 + y2) / 2 - 10,
                text=cfg["bay"],
                fill=cfg["color"], font=("Segoe UI", 10, "bold")
            )
            c.create_text(
                0.855 * w, (y1 + y2) / 2 + 12,
                text=f"Modules Routed: {self.bay_counts[decision]}",
                fill=COLORS["text_primary"], font=("Consolas", 10)
            )

        # Active Battery Module Blocks + Pulse Rings
        for mod in self.active_modules:
            mx = mod["x"] * w
            my = mod["y"] * h
            color = LANE_CONFIG[mod["decision"]]["color"] if mod["scanned"] else COLORS["cyan"]
            is_pinned = mod["battery_id"] == self.pinned_battery_id

            if 0.27 <= mod["x"] <= 0.35:
                r = 26 + 8 * abs(math.sin(self.pulse_phase))
                c.create_oval(
                    mx - r, my - r * 0.65, mx + r, my + r * 0.65,
                    outline=color, width=2
                )

            tag = f"batt:{mod['battery_id']}"
            c.create_rectangle(
                mx - 25, my - 13, mx + 25, my + 13,
                fill=COLORS["bg_card_alt"],
                outline="#FFFFFF" if is_pinned else color,
                width=3 if is_pinned else 2,
                tags=(tag,),
            )
            c.create_text(
                mx, my,
                text=mod["battery_id"],
                fill=COLORS["text_primary"],
                font=("Consolas", 8, "bold"),
                tags=(tag,),
            )

    def _draw_pack_grid(self, c: tk.Canvas, x1: float, y1: float, x2: float, y2: float) -> None:
        if not self.assembled_packs:
            c.create_text((x1 + x2) / 2, (y1 + y2) / 2, text="No packs configured", fill=COLORS["text_muted"])
            return

        cols = 3
        max_visible = min(len(self.assembled_packs), 15)
        rows = max(1, (max_visible + cols - 1) // cols)
        cell_w = (x2 - x1) / cols
        cell_h = (y2 - y1) / rows

        for idx in range(max_visible):
            pack = self.assembled_packs[idx]
            pid = pack["pack_id"]
            r = idx // cols
            col = idx % cols
            px1 = x1 + col * cell_w + 3
            py1 = y1 + r * cell_h + 3
            px2 = x1 + (col + 1) * cell_w - 3
            py2 = y1 + (r + 1) * cell_h - 3

            is_done = pid in self.completed_packs
            is_glowing = pid in self.pack_glow_timers
            arrived = self.pack_arrivals.get(pid, 0)

            fill_c = "#065F46" if is_glowing else ("#064E3B" if is_done else COLORS["bg_main"])
            out_c = "#34D399" if is_glowing else (COLORS["accent"] if is_done else COLORS["border_bright"])
            out_w = 2.5 if is_glowing else 1.5

            c.create_rectangle(px1, py1, px2, py2, fill=fill_c, outline=out_c, width=out_w)
            short_app = APP_SHORT.get(pack["application_name"], "Pack")
            label = (
                f"{pid} {short_app}\n{pack['estimated_energy_kwh']:.1f}kWh"
                if is_done
                else f"{pid} [{arrived}/{pack['module_count']}]"
            )
            c.create_text(
                (px1 + px2) / 2, (py1 + py2) / 2,
                text=label,
                fill="#A7F3D0" if is_glowing else (COLORS["accent"] if is_done else COLORS["text_muted"]),
                font=("Consolas", 7, "bold" if is_done else "normal"),
                justify="center",
            )
