"""Main CustomTkinter desktop application entry point for ReCell AI."""

from collections import Counter
import customtkinter as ctk

from core import build_virtual_packs, classify_battery, match_application
from database import (
    clear_results,
    get_batteries,
    get_stored_packs,
    init_db,
    log_simulation_run,
    save_assessments,
    save_packs,
    seed_sample_data,
)
from simulation import FactorySimulationView
from ui import DashboardView, IntakeView, PacksView, ReportsView
from ui.theme import COLORS, FONTS


class PlaceholderView(ctk.CTkFrame):
    """Clean placeholder frame for upcoming Factory Simulation and Sustainability views."""

    def __init__(self, master, title: str, subtitle: str, badge_text: str) -> None:
        super().__init__(master, fg_color=COLORS["bg_main"])
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=12,
            width=520,
            height=240,
        )
        card.grid(row=0, column=0)
        card.grid_propagate(False)

        ctk.CTkLabel(
            card,
            text=f"  {badge_text}  ",
            font=FONTS["small"],
            text_color=COLORS["amber"],
            fg_color="#451A03",
            corner_radius=6,
        ).pack(pady=(42, 12))

        ctk.CTkLabel(
            card,
            text=title,
            font=FONTS["page_title"],
            text_color=COLORS["text_primary"],
        ).pack(pady=(0, 6))

        ctk.CTkLabel(
            card,
            text=subtitle,
            font=FONTS["body"],
            text_color=COLORS["text_secondary"],
            wraplength=440,
            justify="center",
        ).pack(padx=24)

    def refresh(self) -> None:
        """No-op refresh hook for uniform view lifecycle."""


