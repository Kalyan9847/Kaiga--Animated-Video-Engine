from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG_PATH = ROOT / "assets" / "catalog.json"

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "under",
    "your", "you", "they", "their", "them", "what", "when", "where", "which", "while",
    "then", "than", "just", "only", "very", "like", "have", "has", "had", "will",
    "would", "could", "should", "been", "being", "were", "was", "are", "not", "but",
    "all", "any", "every", "each", "some", "more", "most", "much", "many", "even",
    "still", "never", "back", "down", "out", "off", "now", "here", "there", "around",
    "through", "across", "about", "after", "before", "until", "suddenly", "instantly",
    "inside", "outside", "almost", "everything", "nothing", "something", "seconds",
    "without", "within", "against", "between", "during", "handle", "creating", "causing",
    "turning", "making", "allowing", "looks", "solid", "smooth", "smoothly", "instead",
}


CONCEPT_GROUPS: dict[str, str] = {
    "earth": "planet_earth",
    "globe_showing_americas": "planet_earth",
    "globe_showing_asia_australia": "planet_earth",
    "planet": "planet_earth",
    "apple": "apple",
    "red_apple": "apple",
    "green_apple": "apple",
    "cherry_blossom": "flower",
    "rose": "flower",
    "office_building": "city_building",
    "office_tower": "city_building",
    "building": "city_building",
    "ship": "boat",
    "sailboat": "boat",
    "dollar_banknote": "money",
    "money_bag": "money",
    "sword": "blade",
    "crossed_swords": "blade",
    "dagger": "blade",
    "kitchen_knife": "blade",
}


def _concept_group(path: str) -> str:
    stem = Path(path).stem.lower()
    return CONCEPT_GROUPS.get(stem, stem)


def _tokenize(text: str) -> list[str]:
    clean = re.sub(r"[^a-z0-9\s]", " ", (text or "").lower().replace("_", " ").replace("-", " "))
    out: list[str] = []
    for tok in clean.split():
        if len(tok) < 3 or tok in STOPWORDS:
            continue
        out.append(tok)
        # Simple singular normalization for plural nouns (apples -> apple, butterflies -> butterfly, boxes -> box)
        if len(tok) > 4 and tok.endswith("ies"):
            out.append(tok[:-3] + "y")
        elif len(tok) > 4 and tok.endswith(("ches", "shes", "xes", "zes", "ses")):
            out.append(tok[:-2])
        elif len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
            out.append(tok[:-1])
    return out


