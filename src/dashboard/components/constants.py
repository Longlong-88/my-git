"""仪表盘页面共享视觉常量和徽章辅助。"""


# ── Severity Colors (hex for HTML/CSS) ────────────────────────────────────

SEVERITY_HEX = {
    "high": "#ef4444",
    "medium": "#f59e0b",
    "low": "#22c55e",
    "severe": "#ef4444",
    "moderate": "#f59e0b",
    "minor": "#22c55e",
}

# ── Severity Colors (Streamlit named colors for :color[text] syntax) ────

SEVERITY_COLORS = {
    "high": "red",
    "medium": "orange",
    "low": "green",
    "severe": "red",
    "moderate": "orange",
    "minor": "green",
}

# ── Severity Emoji ───────────────────────────────────────────────────────

SEVERITY_EMOJI = {
    "high": "\U0001f534",
    "medium": "\U0001f7e1",
    "low": "\U0001f7e2",
    "severe": "\U0001f534",
    "moderate": "\U0001f7e1",
    "minor": "\U0001f7e2",
}

# ── Severity Labels ──────────────────────────────────────────────────────

SEVERITY_LABELS = {
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "severe": "Critical",
    "moderate": "Warning",
    "minor": "Low",
}

# ── Role Colors (organizations) ──────────────────────────────────────────

ROLE_COLORS = {"admin": "#f59e0b", "manager": "#8b5cf6", "viewer": "#3b82f6"}

# ── Badge Helpers ────────────────────────────────────────────────────────


def html_badge(text: str, color: str, icon: str = "") -> str:
    """Rounded-pill HTML badge with tinted background and optional icon."""
    icon_part = f"{icon} " if icon else ""
    return (
        f'<span style="display:inline-block;padding:2px 10px;border-radius:9999px;'
        f"background:{color}15;color:{color};font-size:12px;font-weight:600;"
        f'white-space:nowrap;">{icon_part}{text}</span>'
    )


def severity_badge(severity: str) -> str:
    """HTML badge for a severity level (high/medium/low or severe/moderate/minor)."""
    label = severity.capitalize()
    color = SEVERITY_HEX.get(severity, "#6b7280")
    emoji = SEVERITY_EMOJI.get(severity, "")
    return html_badge(label, color, emoji)
