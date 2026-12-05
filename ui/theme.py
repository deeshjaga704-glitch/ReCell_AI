"""Dark industrial-tech theme palette, fonts, and decision badge styles."""

COLORS = {
    "bg_main": "#0B1120",
    "bg_sidebar": "#0F172A",
    "bg_card": "#111827",
    "bg_card_alt": "#1E293B",
    "bg_input": "#1E293B",
    "border": "#1E293B",
    "border_bright": "#334155",
    "nav_active_bg": "#064E3B",
    "nav_active_accent": "#10B981",
    "text_primary": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent": "#10B981",
    "accent_hover": "#059669",
    "amber": "#F59E0B",
    "crimson": "#EF4444",
    "slate": "#64748B",
    "blue": "#3B82F6",
    "cyan": "#38BDF8",
}

DECISION_COLORS = {
    "REUSE_CANDIDATE": ("#10B981", "#064E3B"),
    "INSPECTION_REQUIRED": ("#F59E0B", "#451A03"),
    "SAFETY_HOLD": ("#EF4444", "#450A0A"),
    "RECYCLING_ASSESSMENT": ("#94A3B8", "#1E293B"),
    "PENDING": ("#3B82F6", "#172554"),
}

FONTS = {
    "brand": ("Segoe UI", 20, "bold"),
    "subtitle": ("Segoe UI", 11),
    "page_title": ("Segoe UI", 22, "bold"),
    "section_title": ("Segoe UI", 15, "bold"),
    "kpi_value": ("Segoe UI", 26, "bold"),
    "kpi_label": ("Segoe UI", 12),
    "body": ("Segoe UI", 12),
    "body_bold": ("Segoe UI", 12, "bold"),
    "mono": ("Consolas", 11),
    "mono_bold": ("Consolas", 11, "bold"),
    "mono_small": ("Consolas", 10),
    "small": ("Segoe UI", 11),
}