class AssetMatcher:
    """Semantically matches LLM prop queries and narration words to verified assets/catalog.json paths."""

    def __init__(self, catalog_path: Path = DEFAULT_CATALOG_PATH):
        self.catalog_path = catalog_path
        self.catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.svg_items: list[dict] = self.catalog.get("svg_props", [])
        self.glb_items: list[dict] = self.catalog.get("glb_props", [])
        self.bgm_items: dict[str, str] = {b["id"]: b["path"] for b in self.catalog.get("bgm", [])}
        self.sfx_items: dict[str, str] = {s["id"]: s["path"] for s in self.catalog.get("sfx", [])}

        self._all_entries: list[tuple[dict, Literal["svg", "glb"], str, set[str]]] = []
        for item in self.glb_items:
            path = self._to_studio_path(item["path"])
            tags = {t.lower() for t in item.get("tags", [])} | {item["name"].lower()}
            self._all_entries.append((item, "glb", path, tags))
        for item in self.svg_items:
            path = self._to_studio_path(item["path"])
            tags = {t.lower() for t in item.get("tags", [])} | {item["name"].lower()}
            self._all_entries.append((item, "svg", path, tags))

    def _to_studio_path(self, repo_rel_path: str) -> str:
        return repo_rel_path.removeprefix("assets/")

    def _score_entry(
        self,
        q_slug: str,
        q_tokens: list[str],
        item: dict,
        kind: Literal["svg", "glb"],
        tags: set[str],
        prefer_kind: Literal["svg", "glb", "auto"],
    ) -> float:
        name = item["name"].lower()
        score = 0.0

        # 1. Exact stem or full phrase tag match
        if q_slug == name:
            score = 100.0
        elif q_slug in tags:
            score = 95.0
        else:
            # 2. Exact whole-token tag match (never substring-matching "ship" inside "spaceship")
            exact_hits = [tok for tok in q_tokens if tok in tags or tok == name]
            if exact_hits:
                longest = max(len(t) for t in exact_hits)
                score = 86.0 + min(8.0, len(exact_hits) * 2.5 + (longest >= 5) * 1.5)
            else:
                # 3. Near-exact spelling variants only (e.g. "butterflies" vs "butterfly").
                # Short words never fuzzy-match: "hair"->"chair" and "clock"->"rock" were real bugs.
                best_fuzz = 0.0
                for tok in q_tokens:
                    if len(tok) < 6:
                        continue
                    for tag in tags:
                        if len(tag) < 6:
                            continue
                        r = float(fuzz.ratio(tok, tag))
                        if r >= 90.0 and r > best_fuzz:
                            best_fuzz = r
                if best_fuzz >= 90.0:
                    score = 72.0 + (best_fuzz - 90.0) * 0.8

        if score > 0.0 and prefer_kind == kind:
            score += 6.0
        return score

    def _rank_candidates(
        self,
        query: str,
        prefer_kind: Literal["svg", "glb", "auto"],
        used_paths: set[str] | None,
        allow_fuzzy: bool = True,
    ) -> list[tuple[float, str, Literal["svg", "glb"]]]:
        q_clean = re.sub(r"[^a-z0-9\s]", " ", (query or "").strip().lower().replace("_", " ").replace("-", " "))
        q_slug = "_".join(q_clean.split())
        q_tokens = _tokenize(q_clean)
        if not q_slug:
            return []

        used = used_paths or set()
        used_groups = {_concept_group(p) for p in used}
        ranked: list[tuple[float, str, Literal["svg", "glb"]]] = []
        min_threshold = 72.0 if allow_fuzzy else 86.0
        for item, kind, path, tags in self._all_entries:
            if path in used or _concept_group(path) in used_groups:
                continue
            sc = self._score_entry(q_slug, q_tokens, item, kind, tags, prefer_kind)
            if sc >= min_threshold:
                ranked.append((sc, path, kind))
        ranked.sort(key=lambda x: (-x[0], x[1]))
        return ranked

    def resolve_prop(
        self,
        query: str,
        prefer_kind: Literal["svg", "glb", "auto"] = "auto",
        *,
        narration: str = "",
        used_paths: set[str] | None = None,
    ) -> tuple[str, Literal["svg", "glb", "none"]]:
        q = (query or "").strip().lower()
        if not q or q in ("none", "null", "empty", "no prop"):
            return "", "none"

        # 1. Match explicit LLM prop_query with strict semantic threshold
        ranked = self._rank_candidates(q, prefer_kind, used_paths, allow_fuzzy=True)
        if ranked:
            _, path, kind = ranked[0]
            return path, kind

        # 2. If LLM query missed or was already used, scan concrete nouns from the actual narration
        if narration:
            nar_ranked = self._rank_candidates(narration, prefer_kind, used_paths, allow_fuzzy=False)
            if nar_ranked:
                _, path, kind = nar_ranked[0]
                return path, kind

        # 3. No relevant unused prop found -> cleanly render character & typography without random sticker
        return "", "none"

    def resolve_objects(
        self,
        objects: list[str],
        *,
        prefer_kind: Literal["svg", "glb", "auto"] = "auto",
        used_paths: set[str] | None = None,
        evidence_text: str = "",
    ) -> tuple[str, Literal["svg", "glb", "none"], str]:
        """Resolves the beat's declared literal objects to a catalog asset.

        Returns (path, kind, matched_object). An object is only accepted if one of its words also appears in
        `evidence_text` (the beat's narration / key point / visual intent), so a prop can never be unrelated to
        what is being said. Objects with no catalog asset return ("", "none", "") and are reported by the planner.
        """
        evidence = set(_tokenize(evidence_text))
        for raw_obj in objects:
            obj = raw_obj.strip("[]()\"' ")
            obj_tokens = set(_tokenize(obj))
            if not obj_tokens or (evidence and not (obj_tokens & evidence)):
                continue
            path, kind = self.resolve_prop(obj, prefer_kind=prefer_kind, used_paths=used_paths)
            if kind != "none":
                return path, kind, obj
        return "", "none", ""

    def suggest_candidates(self, text: str, limit: int = 36) -> list[str]:
        """Returns real catalog prop names semantically relevant to the script text."""
        tokens = _tokenize(text)
        scored: dict[str, float] = {}
        for item, _, _, tags in self._all_entries:
            display = item["name"].replace("_", " ")
            hits = sum(1 for tok in tokens if tok in tags)
            if hits > 0:
                scored[display] = max(scored.get(display, 0.0), float(hits))
        ordered = [name for name, _ in sorted(scored.items(), key=lambda kv: (-kv[1], kv[0]))]
        return ordered[:limit]

    def resolve_bgm(self, mood: str) -> str:
        legacy_alias = {
            "action": "kinetic_action",
            "moody": "story_mystery",
            "explainer": "curious_pluck",
        }
        key = legacy_alias.get(mood, mood)
        return self.bgm_items.get(key) or self.bgm_items.get(mood) or next(iter(self.bgm_items.values()), "")

    def resolve_sfx(self, cue: str) -> str:
        if not cue or cue == "none":
            return ""
        return self.sfx_items.get(cue, "")

    def resolve_staged_props(
        self,
        props: list,
        *,
        evidence_text: str = "",
        used_paths: set[str] | None = None,
    ) -> list:
        """Resolves up to 4 StagedProps per beat using semantic tags + reusable_anchor allowance."""
        used = used_paths if used_paths is not None else set()
        ev_tokens = set(_tokenize(evidence_text))
        resolved_out = []

        for p in props:
            q = (getattr(p, "query", "") or "").strip()
            if not q or q.lower() in ("none", "null"):
                continue
            reusable = bool(getattr(p, "reusable_anchor", False))
            # Reusable anchors bypass global deduplication so core story props can recur
            effective_used = set() if reusable else used

            # Strict query match (avoid blind whole-sentence fallback that mis-maps abstract words)
            ranked = self._rank_candidates(q, "auto", effective_used, allow_fuzzy=True)
            chosen_path, chosen_kind = ("", "none")
            if ranked:
                _, chosen_path, chosen_kind = ranked[0]

            if chosen_kind != "none" and chosen_path:
                if not reusable:
                    used.add(chosen_path)
                resolved_out.append(
                    p.model_copy(
                        update={
                            "resolved_path": chosen_path,
                            "kind": chosen_kind,
                        }
                    )
                )
        return resolved_out