class ReCellApp(ctk.CTk):
    """Root desktop window for ReCell AI | Team ReGenX."""

    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")

        self.title("ReCell AI | Team ReGenX — Second-Life Battery Management System")
        self.geometry("1280x780")
        self.minsize(1100, 680)
        self.configure(fg_color=COLORS["bg_main"])

        init_db()
        seed_sample_data(total_records=100)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        self.nav_indicators: dict[str, ctk.CTkFrame] = {}
        self.views: dict[str, ctk.CTkFrame] = {}

        self._build_sidebar()
        self._build_views()
        self._update_sidebar_telemetry()
        self.show_view("dashboard")

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(
            self,
            width=240,
            fg_color=COLORS["bg_sidebar"],
            corner_radius=0,
            border_width=1,
            border_color=COLORS["border"],
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(7, weight=1)

        ctk.CTkLabel(
            sidebar,
            text="ReCell AI",
            font=FONTS["brand"],
            text_color=COLORS["accent"],
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(24, 2))

        ctk.CTkLabel(
            sidebar,
            text="Team ReGenX | BMS v1.0",
            font=FONTS["subtitle"],
            text_color=COLORS["text_secondary"],
        ).grid(row=1, column=0, sticky="w", padx=20, pady=(0, 22))

        nav_items = [
            ("dashboard", "Dashboard"),
            ("intake", "Battery Intake"),
            ("simulation", "Factory Simulation"),
            ("packs", "Pack Optimizer"),
            ("reports", "Sustainability Reports"),
        ]

        for idx, (key, label) in enumerate(nav_items, start=2):
            row_frame = ctk.CTkFrame(sidebar, fg_color="transparent", corner_radius=8)
            row_frame.grid(row=idx, column=0, padx=14, pady=3, sticky="ew")
            row_frame.grid_columnconfigure(1, weight=1)

            indicator = ctk.CTkFrame(
                row_frame,
                width=4,
                height=32,
                corner_radius=2,
                fg_color="transparent",
            )
            indicator.grid(row=0, column=0, padx=(2, 6), pady=4)
            self.nav_indicators[key] = indicator

            btn = ctk.CTkButton(
                row_frame,
                text=f"  {label}",
                anchor="w",
                font=FONTS["body_bold"],
                height=38,
                corner_radius=8,
                fg_color="transparent",
                hover_color=COLORS["bg_card_alt"],
                text_color=COLORS["text_secondary"],
                command=lambda k=key: self.show_view(k),
            )
            btn.grid(row=0, column=1, sticky="ew")
            self.nav_buttons[key] = btn

        # System Telemetry Footer Card
        telemetry_card = ctk.CTkFrame(
            sidebar,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border_bright"],
            corner_radius=8,
        )
        telemetry_card.grid(row=8, column=0, padx=16, pady=(0, 10), sticky="sew")

        ctk.CTkLabel(
            telemetry_card,
            text="DB: recell.db (Synced)",
            font=FONTS["mono_small"],
            text_color=COLORS["accent"],
        ).pack(anchor="w", padx=12, pady=(10, 4))

        self.telemetry_modules_lbl = ctk.CTkLabel(
            telemetry_card,
            text="Modules: 0",
            font=FONTS["mono_small"],
            text_color=COLORS["text_primary"],
        )
        self.telemetry_modules_lbl.pack(anchor="w", padx=12, pady=1)

        self.telemetry_packs_lbl = ctk.CTkLabel(
            telemetry_card,
            text="Packs: 0",
            font=FONTS["mono_small"],
            text_color=COLORS["text_primary"],
        )
        self.telemetry_packs_lbl.pack(anchor="w", padx=12, pady=1)

        self.telemetry_energy_lbl = ctk.CTkLabel(
            telemetry_card,
            text="Energy: 0.00 kWh",
            font=FONTS["mono_small"],
            text_color=COLORS["cyan"],
        )
        self.telemetry_energy_lbl.pack(anchor="w", padx=12, pady=(1, 10))

        self.pipeline_status = ctk.CTkLabel(
            sidebar,
            text="Ready",
            font=FONTS["small"],
            text_color=COLORS["text_muted"],
            wraplength=200,
            justify="left",
        )
        self.pipeline_status.grid(row=9, column=0, padx=18, pady=(0, 8), sticky="sw")

        run_btn = ctk.CTkButton(
            sidebar,
            text="Run ReCell Pipeline",
            font=FONTS["body_bold"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="#052E16",
            height=42,
            width=200,
            corner_radius=8,
            command=self.run_pipeline,
        )
        run_btn.grid(row=10, column=0, padx=18, pady=(0, 20), sticky="ew")

    def _build_views(self) -> None:
        container = ctk.CTkFrame(self, fg_color=COLORS["bg_main"], corner_radius=0)
        container.grid(row=0, column=1, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(0, weight=1)

        self.views["dashboard"] = DashboardView(container, on_run_pipeline=self.run_pipeline)
        self.views["intake"] = IntakeView(container, on_data_changed=self.refresh_all_views)
        self.views["simulation"] = FactorySimulationView(container)
        self.views["packs"] = PacksView(container)
        self.views["reports"] = ReportsView(container)

        for view in self.views.values():
            view.grid(row=0, column=0, sticky="nsew")

    def show_view(self, key: str) -> None:
        """Raise the selected view and update active sidebar pill styling."""
        if key != "simulation" and "simulation" in self.views:
            self.views["simulation"].pause_if_running()
        for name, btn in self.nav_buttons.items():
            indicator = self.nav_indicators[name]
            if name == key:
                btn.configure(
                    fg_color=COLORS["nav_active_bg"],
                    text_color=COLORS["text_primary"],
                )
                indicator.configure(fg_color=COLORS["nav_active_accent"])
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=COLORS["text_secondary"],
                )
                indicator.configure(fg_color="transparent")
        self.views[key].tkraise()

    def _update_sidebar_telemetry(self) -> None:
        batteries = get_batteries()
        packs = get_stored_packs()
        total_kwh = round(sum(float(p["estimated_energy_kwh"]) for p in packs), 2)
        self.telemetry_modules_lbl.configure(text=f"Modules: {len(batteries)}")
        self.telemetry_packs_lbl.configure(text=f"Packs: {len(packs)}")
        self.telemetry_energy_lbl.configure(text=f"Energy: {total_kwh:.2f} kWh")

    def refresh_all_views(self) -> None:
        """Refresh every view and sidebar telemetry from the latest SQLite state."""
        self._update_sidebar_telemetry()
        for view in self.views.values():
            view.refresh()

    def run_pipeline(self) -> None:
        """Execute classification, application matching, pack optimization, and persistence."""
        batteries = get_batteries()
        assessments: list[dict] = []
        matched_candidates: list[dict] = []

        for battery in batteries:
            classification = classify_battery(battery)
            match_result = match_application(battery, classification)

            assessments.append(
                {
                    "battery_id": classification["battery_id"],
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

        assembled_packs, _ = build_virtual_packs(matched_candidates)
        total_energy_kwh = round(
            sum(pack["estimated_energy_kwh"] for pack in assembled_packs), 2
        )
        counts = Counter(item["decision"] for item in assessments)

        clear_results()
        save_assessments(assessments)
        save_packs(assembled_packs)
        run_id = log_simulation_run(
            {
                "total_screened": len(batteries),
                "reuse_count": counts.get("REUSE_CANDIDATE", 0),
                "inspection_count": counts.get("INSPECTION_REQUIRED", 0),
                "safety_hold_count": counts.get("SAFETY_HOLD", 0),
                "recycling_count": counts.get("RECYCLING_ASSESSMENT", 0),
                "total_packs": len(assembled_packs),
                "total_energy_kwh": total_energy_kwh,
            }
        )

        self.pipeline_status.configure(
            text=f"Run #{run_id}: {len(batteries)} screened | {len(assembled_packs)} packs ({total_energy_kwh:.1f} kWh)",
            text_color=COLORS["accent"],
        )
        self.refresh_all_views()


def main() -> None:
    app = ReCellApp()
    app.mainloop()


if __name__ == "__main__":
    main()
