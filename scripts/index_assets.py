"""Scans assets/ and generates a validated assets/catalog.json index."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

SEMANTIC_SYNONYMS: dict[str, list[str]] = {
    "red_apple": ["apple", "fruit", "food"],
    "green_apple": ["apple", "fruit", "green"],
    "apple": ["fruit", "food", "red_apple"],
    "wolf": ["beast", "predator", "animal", "pack"],
    "fox": ["animal", "cunning", "wildlife"],
    "dog": ["shiba", "puppy", "pet", "animal"],
    "sword": ["blade", "katana", "weapon", "slash"],
    "crossed_swords": ["sword", "blade", "duel", "battle", "weapon"],
    "dagger": ["knife", "blade", "dagger", "weapon"],
    "kitchen_knife": ["knife", "blade", "cut", "slice"],
    "fighter_jet": ["jet", "plane", "aircraft", "airplane"],
    "spaceship": ["spaceship", "spacecraft", "ufo", "scifi"],
    "rocket": ["rocket", "spaceship", "launch", "space", "orbit"],
    "globe_showing_americas": ["earth", "planet", "globe"],
    "globe_showing_asia_australia": ["earth", "planet", "globe"],
    "ringed_planet": ["saturn", "planet", "cosmos", "space", "universe"],
    "earth": ["earth", "planet", "globe"],
    "planet": ["planet", "cosmos", "space", "universe"],
    "office_building": ["skyscraper", "city", "building", "work", "office"],
    "office_tower": ["building", "skyscraper", "tower", "city"],
    "building": ["building", "skyscraper", "city", "street"],
    "classical_building": ["museum", "bank", "court", "temple", "monument"],
    "automobile": ["car", "vehicle", "traffic", "drive", "brakes"],
    "police_car": ["police", "siren", "cop", "chase"],
    "mobile_phone": ["phone", "smartphone", "screen", "call", "text"],
    "laptop": ["computer", "pc", "coding", "work", "desk"],
    "alarm_clock": ["clock", "time", "alarm", "tick", "morning"],
    "hourglass_done": ["time", "hourglass", "countdown", "seconds", "freeze", "pause"],
    "stopwatch": ["timer", "stopwatch", "seconds", "countdown", "speed"],
    "watch": ["wristwatch", "timepiece", "tick"],
    "high_voltage": ["lightning", "electric", "energy", "shock", "power", "bolt"],
    "brain": ["mind", "thoughts", "thought", "idea", "memory", "memories", "iq"],
    "dollar_banknote": ["money", "cash", "dollar", "salary", "wealth", "bill"],
    "money_bag": ["money", "rich", "wealth", "profit", "fortune"],
    "anatomical_heart": ["heart", "pulse", "heartbeat", "chest", "blood", "alive"],
    "drum": ["drum", "rhythm", "beat", "pound", "thump"],
    "butterfly": ["butterfly", "wings", "flutter", "insect"],
    "cherry_blossom": ["flower", "petals", "blossom", "bloom", "spring"],
    "rose": ["flower", "rose", "petals", "bloom"],
    "megaphone": ["scream", "shout", "voice", "echo", "sound", "loud"],
    "loudspeaker": ["sound", "speaker", "echo", "voice", "broadcast"],
    "speech_balloon": ["whisper", "words", "speak", "talk", "voice"],
    "thought_balloon": ["thought", "thoughts", "mind", "imagine", "dream"],
    "dashing_away": ["wind", "breath", "air", "rush", "gust", "speed", "dash"],
    "tornado": ["tornado", "cyclone", "whirlwind", "storm", "vortex"],
    "snowflake": ["freeze", "frozen", "ice", "cold", "frost"],
    "fire": ["fire", "flame", "burn", "heat", "blaze"],
    "sun": ["sun", "light", "day", "bright", "warm", "glow"],
    "full_moon": ["moon", "night", "dark", "lunar"],
    "glowing_star": ["star", "spark", "shine", "magic", "universe"],
    "skull": ["death", "dead", "danger", "skull", "skeleton", "fatal"],
    "bomb": ["explosion", "explode", "blast", "bomb", "boom"],
    "collision": ["crash", "impact", "smash", "hit", "boom", "bang"],
    "glasses": ["eyes", "vision", "see", "sight", "glasses"],
    "camera": ["photo", "snapshot", "capture", "freeze", "lens"],
    "locked": ["lock", "locked", "trapped", "stuck", "frozen"],
    "key": ["key", "unlock", "secret", "door"],
    "ship": ["ship", "boat", "ocean", "sea", "sail", "harbor"],
    "sailboat": ["boat", "sail", "sea", "ocean"],
    "helicopter": ["helicopter", "chopper", "rotor", "sky"],
    "airplane": ["airplane", "plane", "flight", "fly", "sky", "aerodynamic", "airflow", "streamline"],
    "gear": ["gear", "steel", "cable", "cables", "engineering", "mechanics", "stress", "structure", "metal"],
    "hot_beverage": ["coffee", "caffeine", "espresso", "cup", "mug", "drink", "tea"],
    "teacup_without_handle": ["tea", "cup", "drink", "warm"],
    "droplet": ["water", "hydrate", "hydration", "rain", "liquid", "sweat", "drink"],
    "battery": ["energy", "charge", "crash", "drain", "power", "slump", "tired"],
    "pill": ["medicine", "chemical", "molecule", "receptor", "sleep", "supplement"],
    "sleeping_face": ["sleep", "tired", "nap", "groggy", "slump"],
    "stethoscope": ["health", "body", "doctor", "medical", "pulse"],
    "light_bulb": ["idea", "insight", "think", "smart", "solution", "trick"],
    "chart_increasing": ["growth", "spike", "boost", "increase", "rise", "up"],
    "chart_decreasing": ["crash", "drop", "slump", "decline", "fall", "down"],
    "check_mark_button": ["fix", "done", "correct", "check", "yes", "solution"],
    "warning": ["alert", "danger", "mistake", "warning", "caution"],
    "bed": ["sleep", "bed", "wake", "wakeup", "night", "rest"],
    "crescent_moon": ["night", "sleep", "dream", "dark", "evening"],
    "bridge": ["bridge", "arch", "span", "engineering", "structure"],
    "rock": ["rock", "stone", "boulder", "heavy", "weight", "concrete", "rigid"],
}

_TAG_STOP = {"with", "without", "of", "the", "a", "an", "and", "or", "at", "on", "in", "by", "from", "to", "for", "no"}


def _tags_for_stem(stem: str) -> list[str]:
    clean = stem.lower().replace("-", "_")
    tokens = [t for t in clean.split("_") if t and t not in _TAG_STOP]
    tags = set([clean, *tokens])
    for syn in SEMANTIC_SYNONYMS.get(clean, []):
        tags.add(syn)
    return sorted(tags)


def build_catalog() -> dict:
    catalog: dict = {
        "version": "1.0",
        "svg_props": [],
        "glb_props": [],
        "vrm_optional": [],
        "bgm": [],
        "sfx": [],
        "tts_models": [],
    }

    svg_dir = ASSETS_DIR / "svg_props"
    if svg_dir.exists():
        for p in sorted(svg_dir.glob("*.svg")):
            catalog["svg_props"].append({
                "id": f"svg:{p.stem}",
                "name": p.stem,
                "path": p.relative_to(ROOT).as_posix(),
                "tags": _tags_for_stem(p.stem),
                "bytes": p.stat().st_size,
            })

    glb_dir = ASSETS_DIR / "glb_props"
    if glb_dir.exists():
        for p in sorted(glb_dir.glob("*.glb")):
            catalog["glb_props"].append({
                "id": f"glb:{p.stem}",
                "name": p.stem,
                "path": p.relative_to(ROOT).as_posix(),
                "tags": _tags_for_stem(p.stem),
                "default_scale": 1.0,
                "bytes": p.stat().st_size,
            })

    vrm_dir = ASSETS_DIR / "vrm_optional"
    if vrm_dir.exists():
        for p in sorted(vrm_dir.glob("*.vrm")):
            catalog["vrm_optional"].append({
                "id": f"vrm:{p.stem}",
                "name": p.stem,
                "path": p.relative_to(ROOT).as_posix(),
                "bytes": p.stat().st_size,
            })

    bgm_dir = ASSETS_DIR / "bgm"
    if bgm_dir.exists():
        for p in sorted(list(bgm_dir.glob("*.mp3")) + list(bgm_dir.glob("*.wav"))):
            catalog["bgm"].append({
                "id": p.stem,
                "path": p.relative_to(ROOT).as_posix(),
                "bytes": p.stat().st_size,
            })

    sfx_dir = ASSETS_DIR / "sfx"
    if sfx_dir.exists():
        for p in sorted(list(sfx_dir.glob("*.mp3")) + list(sfx_dir.glob("*.wav"))):
            catalog["sfx"].append({
                "id": p.stem,
                "path": p.relative_to(ROOT).as_posix(),
                "bytes": p.stat().st_size,
            })

    tts_dir = ASSETS_DIR / "tts"
    if tts_dir.exists():
        for p in sorted(tts_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in (".onnx", ".bin", ".safetensors", ".pt"):
                catalog["tts_models"].append({
                    "name": p.name,
                    "path": p.relative_to(ROOT).as_posix(),
                    "bytes": p.stat().st_size,
                })

    # Verify zero broken paths
    for section in ("svg_props", "glb_props", "vrm_optional", "bgm", "sfx", "tts_models"):
        for item in catalog[section]:
            full = ROOT / item["path"]
            if not full.exists() or full.stat().st_size == 0:
                raise FileNotFoundError(f"Broken asset in catalog: {full}")

    out_path = ASSETS_DIR / "catalog.json"
    out_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")

    # Mirror lightweight visual assets into studio/public/ (excluding 350MB TTS models & BGM)
    studio_public = ROOT / "studio" / "public"
    if studio_public.parent.exists():
        import shutil
        studio_public.mkdir(parents=True, exist_ok=True)
        for sub in ("svg_props", "glb_props", "vrm_optional"):
            src_sub = ASSETS_DIR / sub
            dst_sub = studio_public / sub
            if src_sub.exists():
                dst_sub.mkdir(parents=True, exist_ok=True)
                for f in src_sub.iterdir():
                    if f.is_file():
                        target = dst_sub / f.name
                        if not target.exists() or target.stat().st_size != f.stat().st_size:
                            shutil.copy2(f, target)

        draco_src = ROOT / "studio" / "node_modules" / "three" / "examples" / "jsm" / "libs" / "draco" / "gltf"
        draco_dst = studio_public / "draco"
        if draco_src.exists():
            draco_dst.mkdir(parents=True, exist_ok=True)
            for fname in ("draco_decoder.js", "draco_decoder.wasm", "draco_wasm_wrapper.js"):
                f = draco_src / fname
                if f.is_file():
                    target = draco_dst / fname
                    if not target.exists() or target.stat().st_size != f.stat().st_size:
                        shutil.copy2(f, target)

    return catalog


if __name__ == "__main__":
    cat = build_catalog()
    print(
        "Indexed assets/catalog.json ->",
        {k: len(cat[k]) for k in ("svg_props", "glb_props", "vrm_optional", "bgm", "sfx", "tts_models")},
    )
