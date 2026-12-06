from __future__ import annotations

import colorsys
import math
import re
from planner.schema import (
    CameraMoveType,
    CharacterBlueprint,
    DirectionDraft,
    EmotionType,
    ScriptDraft,
    ShotCardType,
    ShotDirection,
)

ALL_CARDS: tuple[ShotCardType, ...] = (
    "CharacterHookCard",
    "SlashRevealCard",
    "ManhwaWhipCard",
    "PhysicsDropCard",
    "ExplainerDiagramCard",
    "SplitMangaPanelCard",
)

ALL_MOVES: tuple[CameraMoveType, ...] = (
    "dolly_push_in",
    "dolly_pull_out",
    "low_angle_orbit",
    "whip_pan_left",
    "whip_pan_right",
    "dutch_tilt",
    "top_down_drop",
    "static_tension",
)


def _hex_to_rgb01(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def _rgb01_to_lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = lin(rgb[0]), lin(rgb[1]), lin(rgb[2])
    x = (r * 0.4124564 + g * 0.3575761 + b * 0.1804375) / 0.95047
    y = (r * 0.2126729 + g * 0.7151522 + b * 0.0721750) / 1.00000
    z = (r * 0.0193339 + g * 0.1191920 + b * 0.9503041) / 1.08883

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else 7.787 * t + 16.0 / 116.0

    fx, fy, fz = f(x), f(y), f(z)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def color_delta_e(hex_a: str, hex_b: str) -> float:
    """CIE76 perceptual color distance Delta E."""
    la, aa, ba = _rgb01_to_lab(_hex_to_rgb01(hex_a))
    lb, ab, bb = _rgb01_to_lab(_hex_to_rgb01(hex_b))
    return math.sqrt((la - lb) ** 2 + (aa - ab) ** 2 + (ba - bb) ** 2)


def _clamp_natural_skin(skin_hex: str, topic: str) -> str:
    low = topic.lower()
    if any(k in low for k in ("alien", "zombie", "demon", "robot", "hulk", "cyber")):
        return skin_hex
    r, g, b = _hex_to_rgb01(skin_hex)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    # Keep anime skin warm peach-ivory, avoiding neon saturation or grey washout
    if s > 0.42 or v < 0.55 or not (0.01 <= h <= 0.14):
        return "#FFE2C8"
    return skin_hex


def _ensure_eye_contrast(skin_hex: str, eye_hex: str, accent_hex: str) -> str:
    if color_delta_e(skin_hex, eye_hex) >= 28.0:
        return eye_hex
    # Pick high-contrast iris from accent or crisp cobalt blue
    if color_delta_e(skin_hex, accent_hex) >= 34.0:
        r, g, b = _hex_to_rgb01(accent_hex)
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        rr, gg, bb = colorsys.hsv_to_rgb(h, max(0.6, min(0.88, s)), max(0.45, min(0.75, v)))
        return f"#{int(rr * 255):02X}{int(gg * 255):02X}{int(bb * 255):02X}"
    return "#2563EB"


def sanitize_character_palette(
    char: CharacterBlueprint,
    topic: str,
    accent_override: str | None = None,
) -> CharacterBlueprint:
    accent = accent_override or char.accent_hex
    skin = _clamp_natural_skin(char.skin_hex, topic)
    eye = _ensure_eye_contrast(skin, char.eye_hex, accent)
    hair = char.hair_hex
    # Keep dark/saturated hair distinguishable from warm paper backdrop (#F6F3EB)
    if color_delta_e(hair, "#F6F3EB") < 18.0:
        hair = "#2B314A"
    return char.model_copy(
        update={
            "skin_hex": skin,
            "eye_hex": eye,
            "hair_hex": hair,
            "accent_hex": accent,
        }
    )


def enrich_script_emotions(script: ScriptDraft) -> ScriptDraft:
    """Prevents flat all-neutral acting (lemo-opuscar DIRECTOR.md §9) by ensuring an emotional arc."""
    neutral_count = sum(1 for b in script.beats if b.emotion == "neutral")
    if len(script.beats) <= 2 or neutral_count <= max(1, int(len(script.beats) * 0.4)):
        return script

    new_beats = []
    n = len(script.beats)
    for idx, b in enumerate(script.beats):
        emo: EmotionType = b.emotion
        if emo == "neutral":
            low = b.narration.lower()
            if idx == 0:
                emo = "shocked"
            elif idx == n - 1:
                emo = "excited" if "!" in b.narration else "smug"
            elif any(w in low for w in ("crash", "smash", "explode", "scream", "burn", "danger", "panic", "rage", "break", "shatter")):
                emo = "angry"
            elif any(w in low for w in ("freeze", "frozen", "shock", "suddenly", "stop", "impossible", "widen", "gasp", "?!", "?")):
                emo = "shocked"
            elif any(w in low for w in ("quiet", "silent", "alone", "vanish", "sad", "empty", "lost", "cold", "shadow", "fade")):
                emo = "sad"
            elif any(w in low for w in ("power", "secret", "smart", "win", "billion", "empire", "master", "control", "trick")):
                emo = "smug"
            elif any(w in low for w in ("rush", "fly", "snap", "fast", "race", "glow", "alive", "!")):
                emo = "excited"
            else:
                arc_cycle: tuple[EmotionType, ...] = ("shocked", "excited", "smug", "sad", "angry")
                emo = arc_cycle[idx % len(arc_cycle)]
        new_beats.append(b.model_copy(update={"emotion": emo}))
    return script.model_copy(update={"beats": new_beats})


def _beat_supports_diagram(narration: str) -> bool:
    low = narration.lower()
    if re.search(r"\d", low):
        return True
    return any(
        w in low
        for w in (
            "percent", "double", "triple", "twice", "million", "billion", "thousand",
            "hundred", "seconds", "minutes", "hours", "speed", "weight", "pressure",
            "force", "rate", "level", "count", "zero", "ten ", "five ",
        )
    )


def enforce_direction_guardrails(
    script: ScriptDraft,
    direction: DirectionDraft,
    diagram_ok_ids: set[int] | None = None,
) -> list[ShotDirection]:
    """Enforces anti-repeat pacing, shot purpose (video-shotcraft/cinematic-skills), and cohesive FX cues."""
    by_id = {s.beat_id: s for s in direction.shots}
    out: list[ShotDirection] = []

    n = len(script.beats)
    prev_card: ShotCardType | None = None
    prev_move: CameraMoveType | None = None
    card_counts: dict[ShotCardType, int] = {c: 0 for c in ALL_CARDS}
    max_per_card = max(2, math.ceil(n / 3.0))
    # Diagram cards are allowed wherever the treatment asked for data/comparison/process visuals
    max_diagrams = max(1, math.ceil(n / 2.0)) if diagram_ok_ids else max(1, min(3, n // 5 + 1))

    for idx, beat in enumerate(script.beats):
        raw = by_id.get(beat.beat_id)
        if raw is None:
            raw = ShotDirection(
                beat_id=beat.beat_id,
                shot_card=ALL_CARDS[idx % len(ALL_CARDS)],
                camera_move=ALL_MOVES[idx % len(ALL_MOVES)],
                pose="pointing" if idx % 2 else "shocked",
                prop_query="none",
                prop_shader="cel_ink",
                physics_preset="none",
                sfx_cue="whoosh",
                jp_sfx="ドドン!",
            )

        card = raw.shot_card
        move = raw.camera_move
        pose = raw.pose
        sfx = raw.sfx_cue
        jp_sfx = raw.jp_sfx
        physics = raw.physics_preset
        shader = raw.prop_shader

        # Frame 0 is the poster: open on the presenter unless the director picked something else that is not a data card
        if idx == 0:
            if card in ("ExplainerDiagramCard", "PhysicsDropCard"):
                card = "CharacterHookCard"
            if sfx == "none":
                sfx = "impact_bass"
            if not jp_sfx:
                jp_sfx = "ドドン!"

        # Keep ExplainerDiagramCard strictly for numeric/metric/timer beats and cap total uses
        beat_diagram_ok = (
            beat.beat_id in diagram_ok_ids if diagram_ok_ids is not None else _beat_supports_diagram(beat.narration)
        )
        if card == "ExplainerDiagramCard" and (
            card_counts["ExplainerDiagramCard"] >= max_diagrams or not beat_diagram_ok
        ):
            alt_non_diag: list[ShotCardType] = [
                c for c in ("SplitMangaPanelCard", "ManhwaWhipCard", "SlashRevealCard", "PhysicsDropCard")
                if c != prev_card
            ]
            alt_non_diag.sort(key=lambda c: card_counts[c])
            card = alt_non_diag[0]

        # Prevent repeating identical shot_card back-to-back or overusing any single card
        if (prev_card and card == prev_card) or (idx > 0 and card_counts[card] >= max_per_card):
            alt_cards = [
                c for c in ALL_CARDS
                if c != prev_card
                and (c != "ExplainerDiagramCard" or (beat_diagram_ok and card_counts[c] < max_diagrams))
                and (c != "CharacterHookCard" or idx in (0, n - 1))
            ]
            if not alt_cards:
                alt_cards = [c for c in ALL_CARDS if c != prev_card]
            alt_cards.sort(key=lambda c: card_counts[c])
            card = alt_cards[0]

        # Only de-duplicate consecutive camera moves; no fixed "climax" is imposed on the video
        if prev_move and move == prev_move:
            alt_moves = [m for m in ALL_MOVES if m != prev_move]
            move = alt_moves[(idx + 2) % len(alt_moves)]

        # Match character pose to emotion when LLM left everything idle
        if pose == "idle" and beat.emotion == "shocked":
            pose = "shocked"
        elif pose == "idle" and beat.emotion == "smug":
            pose = "arms_crossed"

        # Enforce medium coherence per Shot Card
        if card == "PhysicsDropCard" and physics == "none":
            physics = "gravity_pour" if idx % 2 else "clone_stack"
        if card == "SlashRevealCard":
            if pose == "idle":
                pose = "sword_slash"
            if sfx in ("none", "whoosh"):
                sfx = "slash"
            if not jp_sfx:
                jp_sfx = "ザシュ!"
        if card == "ManhwaWhipCard" and sfx == "none":
            sfx = "whip"
        if card == "ExplainerDiagramCard" and not raw.gauge_label:
            raw = raw.model_copy(update={"gauge_label": beat.impact_word.upper()[:14]})
        if card != "ExplainerDiagramCard":
            raw = raw.model_copy(update={"gauge_label": "", "gauge_value": 100})
        if beat.emotion in ("shocked", "angry") and sfx == "none":
            sfx = "impact_bass"

        fixed = raw.model_copy(
            update={
                "shot_card": card,
                "camera_move": move,
                "pose": pose,
                "prop_shader": shader,
                "physics_preset": physics,
                "sfx_cue": sfx,
                "jp_sfx": jp_sfx,
            }
        )
        out.append(fixed)
        card_counts[card] += 1
        prev_card = card
        prev_move = move

    return out
