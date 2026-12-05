"""Battery Intake view: manual entry, CSV import, and searchable inventory table."""

from pathlib import Path
from tkinter import filedialog
from typing import Callable
import customtkinter as ctk

from database import add_battery_module, get_latest_assessments, import_batteries_from_csv
from ui.theme import COLORS, DECISION_COLORS, FONTS


class IntakeView(ctk.CTkFrame):
    """Provides manual battery intake, CSV batch import, and filterable inventory."""

    def __init__(self, master, on_data_changed: Callable[[], None]) -> None:
        super().__init__(master, fg_color=COLORS["bg_main"])
        self.on_data_changed = on_data_changed
        self.all_records: list[dict] = []

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self._build_header()
        self._build_manual_form()
        self._build_filter_bar()
        self._build_inventory_table()
        self.refresh()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 10))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Battery Intake & Inventory",
            font=FONTS["page_title"],
            text_color=COLORS["text_primary"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text="Register retired EV modules manually or import batch telemetry via CSV",
            font=FONTS["subtitle"],
            text_color=COLORS["text_secondary"],
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        ctk.CTkButton(
            header,
            text="Import CSV",
            font=FONTS["body_bold"],
            fg_color=COLORS["blue"],
            hover_color="#2563EB",
            height=36,
            width=140,
            command=self._handle_csv_import,
        ).grid(row=0, column=1, rowspan=2, sticky="e")

    def _build_manual_form(self) -> None:
        form = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=10,
        )
        form.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 10))

        ctk.CTkLabel(
            form,
            text="Manual Add Battery Module",
            font=FONTS["section_title"],
            text_color=COLORS["text_primary"],
        ).grid(row=0, column=0, columnspan=8, sticky="w", padx=16, pady=(12, 8))

        self.entries: dict[str, ctk.CTkEntry] = {}
        fields = [
            ("battery_id", "Battery ID", "BATT-111", 105),
            ("nominal_voltage", "Voltage (V)", "48.0", 80),
            ("rated_capacity_ah", "Rated Ah", "100.0", 80),
            ("measured_capacity_ah", "Measured Ah", "86.0", 90),
            ("internal_resistance_mohm", "Resist (mΩ)", "5.1", 85),
            ("cycle_count", "Cycles", "950", 75),
            ("max_temperature_c", "Max °C", "34.5", 75),
        ]

        for col, (key, label, default_val, width) in enumerate(fields):
            ctk.CTkLabel(
                form,
                text=label,
                font=FONTS["small"],
                text_color=COLORS["text_secondary"],
            ).grid(row=1, column=col, sticky="w", padx=(16 if col == 0 else 6, 6))

            entry = ctk.CTkEntry(
                form,
                width=width,
                fg_color=COLORS["bg_input"],
                border_color=COLORS["border"],
                font=FONTS["body"],
            )
            entry.insert(0, default_val)
            entry.grid(row=2, column=col, sticky="w", padx=(16 if col == 0 else 6, 6), pady=(2, 10))
            self.entries[key] = entry

        ctk.CTkLabel(
            form,
            text="Chemistry",
            font=FONTS["small"],
            text_color=COLORS["text_secondary"],
        ).grid(row=1, column=7, sticky="w", padx=6)

        self.chem_var = ctk.StringVar(value="LFP")
        ctk.CTkOptionMenu(
            form,
            values=["LFP", "NMC", "NCA"],
            variable=self.chem_var,
            width=85,
            fg_color=COLORS["bg_input"],
            button_color=COLORS["bg_card_alt"],
        ).grid(row=2, column=7, sticky="w", padx=6, pady=(2, 10))

        self.damage_var = ctk.IntVar(value=0)
        self.fault_var = ctk.IntVar(value=0)

        ctk.CTkCheckBox(
            form,
            text="Physical Damage",
            variable=self.damage_var,
            font=FONTS["small"],
        ).grid(row=3, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 12))

        ctk.CTkCheckBox(
            form,
            text="Fault Flag",
            variable=self.fault_var,
            font=FONTS["small"],
        ).grid(row=3, column=2, columnspan=2, sticky="w", padx=6, pady=(0, 12))

        ctk.CTkButton(
            form,
            text="Add Battery",
            font=FONTS["body_bold"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="#052E16",
            width=120,
            height=32,
            command=self._handle_manual_add,
        ).grid(row=3, column=6, columnspan=2, sticky="e", padx=12, pady=(0, 12))

        self.status_label = ctk.CTkLabel(
            form,
            text="",
            font=FONTS["small"],
            text_color=COLORS["text_secondary"],
        )
        self.status_label.grid(row=3, column=4, columnspan=2, sticky="w", padx=6, pady=(0, 12))

    def _build_filter_bar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 8))
        bar.grid_columnconfigure(0, weight=1)

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_table())

        search_entry = ctk.CTkEntry(
            bar,
            textvariable=self.search_var,
            placeholder_text="Search by Battery ID, Chemistry, or Application...",
            fg_color=COLORS["bg_card"],
            border_color=COLORS["border"],
            height=34,
        )
        search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.filter_var = ctk.StringVar(value="ALL")
        ctk.CTkOptionMenu(
            bar,
            values=[
                "ALL",
                "REUSE_CANDIDATE",
                "INSPECTION_REQUIRED",
                "SAFETY_HOLD",
                "RECYCLING_ASSESSMENT",
                "PENDING",
            ],
            variable=self.filter_var,
            width=190,
            height=34,
            fg_color=COLORS["bg_card"],
            button_color=COLORS["bg_card_alt"],
            command=lambda _: self._render_table(),
        ).grid(row=0, column=1, sticky="e")

    def _build_inventory_table(self) -> None:
        container = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=10,
        )
        container.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 20))
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(container, fg_color=COLORS["bg_card_alt"], corner_radius=6)
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 4))
        cols = [
            ("Battery ID", 85),
            ("Chem", 55),
            ("Cap (Ah)", 95),
            ("R (mΩ)", 65),
            ("Cycles", 60),
            ("SoH %", 65),
            ("Score", 60),
            ("Decision", 165),
            ("Recommended App", 200),
        ]
        for idx, (text, width) in enumerate(cols):
            ctk.CTkLabel(
                header,
                text=text,
                width=width,
                anchor="w",
                font=FONTS["body_bold"],
                text_color=COLORS["text_secondary"],
            ).grid(row=0, column=idx, padx=5, pady=6, sticky="w")

        self.table_scroll = ctk.CTkScrollableFrame(container, fg_color="transparent")
        self.table_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 10))

    def _handle_manual_add(self) -> None:
        try:
            record = {
                "battery_id": self.entries["battery_id"].get().strip(),
                "chemistry": self.chem_var.get(),
                "nominal_voltage": float(self.entries["nominal_voltage"].get()),
                "rated_capacity_ah": float(self.entries["rated_capacity_ah"].get()),
                "measured_capacity_ah": float(self.entries["measured_capacity_ah"].get()),
                "internal_resistance_mohm": float(self.entries["internal_resistance_mohm"].get()),
                "cycle_count": int(float(self.entries["cycle_count"].get())),
                "max_temperature_c": float(self.entries["max_temperature_c"].get()),
                "physical_damage": int(self.damage_var.get()),
                "fault_flag": int(self.fault_var.get()),
                "record_source": "MANUAL_ENTRY",
            }
        except ValueError:
            self.status_label.configure(
                text="Error: Enter valid numeric values.",
                text_color=COLORS["crimson"],
            )
            return

        ok, msg = add_battery_module(record)
        self.status_label.configure(
            text=msg,
            text_color=COLORS["accent"] if ok else COLORS["crimson"],
        )
        if ok:
            self.refresh()
            self.on_data_changed()

    def _handle_csv_import(self) -> None:
        initial_dir = Path(__file__).resolve().parent.parent / "data"
        file_path = filedialog.askopenfilename(
            title="Select Battery Telemetry CSV",
            initialdir=str(initial_dir) if initial_dir.exists() else None,
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not file_path:
            return

        result = import_batteries_from_csv(file_path)
        msg = f"CSV Import: {result['inserted']} inserted, {result['skipped']} skipped."
        self.status_label.configure(
            text=msg,
            text_color=COLORS["accent"] if result["inserted"] > 0 else COLORS["amber"],
        )
        self.refresh()
        self.on_data_changed()

    def refresh(self) -> None:
        """Reload joined battery and assessment records from SQLite."""
        self.all_records = get_latest_assessments()
        self._render_table()

    def _render_table(self) -> None:
        for child in self.table_scroll.winfo_children():
            child.destroy()

        query = self.search_var.get().strip().lower()
        decision_filter = self.filter_var.get()

        filtered = []
        for rec in self.all_records:
            decision = rec.get("decision") or "PENDING"
            if decision_filter != "ALL" and decision != decision_filter:
                continue
            if query:
                haystack = " ".join(
                    [
                        str(rec.get("battery_id", "")),
                        str(rec.get("chemistry", "")),
                        str(rec.get("recommended_app") or ""),
                    ]
                ).lower()
                if query not in haystack:
                    continue
            filtered.append(rec)

        widths = [85, 55, 95, 65, 60, 65, 60, 165, 200]
        for idx, rec in enumerate(filtered):
            bg = COLORS["bg_card_alt"] if idx % 2 == 1 else "transparent"
            row = ctk.CTkFrame(self.table_scroll, fg_color=bg, corner_radius=4)
            row.pack(fill="x", pady=1)

            soh = f"{rec['soh_percent']:.1f}%" if rec.get("soh_percent") is not None else "-"
            score = f"{rec['health_score']:.1f}" if rec.get("health_score") is not None else "-"
            decision = rec.get("decision") or "PENDING"
            app_name = rec.get("recommended_app") or "-"
            cap_text = f"{rec['measured_capacity_ah']:.1f}/{rec['rated_capacity_ah']:.0f}"

            fg_badge, bg_badge = DECISION_COLORS.get(
                decision, (COLORS["text_primary"], COLORS["bg_card_alt"])
            )

            values = [
                rec["battery_id"],
                rec["chemistry"],
                cap_text,
                f"{rec['internal_resistance_mohm']:.2f}",
                str(rec["cycle_count"]),
                soh,
                score,
                decision,
                app_name,
            ]
            for col_idx, (val, width) in enumerate(zip(values, widths)):
                if col_idx == 7:
                    badge = ctk.CTkLabel(
                        row,
                        text=f" {val} ",
                        width=width - 8,
                        anchor="w",
                        font=FONTS["small"],
                        text_color=fg_badge,
                        fg_color=bg_badge,
                        corner_radius=4,
                    )
                    badge.grid(row=0, column=col_idx, padx=5, pady=4, sticky="w")
                else:
                    ctk.CTkLabel(
                        row,
                        text=val,
                        width=width,
                        anchor="w",
                        font=FONTS["mono"] if col_idx in (0, 3, 5, 6) else FONTS["small"],
                        text_color=COLORS["text_primary"],
                    ).grid(row=0, column=col_idx, padx=5, pady=4, sticky="w")
