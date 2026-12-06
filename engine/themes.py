"""Built-in visual theme registry (mirrors studio/src/styles/ThemeRegistry.ts)."""

from __future__ import annotations

from engine.schema_v2 import ThemeTokens

THEME_REGISTRY: dict[str, ThemeTokens] = {
    "editorial_cream": ThemeTokens(
        theme_id="editorial_cream",
        bg_primary="#FAF6EE",
        bg_secondary="#ECE4D5",
        surface_hex="#FFFFFF",
        ink_hex="#1D1B24",
        accent_primary="#E65100",
        accent_secondary="#0F766E",
        caption_style="editorial_bar",
        font_display='"Segoe UI", "Trebuchet MS", sans-serif',
        font_body='"Segoe UI", "Calibri", sans-serif',
        paper_grain=0.18,
        outline_px=3.5,
        allow_manga_sfx_text=False,
    ),
    "dark_chalkboard": ThemeTokens(
        theme_id="dark_chalkboard",
        bg_primary="#1B262C",
        bg_secondary="#24343D",
        surface_hex="#141C21",
        ink_hex="#F4F6F8",
        accent_primary="#FBBF24",
        accent_secondary="#38BDF8",
        caption_style="chalk_hand",
        font_display='"Trebuchet MS", "Segoe UI", sans-serif',
        font_body='"Segoe UI", sans-serif',
        paper_grain=0.12,
        outline_px=3.5,
        allow_manga_sfx_text=False,
    ),
    "retro_cel_80s": ThemeTokens(
        theme_id="retro_cel_80s",
        bg_primary="#F7EFE5",
        bg_secondary="#E8D8C3",
        surface_hex="#FFFDF9",
        ink_hex="#23192D",
        accent_primary="#EC4899",
        accent_secondary="#0EA5E9",
        caption_style="pill_card",
        font_display='"Impact", "Arial Black", sans-serif',
        font_body='"Segoe UI", sans-serif',
        paper_grain=0.22,
        outline_px=4.5,
        allow_manga_sfx_text=False,
    ),
    "neon_lab": ThemeTokens(
        theme_id="neon_lab",
        bg_primary="#0F172A",
        bg_secondary="#1E293B",
        surface_hex="#162033",
        ink_hex="#F8FAFC",
        accent_primary="#22D3EE",
        accent_secondary="#A855F7",
        caption_style="minimal_glow",
        font_display='"Segoe UI", "Arial Black", sans-serif',
        font_body='"Segoe UI", sans-serif',
        paper_grain=0.0,
        outline_px=3.0,
        allow_manga_sfx_text=False,
    ),
    "watercolor_studio": ThemeTokens(
        theme_id="watercolor_studio",
        bg_primary="#F3F7F4",
        bg_secondary="#DCE8E1",
        surface_hex="#FFFFFF",
        ink_hex="#1F2933",
        accent_primary="#059669",
        accent_secondary="#D97706",
        caption_style="editorial_bar",
        font_display='"Georgia", "Trebuchet MS", serif',
        font_body='"Segoe UI", sans-serif',
        paper_grain=0.30,
        outline_px=3.2,
        allow_manga_sfx_text=False,
    ),
    "blueprint_tech": ThemeTokens(
        theme_id="blueprint_tech",
        bg_primary="#0D213F",
        bg_secondary="#14325C",
        surface_hex="#10294D",
        ink_hex="#F0F7FF",
        accent_primary="#38BDF8",
        accent_secondary="#F59E0B",
        caption_style="bold_kinetic",
        font_display='"Consolas", "Segoe UI", monospace',
        font_body='"Segoe UI", sans-serif',
        paper_grain=0.05,
        outline_px=3.0,
        allow_manga_sfx_text=False,
    ),
    "kamishibai_paper": ThemeTokens(
        theme_id="kamishibai_paper",
        bg_primary="#F6F3EB",
        bg_secondary="#EAE3D2",
        surface_hex="#FCFBF7",
        ink_hex="#1B1620",
        accent_primary="#FF003C",
        accent_secondary="#2563EB",
        caption_style="pill_card",
        font_display='"Arial Black", "Impact", sans-serif',
        font_body='"Segoe UI", sans-serif',
        paper_grain=0.25,
        outline_px=5.0,
        allow_manga_sfx_text=True,
    ),
}


def get_theme(theme_id: str | None = None) -> ThemeTokens:
    key = (theme_id or "editorial_cream").strip().lower()
    return THEME_REGISTRY.get(key, THEME_REGISTRY["editorial_cream"]).model_copy(deep=True)


def pick_theme_for_topic(topic: str, exclude_ids: list[str] | None = None) -> ThemeTokens:
    """Selects a topic-appropriate theme while avoiding recently used theme IDs."""
    low = topic.lower()
    excluded = set(exclude_ids or [])

    if any(k in low for k in ("space", "cosmos", "sleep", "dream", "night", "brain", "neuro", "parallel", "quantum")):
        preferred = ["neon_lab", "dark_chalkboard", "editorial_cream", "blueprint_tech"]
    elif any(k in low for k in ("bridge", "engine", "physics", "gravity", "code", "algorithm", "machine", "traffic", "highway")):
        preferred = ["blueprint_tech", "dark_chalkboard", "editorial_cream", "retro_cel_80s"]
    elif any(k in low for k in ("coffee", "morning", "habit", "water", "food", "health", "body", "eye", "nature", "plant")):
        preferred = ["editorial_cream", "watercolor_studio", "retro_cel_80s", "dark_chalkboard"]
    elif any(k in low for k in ("anime", "manga", "samurai", "martial", "duel", "shonen")):
        preferred = ["kamishibai_paper", "retro_cel_80s", "dark_chalkboard"]
    else:
        preferred = ["editorial_cream", "retro_cel_80s", "watercolor_studio", "dark_chalkboard", "blueprint_tech"]

    for tid in preferred:
        if tid not in excluded and tid in THEME_REGISTRY:
            return get_theme(tid)
    for tid in THEME_REGISTRY:
        if tid not in excluded:
            return get_theme(tid)
    return get_theme(preferred[0])
