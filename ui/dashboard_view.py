"""Executive Dashboard view for ReCell AI."""

from typing import Callable
import customtkinter as ctk

from database import get_latest_assessments, get_simulation_runs, get_stored_packs
from ui.theme import COLORS, FONTS


class DashboardView(ctk.CTkFrame):
    """Displays 5 KPI cards, recoverable energy summary, and recent simulation runs."""

    def __init__(self, master, on_run_pipeline: Callable[[], None]) -> None:
        super().__init__(master, fg_color=COLORS["bg_main"])
        self.on_run_pipeline = on_run_pipeline
        self.kpi_value_labels: dict[str, ctk.CTkLabel] = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self._build_header()
        self._build_kpi_row()
        self._build_energy_banner()
        self._build_runs_section()
        self.refresh()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 12))
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            header,
            text="Executive Dashboard",
            font=FONTS["page_title"],
            text_color=COLORS["text_primary"],
        )
        title.grid(row=0, column=0, sticky="w")

        subtitle = ctk.CTkLabel(
            header,
            text="Second-Life EV Battery Screening, Safety Routing & Energy Recovery Overview",
            font=FONTS["subtitle"],
            text_color=COLORS["text_secondary"],
        )
        subtitle.grid(row=1, column=0, sticky="w", pady=(2, 0))

        run_btn = ctk.CTkButton(
            header,
            text="Run Full Simulation",
            font=FONTS["body_bold"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="#052E16",
            height=38,
            width=180,
            command=self.on_run_pipeline,
        )
        run_btn.grid(row=0, column=1, rowspan=2, sticky="e")

    def _build_kpi_row(self) -> None:
        kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        kpi_frame.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 14))

        cards = [
            ("total", "Total Screened", COLORS["cyan"]),
            ("reuse", "Reuse Candidates", COLORS["accent"]),
            ("inspection", "Inspection Queue", COLORS["amber"]),
            ("safety", "Safety Holds", COLORS["crimson"]),
            ("recycling", "Recycling Queue", "#94A3B8"),
        ]
        for col, (key, label_text, accent_color) in enumerate(cards):
            kpi_frame.grid_columnconfigure(col, weight=1, uniform="kpi")
            card = ctk.CTkFrame(
                kpi_frame,
                fg_color=COLORS["bg_card"],
                border_width=1,
                border_color=COLORS["border_bright"],
                corner_radius=10,
            )
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))

            accent_strip = ctk.CTkFrame(
                card,
                height=4,
                fg_color=accent_color,
                corner_radius=2,
            )
            accent_strip.pack(fill="x", padx=10, pady=(8, 0))

            lbl = ctk.CTkLabel(
                card,
                text=label_text,
                font=FONTS["kpi_label"],
                text_color=COLORS["text_secondary"],
            )
            lbl.pack(anchor="w", padx=16, pady=(10, 2))

            val = ctk.CTkLabel(
                card,
                text="0",
                font=FONTS["kpi_value"],
                text_color=accent_color,
            )
            val.pack(anchor="w", padx=16, pady=(0, 14))
            self.kpi_value_labels[key] = val

    def _build_energy_banner(self) -> None:
        banner = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border_bright"],
            corner_radius=10,
        )
        banner.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 14))
        banner.grid_columnconfigure((0, 1, 2), weight=1)

        self.energy_label = ctk.CTkLabel(
            banner,
            text="0.00 kWh",
            font=("Consolas", 22, "bold"),
            text_color=COLORS["accent"],
        )
        self.packs_label = ctk.CTkLabel(
            banner,
            text="0 Virtual Packs",
            font=("Segoe UI", 18, "bold"),
            text_color=COLORS["text_primary"],
        )
        self.last_run_label = ctk.CTkLabel(
            banner,
            text="Last Run: Not yet executed",
            font=FONTS["mono"],
            text_color=COLORS["text_secondary"],
        )

        ctk.CTkLabel(
            banner,
            text="Total Recoverable Second-Life Energy",
            font=FONTS["kpi_label"],
            text_color=COLORS["text_secondary"],
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(12, 2))
        self.energy_label.grid(row=1, column=0, sticky="w", padx=18, pady=(0, 6))

        ctk.CTkLabel(
            banner,
            text="Assembled Storage Packs",
            font=FONTS["kpi_label"],
            text_color=COLORS["text_secondary"],
        ).grid(row=0, column=1, sticky="w", padx=18, pady=(12, 2))
        self.packs_label.grid(row=1, column=1, sticky="w", padx=18, pady=(0, 6))

        ctk.CTkLabel(
            banner,
            text="Pipeline Status",
            font=FONTS["kpi_label"],
            text_color=COLORS["text_secondary"],
        ).grid(row=0, column=2, sticky="w", padx=18, pady=(12, 2))
        self.last_run_label.grid(row=1, column=2, sticky="w", padx=18, pady=(0, 6))

        self.recovery_bar = ctk.CTkProgressBar(
            banner,
            height=8,
            fg_color=COLORS["bg_main"],
            progress_color=COLORS["accent"],
        )
        self.recovery_bar.set(0.0)
        self.recovery_bar.grid(row=2, column=0, columnspan=2, sticky="ew", padx=18, pady=(2, 12))

        self.recovery_pct_label = ctk.CTkLabel(
            banner,
            text="Capacity Recovery: 0.0% of Reuse Potential",
            font=FONTS["mono_small"],
            text_color=COLORS["text_secondary"],
        )
        self.recovery_pct_label.grid(row=2, column=2, sticky="w", padx=18, pady=(2, 12))

    def _build_runs_section(self) -> None:
        container = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=10,
        )
        container.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 20))
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            container,
            text="Recent Simulation Runs",
            font=FONTS["section_title"],
            text_color=COLORS["text_primary"],
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 8))

        header_row = ctk.CTkFrame(container, fg_color=COLORS["bg_card_alt"], corner_radius=6)
        header_row.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 4))
        columns = [
            ("Run", 60),
            ("Timestamp", 170),
            ("Screened", 80),
            ("Reuse", 70),
            ("Inspect", 70),
            ("Hold", 70),
            ("Recycle", 80),
            ("Packs", 70),
            ("Total kWh", 100),
        ]
        for idx, (col_name, width) in enumerate(columns):
            ctk.CTkLabel(
                header_row,
                text=col_name,
                width=width,
                anchor="w",
                font=FONTS["body_bold"],
                text_color=COLORS["text_secondary"],
            ).grid(row=0, column=idx, padx=6, pady=6, sticky="w")

        self.runs_scroll = ctk.CTkScrollableFrame(container, fg_color="transparent")
        self.runs_scroll.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 12))

    def refresh(self) -> None:
        """Reload KPI metrics, pack totals, and simulation run history from SQLite."""
        assessments = get_latest_assessments()
        packs = get_stored_packs()
        runs = get_simulation_runs(limit=10)

        total = len(assessments)
        reuse = sum(1 for a in assessments if a.get("decision") == "REUSE_CANDIDATE")
        inspection = sum(1 for a in assessments if a.get("decision") == "INSPECTION_REQUIRED")
        safety = sum(1 for a in assessments if a.get("decision") == "SAFETY_HOLD")
        recycling = sum(1 for a in assessments if a.get("decision") == "RECYCLING_ASSESSMENT")

        self.kpi_value_labels["total"].configure(text=str(total))
        self.kpi_value_labels["reuse"].configure(text=str(reuse))
        self.kpi_value_labels["inspection"].configure(text=str(inspection))
        self.kpi_value_labels["safety"].configure(text=str(safety))
        self.kpi_value_labels["recycling"].configure(text=str(recycling))

        total_kwh = round(sum(float(p["estimated_energy_kwh"]) for p in packs), 2)
        reuse_potential_kwh = sum(
            (float(a["nominal_voltage"]) * float(a["measured_capacity_ah"])) / 1000.0
            for a in assessments
            if a.get("decision") == "REUSE_CANDIDATE"
        )
        recovery_ratio = (total_kwh / reuse_potential_kwh) if reuse_potential_kwh > 0 else 0.0
        self.recovery_bar.set(max(0.0, min(1.0, recovery_ratio)))
        self.recovery_pct_label.configure(
            text=f"Pack Utilization: {recovery_ratio * 100:.1f}% of Reuse Potential"
        )

        self.energy_label.configure(text=f"{total_kwh:.2f} kWh")
        self.packs_label.configure(text=f"{len(packs)} Virtual Packs")

        if runs:
            self.last_run_label.configure(
                text=f"Run #{runs[0]['run_id']} @ {runs[0]['run_timestamp']}"
            )
        else:
            self.last_run_label.configure(text="Last Run: Not yet executed")

        for child in self.runs_scroll.winfo_children():
            child.destroy()

        if not runs:
            ctk.CTkLabel(
                self.runs_scroll,
                text="No simulation runs recorded yet. Click 'Run Full Simulation' to start.",
                font=FONTS["body"],
                text_color=COLORS["text_muted"],
            ).pack(anchor="w", padx=10, pady=12)
            return

        widths = [60, 170, 80, 70, 70, 70, 80, 70, 100]
        for row_idx, run in enumerate(runs):
            row_bg = COLORS["bg_card_alt"] if row_idx % 2 == 1 else "transparent"
            row_frame = ctk.CTkFrame(self.runs_scroll, fg_color=row_bg, corner_radius=4)
            row_frame.pack(fill="x", pady=1)
            values = [
                f"#{run['run_id']}",
                run["run_timestamp"],
                str(run["total_screened"]),
                str(run["reuse_count"]),
                str(run["inspection_count"]),
                str(run["safety_hold_count"]),
                str(run["recycling_count"]),
                str(run["total_packs"]),
                f"{float(run['total_energy_kwh']):.2f}",
            ]
            for col_idx, (val, width) in enumerate(zip(values, widths)):
                ctk.CTkLabel(
                    row_frame,
                    text=val,
                    width=width,
                    anchor="w",
                    font=FONTS["mono"] if col_idx in (0, 1, 8) else FONTS["body"],
                    text_color=COLORS["text_primary"],
                ).grid(row=0, column=col_idx, padx=6, pady=5, sticky="w")
