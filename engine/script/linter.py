"""Deterministic conversational script linter & anti-robotic/anti-leak gate."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Sequence

STAGE_DIRECTION_PATTERNS = (
    r"\btitle card\b",
    r"\bcamera (?:zooms|pans|cuts|tilts|tracks|dollies)\b",
    r"\bcut to\b",
    r"\bfade in\b",
    r"\bfade out\b",
    r"\bclose[- ]up\b",
    r"\bpresenter (?:points|smiles|holds|walks|looks|dashes)\b",
    r"\bon screen\b",
    r"\bpanel #\d+\b",
    r"\bsound effect\b",
)

ROBOTIC_PHRASE_PATTERNS = (
    r"\bfurthermore\b",
    r"\bconsequently\b",
    r"\bmoreover\b",
    r"\badditionally\b",
    r"\bguaranteed by\b",
    r"\bin conclusion\b",
    r"\bas previously mentioned\b",
    r"\bin today'?s video\b",
    r"\bdon'?t forget to like\b",
    r"\bthroughout the day\b",
)

IMPACT_STOPWORDS = {
    "a", "an", "the", "my", "your", "our", "his", "her", "its", "their",
    "this", "that", "these", "those", "and", "or", "but", "so", "if", "as",
    "in", "on", "at", "to", "for", "of", "by", "from", "with", "into", "is",
    "are", "was", "were", "be", "been", "being", "it", "they", "you", "we",
    "he", "she", "i", "do", "does", "did", "can", "will", "just", "very",
    "really", "then", "than", "when", "where", "while", "how", "what", "why",
    "creating", "causing", "making", "turning", "allowing", "having", "getting",
}

POSITIVE_TAKEAWAY_HINTS = (
    "steady", "smooth", "clear", "better", "fix", "trick", "works", "simple",
    "easy", "energy", "focus", "calm", "save", "try", "morning", "sunlight",
    "hydrate", "water", "natural", "refresh",
)

NEGATIVE_EMOTIONS = {"frustrated", "tired", "skeptical"}

SPAN_RE = re.compile(r"\[\[([^\|\]]+)\|([^\]]+)\]{1,2}")


def strip_display_markup(text: str) -> tuple[str, str]:
    """Returns (spoken_text, display_text) from a line with optional [[spoken|display]] spans."""
    spoken = SPAN_RE.sub(lambda m: m.group(1).strip(), text or "")
    display = SPAN_RE.sub(lambda m: m.group(2).strip(), text or "")
    return re.sub(r"\s+", " ", spoken).strip(), re.sub(r"\s+", " ", display).strip()


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9']+", text.lower()) if len(t) > 2 and t not in IMPACT_STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / max(1, len(a | b))


def pick_clean_impact_word(narration: str, proposed: str = "") -> str:
    """Picks a punchy content word present in the display text, never a stopword."""
    _, display = strip_display_markup(narration)
    tokens = re.findall(r"[A-Za-z0-9%–\-']+", display)
    clean_map = {re.sub(r"[^a-z0-9]", "", tok.lower()): tok for tok in tokens if re.sub(r"[^a-z0-9]", "", tok.lower())}
    prop_clean = re.sub(r"[^a-z0-9]", "", (proposed or "").lower())
    if prop_clean and prop_clean in clean_map and prop_clean not in IMPACT_STOPWORDS:
        return clean_map[prop_clean]

    # Prefer numbers/metrics or the longest meaningful noun/verb near the punch of the sentence
    non_stop = [t for t in tokens if re.sub(r"[^a-z0-9]", "", t.lower()) not in IMPACT_STOPWORDS]
    numeric = [t for t in non_stop if re.search(r"\d", t)]
    if numeric:
        return numeric[-1]
    if non_stop:
        return max(non_stop, key=lambda w: (len(w) >= 5, len(w)))
    return tokens[-1] if tokens else "now"


@dataclass
class LintIssue:
    beat_id: int
    code: str
    message: str
    severity: str = "error"


@dataclass
class LintReport:
    passed: bool
    issues: list[LintIssue] = field(default_factory=list)
    contractions_count: int = 0
    avg_clause_words: float = 0.0
    covered_brief_terms: list[str] = field(default_factory=list)
    missing_brief_terms: list[str] = field(default_factory=list)


def extract_key_brief_terms(brief: str) -> list[str]:
    """Extracts concrete nouns, numbers, and must-include concepts from a user brief."""
    if not brief.strip():
        return []
    candidates = re.findall(r"\b(?:water|sunlight|light|coffee|caffeine|adenosine|cortisol|sleep|alarm|minutes?|hours?|bridge|wind|gravity|brain|eye|heart|sugar|protein)\b", brief.lower())
    # Deduplicate preserving order
    seen: set[str] = set()
    out: list[str] = []
    for c in candidates:
        base = c.rstrip("s") if len(c) > 4 and c.endswith("s") else c
        if base not in seen:
            seen.add(base)
            out.append(base)
    return out[:10]


def lint_script_beats(
    beats: Sequence[dict],
    *,
    brief: str = "",
) -> LintReport:
    """Validates conversational quality, non-repetition, no stage leaks, and brief coverage."""
    issues: list[LintIssue] = []
    prev_tokens: list[set[str]] = []
    clause_lengths: list[int] = []
    contractions = 0

    all_spoken_parts: list[str] = []
    for idx, b in enumerate(beats):
        bid = int(b.get("beat_id", idx + 1))
        raw_nar = str(b.get("narration", "")).strip()
        spoken, display = strip_display_markup(raw_nar)
        all_spoken_parts.append(spoken.lower())
        low = spoken.lower()

        if not spoken:
            issues.append(LintIssue(bid, "EMPTY_LINE", "Narration line is empty."))
            continue

        # 1. Stage-direction leak check
        for pat in STAGE_DIRECTION_PATTERNS:
            if re.search(pat, low):
                issues.append(LintIssue(bid, "STAGE_LEAK", f"Leaked stage direction matching /{pat}/ in: {spoken!r}"))

        # 2. Robotic essay phrasing check
        for pat in ROBOTIC_PHRASE_PATTERNS:
            if re.search(pat, low):
                issues.append(LintIssue(bid, "ROBOTIC_PHRASE", f"Stiff essay phrase /{pat}/ in: {spoken!r}", severity="warning"))

        # 3. Raw digit check inside spoken text (when not wrapped in [[spoken|display]])
        if re.search(r"\b\d+\b", spoken):
            issues.append(LintIssue(bid, "UNSPELLED_DIGIT", f"Digits left in spoken TTS text ({spoken!r}); spell out or use [[spoken|display]].", severity="warning"))

        # 4. Run-on clause check (>18 words without pause punctuation)
        clauses = [c.strip() for c in re.split(r"[,;—\.\?\!]+|\.{3}", spoken) if c.strip()]
        for cl in clauses:
            wc = len(cl.split())
            clause_lengths.append(wc)
            if wc > 18:
                issues.append(LintIssue(bid, "RUN_ON_CLAUSE", f"Clause has {wc} words without breath punctuation: {cl!r}"))

        # 5. Contraction count (conversational signal, accepts ASCII ' and curly ’)
        contractions += len(re.findall(r"\b[a-z]+['’](?:re|t|s|ll|ve|d|m)\b", low))

        # 6. Impact word check (no stopwords)
        impact = str(b.get("impact_word", "")).strip()
        clean_imp = re.sub(r"[^a-z0-9]", "", impact.lower())
        if not clean_imp or clean_imp in IMPACT_STOPWORDS:
            issues.append(LintIssue(bid, "BAD_IMPACT_WORD", f"Impact word '{impact}' is empty or a stopword."))

        # 7. Emotion vs uplifting takeaway check (fixes coffee_crash Beat 6 'sad' bug)
        emo = str(b.get("emotion_end") or b.get("emotion") or "warm").lower()
        if idx == len(beats) - 1 and emo in NEGATIVE_EMOTIONS:
            if any(h in low for h in POSITIVE_TAKEAWAY_HINTS):
                issues.append(LintIssue(bid, "EMOTION_MISMATCH", f"Closing positive tip paired with negative emotion '{emo}'."))

        # 8. Cross-beat repetition check
        toks = _tokenize(spoken)
        if toks and any(_jaccard(toks, p) >= 0.45 for p in prev_tokens):
            issues.append(LintIssue(bid, "REPETITIVE_BEAT", f"Beat {bid} repeats >=45% of an earlier beat."))
        prev_tokens.append(toks)

    # 9. Conversational rhythm check across whole script
    if len(beats) >= 4 and contractions == 0:
        issues.append(LintIssue(0, "NO_CONTRACTIONS", "Script has zero contractions (sounds formal/robotic).", severity="warning"))

    # 10. Brief term coverage check
    key_terms = extract_key_brief_terms(brief)
    full_text = " ".join(all_spoken_parts)
    covered = [t for t in key_terms if t in full_text]
    missing = [t for t in key_terms if t not in full_text]
    if missing:
        issues.append(LintIssue(0, "MISSING_BRIEF_TERMS", f"Brief concepts missing from narration: {missing}", severity="warning"))

    has_error = any(i.severity == "error" for i in issues)
    avg_clause = round(sum(clause_lengths) / max(1, len(clause_lengths)), 2)
    return LintReport(
        passed=not has_error,
        issues=issues,
        contractions_count=contractions,
        avg_clause_words=avg_clause,
        covered_brief_terms=covered,
        missing_brief_terms=missing,
    )


AI_SLOP_OPENER_PATTERNS = (
    r"\bin today'?s fast[- ]paced world\b",
    r"\bever wondered why\b",
    r"\blet'?s dive (?:right )?in\b",
    r"\bdelve into\b",
    r"\bwithout further ado\b",
    r"\bwelcome back to the channel\b",
    r"\bbuckle up\b",
)

BANNED_LEAK_TOKENS = (
    "signal masked",
    "short lift",
    "buildup cleared",
    "steady focus",
)


def lint_v3_spec(spec) -> dict:
    """Validates Kaiga v3 VideoSpecV3 for AI-slop clichés, punctuation bugs, leaks, and scene diversity."""
    errors: list[str] = []
    warnings: list[str] = []

    if len(spec.title.strip()) > 60:
        errors.append(f"Title exceeds 60 chars ({len(spec.title)}): '{spec.title}' risks banner clipping.")

    raw_beats = [
        {
            "beat_id": b.beat_id,
            "narration": b.narration,
            "impact_word": b.impact_word,
            "emotion_end": b.stamp_emotion,
        }
        for b in spec.beats
    ]
    base_rep = lint_script_beats(raw_beats)
    for iss in base_rep.issues:
        if iss.severity == "error":
            errors.append(f"Beat {iss.beat_id} [{iss.code}]: {iss.message}")
        else:
            warnings.append(f"Beat {iss.beat_id} [{iss.code}]: {iss.message}")

    for idx, b in enumerate(spec.beats):
        sp, disp = strip_display_markup(b.narration)
        low_sp = sp.lower()
        # Catch double punctuation bugs observed in v2 SRT outputs (",." / ".,")
        if re.search(r"[,\.]\s*[,\.]", sp.replace("...", "")):
            errors.append(f"Beat {b.beat_id}: Double punctuation glitch in {sp!r}")

        if idx == 0:
            for pat in AI_SLOP_OPENER_PATTERNS:
                if re.search(pat, low_sp):
                    errors.append(f"Beat 1 contains banned AI-slop opener matching /{pat}/.")

        payload_txt = repr(b.payload).lower()
        for banned in BANNED_LEAK_TOKENS:
            if banned in payload_txt or banned in disp.lower():
                errors.append(f"Beat {b.beat_id}: Leaked banned fallback string '{banned}'.")

        if idx > 0 and b.scene_kind == spec.beats[idx - 1].scene_kind and len(spec.beats) >= 3:
            warnings.append(f"Beat {b.beat_id}: Repeats scene_kind '{b.scene_kind}' consecutively.")

        if b.scene_kind == "papercraft_chart" and not b.data_series_id:
            errors.append(f"Beat {b.beat_id}: 'papercraft_chart' requires a grounded data_series_id.")

        if b.scene_kind == "papercraft_stress_test" and not b.sim_id and not spec.simulations:
            errors.append(f"Beat {b.beat_id}: 'papercraft_stress_test' requires a simulation model.")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "beats_count": len(spec.beats),
        "distinct_scene_kinds": sorted({b.scene_kind for b in spec.beats}),
    }
