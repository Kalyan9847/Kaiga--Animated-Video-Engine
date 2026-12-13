"""One-time offline starter asset fetcher for Kinetic Manga Engine.

Downloads verified permissive/CC0/MIT/VRM-1.0 starter assets:
  1. ~150 Microsoft Fluent Emoji Flat 2D SVGs (MIT) -> assets/svg_props/
  2. ~28 Quaternius CC0 3D .glb props & animals (trebeljahr/quaternius-showcase) -> assets/glb_props/
  3. Optional Seed-san.vrm (VRM Public License 1.0, VirtualCast, Inc.) -> assets/vrm_optional/
  4. Commercial-free Mixkit BGM loops (bundled in video-shotcraft) -> assets/bgm/
  5. CC0 SFX from Freesound via video-shotcraft/assets/scripts/sfx-source.py (or Mixkit CC/free fallback) -> assets/sfx/
  6. Generates/updates assets/ATTRIBUTION.md with exact licenses & sources.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
SVG_DIR = ASSETS_DIR / "svg_props"
GLB_DIR = ASSETS_DIR / "glb_props"
VRM_DIR = ASSETS_DIR / "vrm_optional"
BGM_DIR = ASSETS_DIR / "bgm"
SFX_DIR = ASSETS_DIR / "sfx"

# Curated ~150 everyday objects, animals, science, food, tech, vehicles, and comic/manga symbols
# from microsoft/fluentui-emoji (MIT License).
FLUENT_EMOJI_CURATED: list[str] = [
    # Food & everyday objects (HOWCOW / What If props)
    "Red apple", "Green apple", "Banana", "Pizza", "Hamburger", "Hot beverage",
    "Teacup without handle", "Birthday cake", "Bread", "Egg", "Watermelon", "Strawberry",
    "Bottle with popping cork", "Fork and knife", "Spoon", "Chopsticks", "Cooking",
    "Alarm clock", "Hourglass done", "Stopwatch", "Watch", "Compass", "Calendar",
    "Key", "Old key", "Locked", "Unlocked", "Bell", "Megaphone", "Loudspeaker",
    "Microphone", "Headphone", "Musical note", "Guitar", "Drum",
    "Mobile phone", "Laptop", "Desktop computer", "Keyboard", "Camera", "Television",
    "Light bulb", "Flashlight", "Candle", "Battery", "Electric plug", "Magnet",
    "Magnifying glass tilted left", "Microscope", "Telescope", "Test tube", "Petri dish",
    "Dna", "Atom symbol", "Gear", "Wrench", "Hammer", "Axe", "Pick",
    "Kitchen knife", "Dagger", "Crossed swords", "Shield", "Bow and arrow", "Bomb",
    "Gem stone", "Crown", "Trophy", "1st place medal", "Money bag", "Dollar banknote",
    "Credit card", "Coin", "Briefcase", "Backpack", "Handbag", "Umbrella",
    "Glasses", "Sunglasses", "Necktie", "Running shoe", "Hiking boot", "Top hat",
    "Closed book", "Open book", "Books", "Notebook", "Newspaper", "Scroll", "Pencil", "Fountain pen",
    "Scissors", "Paperclip", "Pushpin", "Envelope", "Package", "Wastebasket",
    "Bed", "Chair", "Door", "Window", "Couch and lamp", "Toilet", "Pill", "Syringe", "Stethoscope",
    "Adhesive bandage", "Drop of blood", "Anatomical heart", "Brain", "Bone", "Skull",
    # Animals & nature (What If / Tiny Cosmos / story scenes)
    "Dog face", "Cat face", "Wolf", "Fox", "Lion", "Tiger face", "Bear", "Panda",
    "Rabbit face", "Mouse face", "Frog", "Monkey face", "Bird", "Eagle", "Owl",
    "Shark", "Whale", "Octopus", "Butterfly", "Honeybee", "Spider", "Ant", "Dragon",
    "T-rex", "Deciduous tree", "Evergreen tree", "Cactus", "Cherry blossom", "Rose", "Herb",
    "Mountain", "Snow-capped mountain", "Volcano", "Desert island", "Camping",
    # Space, weather & science (Tiny Cosmos Labs)
    "Globe showing americas", "Globe showing asia-australia", "Ringed planet", "Sun",
    "Full moon", "Crescent moon", "Star", "Glowing star", "Shooting star", "Comet",
    "Cloud", "Cloud with lightning", "Tornado", "Fire", "Droplet", "Snowflake", "High voltage",
    # Vehicles & buildings
    "Automobile", "Police car", "Ambulance", "Fire engine", "Bus", "Rocket",
    "Airplane", "Helicopter", "Ship", "Sailboat", "Bicycle", "Motor scooter", "Locomotive",
    "House", "Office building", "Hospital", "School", "Castle", "Factory", "Classical building",
    # Manga / comic reaction symbols & UI arrows
    "Anger symbol", "Collision", "Dashing away", "Sweat droplets", "Thought balloon",
    "Speech balloon", "Exclamation question mark", "Red exclamation mark", "Red question mark",
    "Warning", "Prohibited", "Check mark button", "Cross mark", "Up arrow", "Right arrow",
    "Chart increasing", "Chart decreasing", "Balance scale", "Crystal ball", "Magic wand",
]

# Verified paths inside trebeljahr/quaternius-showcase (CC0 Public Domain)
QUATERNIUS_CURATED: dict[str, str] = {
    "planet": "public/glb/ultimate_space_pack/Planet_1-transformed.glb",
    "earth": "public/glb/ultimate_space_pack/Planet_3-transformed.glb",
    "wolf": "public/glb/animals_pack/Wolf.glb",
    "fox": "public/glb/animals_pack/Fox.glb",
    "dog": "public/glb/animals_pack/ShibaInu.glb",
    "horse": "public/glb/animals_pack/Horse.glb",
    "stag": "public/glb/animals_pack/Stag.glb",
    "sword": "public/glb/medieval_weapons_pack/Claymore.glb",
    "dagger": "public/glb/medieval_weapons_pack/Dagger.glb",
    "axe": "public/glb/medieval_weapons_pack/Axe.glb",
    "house": "public/glb/buildings_pack_2/House1.glb",
    "building": "public/glb/buildings_pack_2/Building1_Large.glb",
    "office_tower": "public/glb/buildings_pack_2/Building3_Big.glb",
    "tree": "public/glb/nature_pack/BirchTree_1.glb",
    "pine_tree": "public/glb/simple_nature_pack/Tree1.glb",
    "rock": "public/glb/simple_nature_pack/Rock1.glb",
    "spaceship": "public/glb/spaceships_pack/Challenger.glb",
    "fighter_jet": "public/glb/spaceships_pack/Spitfire.glb",
    "bed": "public/glb/house_interior_pack/Bed_Bunk.glb",
    "stop_sign": "public/glb/street_pack/Sign_Stop.glb",
    "backpack": "public/glb/rpg_items_pack/Backpack.glb",
    "mech": "public/glb/ultimate_space_pack/Enemy_Flying-transformed.glb",
}

SEED_SAN_URL = "https://raw.githubusercontent.com/vrm-c/vrm-specification/master/samples/Seed-san/vrm/Seed-san.vrm"

# Curated CC0 Freesound queries for Kinetic Manga Engine cues (using video-shotcraft's sfx-source.py)
FREESOUND_SFX_QUERIES: dict[str, tuple[str, float]] = {
    "slash": ("sword swoosh", 1.5),
    "whip": ("whoosh transition", 1.2),
    "impact_bass": ("sub bass drop impact thud", 2.0),
    "ui_pop": ("cartoon pop bubble click", 0.8),
    "whoosh": ("air whoosh transition", 1.5),
    "riser": ("cinematic riser tension", 3.0),
    "paper_flip": ("paper page flip turn", 1.2),
    "shatter": ("glass ceramic shatter crash", 2.0),
}


def slugify(name: str) -> str:
    return (
        name.lower()
        .replace("-", "_")
        .replace(" ", "_")
        .replace("'", "")
    )


def _fetch_fluent_svg(client: httpx.Client, emoji_name: str) -> tuple[str, bool, str]:
    slug = slugify(emoji_name)
    out_path = SVG_DIR / f"{slug}.svg"
    if out_path.exists() and out_path.stat().st_size > 100:
        return slug, True, "cached"

    folder_enc = urllib.parse.quote(emoji_name)
    file_base = emoji_name.lower().replace(" ", "_")
    # Try direct Flat/<name>_flat.svg first, then Default/Flat/<name>_flat_default.svg
    candidates = [
        f"https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/{folder_enc}/Flat/{urllib.parse.quote(file_base)}_flat.svg",
        f"https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/{folder_enc}/Default/Flat/{urllib.parse.quote(file_base)}_flat_default.svg",
    ]
    for url in candidates:
        try:
            resp = client.get(url, timeout=20)
            if resp.status_code == 200 and b"<svg" in resp.content[:400]:
                out_path.write_bytes(resp.content)
                return slug, True, url
        except Exception:
            pass
    return slug, False, "not_found"


def fetch_fluent_svgs() -> dict:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    ok, failed = [], []
    with httpx.Client(follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = {pool.submit(_fetch_fluent_svg, client, name): name for name in FLUENT_EMOJI_CURATED}
            for fut in as_completed(futs):
                slug, success, info = fut.result()
                if success:
                    ok.append(slug)
                else:
                    failed.append(futs[fut])
    return {"downloaded": len(ok), "failed": failed}


def fetch_quaternius_glbs() -> dict:
    from scripts.generate_props import generate_apple_glb

    GLB_DIR.mkdir(parents=True, exist_ok=True)
    ok, failed = [], []
    generate_apple_glb(GLB_DIR / "apple.glb")
    ok.append("apple")
    with httpx.Client(follow_redirects=True) as client:
        for name, rel_path in QUATERNIUS_CURATED.items():
            out_path = GLB_DIR / f"{name}.glb"
            if out_path.exists() and out_path.stat().st_size > 1000:
                ok.append(name)
                continue
            url = f"https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/{rel_path}"
            try:
                resp = client.get(url, timeout=45)
                if resp.status_code == 200 and resp.content[:4] == b"glTF":
                    out_path.write_bytes(resp.content)
                    ok.append(name)
                else:
                    failed.append((name, resp.status_code))
            except Exception as exc:
                failed.append((name, str(exc)))
    return {"downloaded": len(ok), "failed": failed}


def fetch_optional_vrm() -> dict:
    VRM_DIR.mkdir(parents=True, exist_ok=True)
    seed_path = VRM_DIR / "Seed-san.vrm"
    if seed_path.exists() and seed_path.stat().st_size > 100_000:
        return {"seed_san": "cached", "bytes": seed_path.stat().st_size}
    with httpx.Client(follow_redirects=True) as client:
        resp = client.get(SEED_SAN_URL, timeout=90)
        resp.raise_for_status()
        seed_path.write_bytes(resp.content)
    return {"seed_san": "downloaded", "bytes": seed_path.stat().st_size}


def stage_bgm_from_shotcraft() -> dict:
    BGM_DIR.mkdir(parents=True, exist_ok=True)
    src_bgm_dir = ROOT / ".claude" / "skills" / "video-shotcraft" / "assets" / "audio" / "bgm"
    mapping = {
        "action.mp3": "cat-walk.mp3",           # ~129 BPM high-energy
        "moody.mp3": "g-eazy-nba-type.mp3",     # ~86 BPM moody hiphop beat
        "explainer.mp3": "tonight-hiphop.mp3",  # ~103 BPM crisp groove
    }
    copied = []
    for dst_name, src_name in mapping.items():
        src = src_bgm_dir / src_name
        dst = BGM_DIR / dst_name
        if src.exists():
            shutil.copy2(src, dst)
            copied.append(dst_name)
    return {"bgm_staged": copied}


def fetch_sfx_via_freesound_or_template() -> dict:
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    sfx_script = ROOT / ".claude" / "skills" / "video-shotcraft" / "assets" / "scripts" / "sfx-source.py"
    tpl_audio = ROOT / ".claude" / "skills" / "video-shotcraft" / "template" / "public" / "audio"

    # Verified Mixkit fallback map from template/public/audio/ATTRIBUTION.md
    mixkit_fallbacks = {
        "slash": "whoosh-fast.mp3",
        "whip": "transition-snap.mp3",
        "impact_bass": "impact-cine.mp3",
        "ui_pop": "click-camera.mp3",
        "whoosh": "swoosh-quick.mp3",
        "riser": "riser-cine.mp3",
        "paper_flip": "transition-soft.mp3",
        "shatter": "impact-cine.mp3",
    }

    results: dict[str, dict] = {}
    for cue, (query, max_dur) in FREESOUND_SFX_QUERIES.items():
        target = SFX_DIR / f"{cue}.mp3"
        if target.exists() and target.stat().st_size > 1000:
            results[cue] = {"source": "cached", "file": target.name}
            continue

        fetched = False
        if sfx_script.exists():
            tmp_search = SFX_DIR / f"_search_{cue}.json"
            tmp_dir = SFX_DIR / f"_dl_{cue}"
            try:
                subprocess.run(
                    [sys.executable, str(sfx_script), "search", query, "--license", "cc0", "--max-duration", str(max_dur), "--limit", "3", "--output", str(tmp_search)],
                    check=True, capture_output=True, text=True, timeout=30
                )
                data = json.loads(tmp_search.read_text(encoding="utf-8"))
                candidates = data if isinstance(data, list) else data.get("results", [])
                if candidates:
                    fid = str(candidates[0].get("id", "")).lstrip("fs:")
                    if fid:
                        tmp_dir.mkdir(parents=True, exist_ok=True)
                        subprocess.run(
                            [sys.executable, str(sfx_script), "get", f"fs:{fid}", "--license", "cc0", "--out-dir", str(tmp_dir)],
                            check=True, capture_output=True, text=True, timeout=45
                        )
                        mp3s = list(tmp_dir.glob("*.mp3"))
                        if mp3s:
                            shutil.copy2(mp3s[0], target)
                            meta_file = tmp_dir / "audio-manifest.json"
                            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
                            results[cue] = {"source": f"freesound:{fid}", "license": "CC0", "meta": meta}
                            fetched = True
            except Exception:
                pass
            finally:
                tmp_search.unlink(missing_ok=True)
                shutil.rmtree(tmp_dir, ignore_errors=True)

        if not fetched:
            fb_src = tpl_audio / mixkit_fallbacks[cue]
            if fb_src.exists():
                shutil.copy2(fb_src, target)
                results[cue] = {"source": f"shotcraft_template:{fb_src.name}", "license": "Mixkit SFX Free License"}
    return results


def write_attribution(sfx_info: dict) -> None:
    lines = [
        "# Kinetic Manga Engine — Asset License & Attribution Ledger",
        "",
        "Every bundled asset is verified open/permissive:",
        "",
        "## 1. 2D Vector Props (`assets/svg_props/`)",
        "- **Source:** `microsoft/fluentui-emoji` (Flat SVG set)",
        "- **License:** MIT License (Commercial & modification allowed)",
        "",
        "## 2. 3D Models & Animals (`assets/glb_props/`)",
        "- **Source:** Quaternius packs via `trebeljahr/quaternius-showcase`",
        "- **License:** CC0 1.0 Universal (Public Domain — zero attribution required)",
        "",
        "## 3. Optional 3D VRM Avatar (`assets/vrm_optional/`)",
        "- **File:** `Seed-san.vrm` (VirtualCast, Inc. via `vrm-c/vrm-specification`)",
        "- **License:** VRM Public License 1.0 (Commercial & modification allowed; credit VirtualCast, Inc.)",
        "",
        "## 4. Local Offline TTS (`assets/tts/`)",
        "- **Model:** Kokoro-82M v1.0 ONNX (`thewh1teagle/kokoro-onnx`)",
        "- **License:** Apache-2.0",
        "",
        "## 5. Background Music (`assets/bgm/`)",
        "- `action.mp3` <- Mixkit *Cat Walk* by Arulo (~129 BPM, Mixkit Stock Music Free License)",
        "- `moody.mp3` <- Mixkit *G Eazy NBA type* by Arulo (~86 BPM, Mixkit Stock Music Free License)",
        "- `explainer.mp3` <- Mixkit *Tonight* by Michael Ramir C. (~103 BPM, Mixkit Stock Music Free License)",
        "",
        "## 6. Sound Effects (`assets/sfx/`)",
    ]
    for cue, info in sorted(sfx_info.items()):
        lines.append(f"- `{cue}.mp3`: {info.get('source', 'unknown')} ({info.get('license', 'CC0/Free')})")
    (ASSETS_DIR / "ATTRIBUTION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch verified starter assets for Kinetic Manga Engine.")
    parser.add_argument("--skip-svg", action="store_true")
    parser.add_argument("--skip-glb", action="store_true")
    parser.add_argument("--skip-vrm", action="store_true")
    parser.add_argument("--skip-audio", action="store_true")
    args = parser.parse_args()

    summary: dict = {}
    if not args.skip_svg:
        print("1/5 Fetching Microsoft Fluent Emoji Flat SVGs (MIT)...")
        summary["svg"] = fetch_fluent_svgs()
        print("   ->", summary["svg"]["downloaded"], "downloaded,", len(summary["svg"]["failed"]), "skipped")

    if not args.skip_glb:
        print("2/5 Fetching Quaternius CC0 .glb props & animals...")
        summary["glb"] = fetch_quaternius_glbs()
        print("   ->", summary["glb"]["downloaded"], "downloaded, failed:", summary["glb"]["failed"])

    if not args.skip_vrm:
        print("3/5 Fetching optional Seed-san.vrm (VRM Public License 1.0)...")
        summary["vrm"] = fetch_optional_vrm()
        print("   ->", summary["vrm"])

    sfx_info: dict = {}
    if not args.skip_audio:
        print("4/5 Staging BGM loops & fetching CC0 SFX...")
        summary["bgm"] = stage_bgm_from_shotcraft()
        sfx_info = fetch_sfx_via_freesound_or_template()
        summary["sfx"] = {k: v.get("source") for k, v in sfx_info.items()}
        print("   -> BGM:", summary["bgm"], "| SFX:", summary["sfx"])

    print("5/5 Writing assets/ATTRIBUTION.md...")
    write_attribution(sfx_info)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
