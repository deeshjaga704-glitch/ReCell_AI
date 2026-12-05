"""Pack Optimizer view displaying assembled virtual second-life storage packs."""

import customtkinter as ctk

from database import get_stored_packs
from ui.theme import COLORS, FONTS

PACK_FILTERS = [
    "All Packs",
    "Community Microgrid Storage",
    "Solar Energy Storage",
    "Solar Streetlight Storage",
    "Low-Power Backup Systems",
]


class PacksView(ctk.CTkFrame):
    """Displays filterable assembled virtual storage pack cards with health bars."""

    def __init__(self, master) -> None:
        super().__init__(master, fg_color=COLORS["bg_main"])
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.all_packs: list[dict] = []
        self.active_filter: str = "All Packs"
        self.filter_buttons: dict[str, ctk.CTkButton] = {}

        self._build_header()
        self._build_filter_pills()
        self.packs_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.packs_scroll.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.packs_scroll.grid_columnconfigure((0, 1), weight=1, uniform="pack_col")

        self.refresh()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Virtual Pack Optimizer",
            font=FONTS["page_title"],
            text_color=COLORS["text_primary"],
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text="Electrical-tolerance matched battery packs (SoH spread <= 6.0%, R-spread <= 1.2 mΩ)",
            font=FONTS["subtitle"],
            text_color=COLORS["text_secondary"],
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.summary_label = ctk.CTkLabel(
            header,
            text="0 Packs | 0.00 kWh",
            font=FONTS["mono_bold"],
            text_color=COLORS["accent"],
            fg_color=COLORS["bg_card"],
            corner_radius=8,
            padx=14,
            pady=6,
        )
        self.summary_label.grid(row=0, column=1, rowspan=2, sticky="e")

    def _build_filter_pills(self) -> None:
        pill_bar = ctk.CTkFrame(self, fg_color="transparent")
        pill_bar.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 10))

        for idx, label in enumerate(PACK_FILTERS):
            btn = ctk.CTkButton(
                pill_bar,
                text=label,
                font=FONTS["small"],
                height=30,
                corner_radius=15,
                fg_color=COLORS["nav_active_bg"] if label == self.active_filter else COLORS["bg_card"],
                hover_color=COLORS["bg_card_alt"],
                border_width=1,
                border_color=COLORS["accent"] if label == self.active_filter else COLORS["border_bright"],
                text_color=COLORS["text_primary"],
                command=lambda app=label: self.set_filter(app),
            )
            btn.grid(row=0, column=idx, padx=(0 if idx == 0 else 6, 0))
            self.filter_buttons[label] = btn

    def set_filter(self, app_name: str) -> None:
        """Filter displayed virtual packs by second-life application."""
        self.active_filter = app_name
        for name, btn in self.filter_buttons.items():
            is_active = name == app_name
            btn.configure(
                fg_color=COLORS["nav_active_bg"] if is_active else COLORS["bg_card"],
                border_color=COLORS["accent"] if is_active else COLORS["border_bright"],
            )
        self._render_packs()

    def refresh(self) -> None:
        """Reload assembled packs from SQLite and render pack cards."""
        self.all_packs = get_stored_packs()
        self._render_packs()

    def _render_packs(self) -> None:
        for child in self.packs_scroll.winfo_children():
            child.destroy()

        visible_packs = (
            self.all_packs
            if self.active_filter == "All Packs"
            else [p for p in self.all_packs if p["application_name"] == self.active_filter]
        )
        total_kwh = round(sum(float(p["estimated_energy_kwh"]) for p in visible_packs), 2)
        self.summary_label.configure(text=f"{len(visible_packs)} Packs  |  {total_kwh:.2f} kWh")

        if not visible_packs:
            ctk.CTkLabel(
                self.packs_scroll,
                text="No virtual packs match this filter.",
                font=FONTS["body"],
                text_color=COLORS["text_muted"],
            ).grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=16)
            return

        for idx, pack in enumerate(visible_packs):
            row_idx = idx // 2
            col_idx = idx % 2

            card = ctk.CTkFrame(
                self.packs_scroll,
                fg_color=COLORS["bg_card"],
                border_width=1,
                border_color=COLORS["border_bright"],
                corner_radius=10,
            )
            card.grid(row=row_idx, column=col_idx, sticky="nsew", padx=8, pady=8)
            card.grid_columnconfigure(0, weight=1)

            top_row = ctk.CTkFrame(card, fg_color="transparent")
            top_row.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 6))
            top_row.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(
                top_row,
                text=f" {pack['pack_id']} ",
                font=FONTS["mono_bold"],
                text_color="#052E16",
                fg_color=COLORS["accent"],
                corner_radius=6,
            ).grid(row=0, column=0, sticky="w")

            ctk.CTkLabel(
                top_row,
                text=pack["application_name"],
                font=FONTS["section_title"],
                text_color=COLORS["text_primary"],
            ).grid(row=0, column=1, sticky="w", padx=(10, 0))

            ctk.CTkLabel(
                top_row,
                text=f"{pack['estimated_energy_kwh']:.2f} kWh",
                font=("Consolas", 15, "bold"),
                text_color=COLORS["accent"],
            ).grid(row=0, column=2, sticky="e")

            specs_text = (
                f"Chemistry: {pack['chemistry']}   |   "
                f"Voltage: {pack['nominal_voltage']:.0f}V   |   "
                f"Modules: {pack['module_count']}   |   "
                f"Capacity: {pack['total_capacity_ah']:.1f} Ah"
            )
            ctk.CTkLabel(
                card,
                text=specs_text,
                font=FONTS["body"],
                text_color=COLORS["text_secondary"],
            ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 8))

            # Visual SoH Progress Bar
            soh_val = float(pack["avg_soh_percent"])
            soh_row = ctk.CTkFrame(card, fg_color="transparent")
            soh_row.grid(row=2, column=0, sticky="ew", padx=16, pady=2)
            soh_row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(
                soh_row,
                text=f"Avg SoH: {soh_val:.1f}%",
                font=FONTS["mono_small"],
                text_color=COLORS["text_primary"],
                width=120,
                anchor="w",
            ).grid(row=0, column=0, sticky="w")
            soh_bar = ctk.CTkProgressBar(
                soh_row,
                height=8,
                fg_color=COLORS["bg_main"],
                progress_color=COLORS["accent"],
            )
            soh_bar.set(max(0.0, min(1.0, soh_val / 100.0)))
            soh_bar.grid(row=0, column=1, sticky="ew", padx=(8, 0))

            # Visual Resistance Balance Indicator (closer to 0 mOhm spread = better balance)
            r_spread = float(pack["resistance_spread_mohm"])
            balance_ratio = max(0.05, min(1.0, 1.0 - (r_spread / 1.2) * 0.85))
            r_row = ctk.CTkFrame(card, fg_color="transparent")
            r_row.grid(row=3, column=0, sticky="ew", padx=16, pady=(2, 6))
            r_row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(
                r_row,
                text=f"R-Spread: {r_spread:.2f} mΩ",
                font=FONTS["mono_small"],
                text_color=COLORS["text_secondary"],
                width=120,
                anchor="w",
            ).grid(row=0, column=0, sticky="w")
            r_color = COLORS["cyan"] if r_spread <= 0.6 else COLORS["amber"]
            r_bar = ctk.CTkProgressBar(
                r_row,
                height=8,
                fg_color=COLORS["bg_main"],
                progress_color=r_color,
            )
            r_bar.set(balance_ratio)
            r_bar.grid(row=0, column=1, sticky="ew", padx=(8, 0))

            members_str = ", ".join(pack.get("member_ids", []))
            ctk.CTkLabel(
                card,
                text=f"Members: {members_str}",
                font=FONTS["mono_small"],
                text_color=COLORS["text_muted"],
                wraplength=420,
                justify="left",
            ).grid(row=4, column=0, sticky="w", padx=16, pady=(4, 14))
