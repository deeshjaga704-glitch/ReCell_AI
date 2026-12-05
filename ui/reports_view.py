"""Sustainability & Analytics Reports view with Matplotlib charts and export."""

import csv
from datetime import datetime
from pathlib import Path
from tkinter import filedialog
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from core.sustainability import DISCLAIMER_TEXT, compute_sustainability_metrics
from database import get_batteries, get_latest_assessments, get_stored_packs
from ui.theme import COLORS, FONTS


class ReportsView(ctk.CTkFrame):
    """Displays sustainability KPIs, dark-mode Matplotlib charts, and report export."""

    def __init__(self, master) -> None:
        super().__init__(master, fg_color=COLORS["bg_main"])
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.kpi_labels: dict[str, ctk.CTkLabel] = {}
        self.metrics: dict = {}
        self.packs: list[dict] = []
        self._canvas_widget: FigureCanvasTkAgg | None = None
        self._figure: Figure | None = None

        self._build_header()
        self._build_kpi_banner()
        self._build_chart_container()
        self._build_footer()
        self.refresh()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 10))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Sustainability & Analytics Report",
            font=FONTS["page_title"],
            text_color=COLORS["text_primary"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text="Second-life energy recovery, fleet diversion rate, and application allocation",
            font=FONTS["subtitle"],
            text_color=COLORS["text_secondary"],
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        ctk.CTkButton(
            header,
            text="Export Sustainability Report (.txt / .csv)",
            font=FONTS["body_bold"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="#052E16",
            height=36,
            width=270,
            command=self._handle_export_click,
        ).grid(row=0, column=1, rowspan=2, sticky="e")

    def _build_kpi_banner(self) -> None:
        banner = ctk.CTkFrame(self, fg_color="transparent")
        banner.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 12))

        cards = [
            ("kwh", "Total Recoverable Energy", COLORS["accent"]),
            ("diversion", "Fleet Diversion Rate", COLORS["blue"]),
            ("packs", "Assembled Virtual Packs", COLORS["text_primary"]),
            ("mass", "Est. Module Mass Diverted", COLORS["amber"]),
        ]
        for col, (key, title, color) in enumerate(cards):
            banner.grid_columnconfigure(col, weight=1, uniform="rep_kpi")
            card = ctk.CTkFrame(
                banner,
                fg_color=COLORS["bg_card"],
                border_width=1,
                border_color=COLORS["border"],
                corner_radius=10,
            )
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))

            ctk.CTkLabel(
                card,
                text=title,
                font=FONTS["kpi_label"],
                text_color=COLORS["text_secondary"],
            ).pack(anchor="w", padx=16, pady=(12, 2))

            val = ctk.CTkLabel(
                card,
                text="-",
                font=("Segoe UI", 22, "bold"),
                text_color=color,
            )
            val.pack(anchor="w", padx=16, pady=(0, 12))
            self.kpi_labels[key] = val

    def _build_chart_container(self) -> None:
        self.chart_frame = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=10,
        )
        self.chart_frame.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 10))
        self.chart_frame.grid_columnconfigure(0, weight=1)
        self.chart_frame.grid_rowconfigure(0, weight=1)

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=8,
        )
        footer.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 18))
        footer.grid_columnconfigure(0, weight=1)

        self.export_status = ctk.CTkLabel(
            footer,
            text="",
            font=FONTS["small"],
            text_color=COLORS["accent"],
        )
        self.export_status.grid(row=0, column=0, sticky="w", padx=14, pady=(8, 0))

        ctk.CTkLabel(
            footer,
            text=DISCLAIMER_TEXT,
            font=FONTS["small"],
            text_color=COLORS["text_muted"],
            wraplength=920,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=14, pady=(2, 10))

    def refresh(self) -> None:
        """Recompute sustainability metrics and redraw Matplotlib charts."""
        batteries = get_batteries()
        assessments = get_latest_assessments()
        self.packs = get_stored_packs()
        self.metrics = compute_sustainability_metrics(batteries, assessments, self.packs)

        self.kpi_labels["kwh"].configure(
            text=f"{self.metrics['total_recoverable_kwh']:.2f} kWh"
        )
        self.kpi_labels["diversion"].configure(
            text=f"{self.metrics['diversion_rate_percent']:.1f}%"
        )
        self.kpi_labels["packs"].configure(
            text=str(self.metrics["total_packs"])
        )
        self.kpi_labels["mass"].configure(
            text=f"{self.metrics['estimated_mass_diverted_kg']:.1f} kg"
        )
        self._render_charts()

    def _render_charts(self) -> None:
        if self._canvas_widget is not None:
            self._canvas_widget.get_tk_widget().destroy()
            self._canvas_widget = None

        fig = Figure(figsize=(10.2, 4.1), dpi=100, facecolor=COLORS["bg_card"])
        ax_donut = fig.add_subplot(121, facecolor=COLORS["bg_card"])
        ax_bar = fig.add_subplot(122, facecolor=COLORS["bg_card"])

        # Left Chart: Fleet Screening Disposition (Donut)
        counts = self.metrics["decision_counts"]
        labels = ["Reuse", "Inspection", "Safety Hold", "Recycling"]
        values = [
            counts["REUSE_CANDIDATE"],
            counts["INSPECTION_REQUIRED"],
            counts["SAFETY_HOLD"],
            counts["RECYCLING_ASSESSMENT"],
        ]
        colors = [COLORS["accent"], COLORS["amber"], COLORS["crimson"], COLORS["slate"]]

        non_zero = [(l, v, c) for l, v, c in zip(labels, values, colors) if v > 0]
        if non_zero:
            nz_labels, nz_vals, nz_colors = zip(*non_zero)
            wedges, texts, autotexts = ax_donut.pie(
                nz_vals,
                labels=nz_labels,
                colors=nz_colors,
                autopct="%1.1f%%",
                pctdistance=0.76,
                startangle=140,
                wedgeprops={"width": 0.42, "edgecolor": COLORS["bg_card"], "linewidth": 2},
                textprops={"color": COLORS["text_primary"], "fontsize": 9},
            )
            for auto in autotexts:
                auto.set_color("#F8FAFC")
                auto.set_fontsize(8)
        else:
            ax_donut.text(
                0.5, 0.5, "No Data", ha="center", va="center", color=COLORS["text_muted"]
            )
        ax_donut.set_title(
            "Fleet Screening Disposition",
            color=COLORS["text_primary"],
            fontsize=11,
            fontweight="bold",
            pad=12,
        )

        # Right Chart: Second-Life Capacity by Application (Horizontal Bar)
        app_energy = self.metrics["app_energy_kwh"]
        short_names = {
            "Community Microgrid Storage": "Microgrid",
            "Solar Energy Storage": "Solar Storage",
            "Solar Streetlight Storage": "Streetlight",
            "Low-Power Backup Systems": "Backup",
        }
        app_labels = [short_names.get(k, k) for k in app_energy.keys()]
        app_vals = list(app_energy.values())

        y_pos = list(range(len(app_labels)))
        bars = ax_bar.barh(y_pos, app_vals, color=COLORS["accent"], height=0.55)
        ax_bar.set_yticks(y_pos)
        ax_bar.set_yticklabels(app_labels, color=COLORS["text_primary"], fontsize=9)
        ax_bar.invert_yaxis()
        ax_bar.set_xlabel("Recoverable Energy (kWh)", color=COLORS["text_secondary"], fontsize=9)
        ax_bar.tick_params(axis="x", colors=COLORS["text_secondary"], labelsize=8)
        ax_bar.spines["top"].set_visible(False)
        ax_bar.spines["right"].set_visible(False)
        ax_bar.spines["left"].set_color(COLORS["border"])
        ax_bar.spines["bottom"].set_color(COLORS["border"])

        max_val = max(app_vals) if app_vals else 0.0
        ax_bar.set_xlim(0, max(max_val * 1.22, 10.0))
        for bar, val in zip(bars, app_vals):
            ax_bar.text(
                val + max(max_val * 0.02, 0.4),
                bar.get_y() + bar.get_height() / 2,
                f"{val:.1f} kWh",
                va="center",
                color=COLORS["text_primary"],
                fontsize=8,
            )
        ax_bar.set_title(
            "Second-Life Capacity by Application",
            color=COLORS["text_primary"],
            fontsize=11,
            fontweight="bold",
            pad=12,
        )

        fig.tight_layout(pad=2.0)
        self._figure = fig
        self._canvas_widget = FigureCanvasTkAgg(fig, master=self.chart_frame)
        self._canvas_widget.draw()
        self._canvas_widget.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

    def _handle_export_click(self) -> None:
        reports_dir = Path(__file__).resolve().parent.parent / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        default_name = f"recell_sustainability_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

        selected_path = filedialog.asksaveasfilename(
            title="Export Sustainability Report",
            initialdir=str(reports_dir),
            initialfile=default_name,
            defaultextension=".txt",
            filetypes=[("Text Report", "*.txt"), ("CSV Report", "*.csv")],
        )
        if not selected_path:
            return

        saved_archive = self.export_report(selected_path)
        self.export_status.configure(
            text=f"Report exported to {Path(selected_path).name} (archive saved in reports/{saved_archive.name})"
        )

    def export_report(self, target_path: str | None = None) -> Path:
        """Write executive sustainability report to target_path and archive in reports/."""
        reports_dir = Path(__file__).resolve().parent.parent / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_path = reports_dir / f"recell_report_{stamp}.txt"

        destinations = [archive_path]
        if target_path:
            dest = Path(target_path)
            if dest.resolve() != archive_path.resolve():
                destinations.append(dest)

        for dest in destinations:
            if dest.suffix.lower() == ".csv":
                self._write_csv_report(dest)
            else:
                self._write_text_report(dest)

        return archive_path

    def _write_text_report(self, path: Path) -> None:
        m = self.metrics
        lines = [
            "=" * 78,
            "  RECELL AI | TEAM REGENX — SUSTAINABILITY & SECOND-LIFE ENERGY REPORT",
            f"  Generated: {datetime.now().isoformat(timespec='seconds')}",
            "=" * 78,
            "",
            "1. EXECUTIVE SUMMARY",
            f"   Total Modules Screened      : {m['total_screened']}",
            f"   Fleet Diversion Rate        : {m['diversion_rate_percent']:.2f}%",
            f"   Assembled Virtual Packs     : {m['total_packs']}",
            f"   Total Recoverable Energy    : {m['total_recoverable_kwh']:.2f} kWh",
            f"   Est. Module Mass Diverted   : {m['estimated_mass_diverted_kg']:.1f} kg",
            "",
            "2. SCREENING DISPOSITION",
        ]
        for key, count in m["decision_counts"].items():
            pct = m["decision_percentages"][key]
            lines.append(f"   {key:<24}: {count:>3} ({pct:>5.1f}%)")

        lines.extend(["", "3. APPLICATION CAPACITY ALLOCATION"])
        for app_name, kwh in m["app_energy_kwh"].items():
            lines.append(f"   {app_name:<30}: {kwh:>7.2f} kWh")

        lines.extend(["", "4. ASSEMBLED VIRTUAL STORAGE PACKS"])
        for pack in self.packs:
            members = ", ".join(pack.get("member_ids", []))
            lines.append(
                f"   {pack['pack_id']} | {pack['application_name']:<27} | "
                f"{pack['chemistry']} | {pack['estimated_energy_kwh']:>5.2f} kWh | "
                f"Avg SoH: {pack['avg_soh_percent']:>5.2f}% | "
                f"R-Spread: {pack['resistance_spread_mohm']:>4.2f} mOhm | [{members}]"
            )

        lines.extend(["", "-" * 78, m["disclaimer"], "=" * 78])
        path.write_text("\n".join(lines), encoding="utf-8")

    def _write_csv_report(self, path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "pack_id",
                    "application_name",
                    "chemistry",
                    "nominal_voltage",
                    "module_count",
                    "total_capacity_ah",
                    "estimated_energy_kwh",
                    "avg_soh_percent",
                    "resistance_spread_mohm",
                    "member_ids",
                ]
            )
            for pack in self.packs:
                writer.writerow(
                    [
                        pack["pack_id"],
                        pack["application_name"],
                        pack["chemistry"],
                        pack["nominal_voltage"],
                        pack["module_count"],
                        pack["total_capacity_ah"],
                        pack["estimated_energy_kwh"],
                        pack["avg_soh_percent"],
                        pack["resistance_spread_mohm"],
                        ";".join(pack.get("member_ids", [])),
                    ]
                )
