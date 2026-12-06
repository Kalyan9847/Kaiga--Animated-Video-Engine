"""Character persona & signature voice factory."""

from engine.characters.persona_factory import (
    PERSONA_ARCHETYPES,
    cast_persona_for_video,
    ensure_persona_background_contrast,
    get_persona,
)

__all__ = [
    "PERSONA_ARCHETYPES",
    "cast_persona_for_video",
    "ensure_persona_background_contrast",
    "get_persona",
]
