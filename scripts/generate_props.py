"""Zero-Blender procedural CC0 GLB prop generator for hero contrast props."""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path
import numpy as np


def _normalize_rows(v: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(v, axis=1, keepdims=True)
    norms = np.where(norms < 1e-8, 1.0, norms)
    return (v / norms).astype(np.float32)


def _lathe_apple_body(n_lat: int = 36, n_lon: int = 44) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sculpted glossy red apple body with top stem dimple and 5-lobe base silhouette."""
    verts: list[list[float]] = []
    normals: list[list[float]] = []
    uvs = np.linspace(0.0, math.pi, n_lat)
    thetas = np.linspace(0.0, 2.0 * math.pi, n_lon, endpoint=False)

    for u in uvs:
        sin_u = math.sin(u)
        cos_u = math.cos(u)
        for th in thetas:
            lobe = 1.0 + 0.045 * math.cos(5.0 * th) * (sin_u ** 1.4)
            # Apple taper: wider shoulders near top, narrower bottom
            shoulder = 1.0 + 0.18 * math.sin(u * 0.9 - 0.15)
            r = 0.46 * sin_u * lobe * shoulder
            # Top & bottom dimples
            dimple_top = -0.14 * math.exp(-((u / 0.45) ** 2))
            dimple_bot = 0.08 * math.exp(-(((math.pi - u) / 0.40) ** 2))
            y = 0.42 * cos_u + dimple_top + dimple_bot
            x = r * math.cos(th)
            z = r * math.sin(th)
            verts.append([x, y, z])
            # Approximate smooth outward normal (computed properly below via face accumulation)
            normals.append([math.cos(th) * sin_u, cos_u, math.sin(th) * sin_u])

    pos = np.array(verts, dtype=np.float32)
    indices: list[int] = []
    for i in range(n_lat - 1):
        for j in range(n_lon):
            jn = (j + 1) % n_lon
            a = i * n_lon + j
            b = (i + 1) * n_lon + j
            c = (i + 1) * n_lon + jn
            d = i * n_lon + jn
            indices.extend([a, b, d, d, b, c])

    idx_arr = np.array(indices, dtype=np.uint16)
    acc = np.zeros_like(pos)
    tris = pos[idx_arr.reshape(-1, 3)]
    fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    for k, tri in enumerate(idx_arr.reshape(-1, 3)):
        acc[tri[0]] += fn[k]
        acc[tri[1]] += fn[k]
        acc[tri[2]] += fn[k]
    return pos, _normalize_rows(acc), idx_arr


def _stem_mesh(n_seg: int = 12, n_rad: int = 12) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Curved woody apple stem rising out of the top dimple."""
    verts: list[list[float]] = []
    for i in range(n_seg + 1):
        t = i / n_seg
        cy = 0.27 + 0.25 * t
        cx = 0.055 * (t ** 1.6)
        r = 0.026 * (1.0 - 0.15 * t + 0.35 * (t ** 3))
        for j in range(n_rad):
            th = (j / n_rad) * 2.0 * math.pi
            verts.append([cx + r * math.cos(th), cy, r * math.sin(th)])
    pos = np.array(verts, dtype=np.float32)
    indices: list[int] = []
    for i in range(n_seg):
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            a = i * n_rad + j
            b = (i + 1) * n_rad + j
            c = (i + 1) * n_rad + jn
            d = i * n_rad + jn
            indices.extend([a, d, b, d, c, b])
    idx_arr = np.array(indices, dtype=np.uint16)
    acc = np.zeros_like(pos)
    tris = pos[idx_arr.reshape(-1, 3)]
    fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    for k, tri in enumerate(idx_arr.reshape(-1, 3)):
        acc[tri[0]] += fn[k]
        acc[tri[1]] += fn[k]
        acc[tri[2]] += fn[k]
    return pos, _normalize_rows(acc), idx_arr


def _leaf_mesh(n_u: int = 14, n_v: int = 8) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Curved leaf attached cleanly beside the stem."""
    verts: list[list[float]] = []
    for i in range(n_u + 1):
        u = i / n_u
        width = 0.13 * math.sin(math.pi * (u ** 0.78))
        arc_y = 0.42 + 0.16 * math.sin(u * 2.1) - 0.05 * u
        reach_x = 0.04 + 0.32 * u
        for j in range(n_v + 1):
            v = (j / n_v) * 2.0 - 1.0  # -1..1
            z = v * width
            y = arc_y - 0.028 * (v * v) + 0.012 * abs(v)
            verts.append([reach_x, y, z])
    pos = np.array(verts, dtype=np.float32)
    stride = n_v + 1
    indices: list[int] = []
    for i in range(n_u):
        for j in range(n_v):
            a = i * stride + j
            b = (i + 1) * stride + j
            c = (i + 1) * stride + (j + 1)
            d = i * stride + (j + 1)
            indices.extend([a, d, b, d, c, b])
    idx_arr = np.array(indices, dtype=np.uint16)
    acc = np.zeros_like(pos)
    tris = pos[idx_arr.reshape(-1, 3)]
    fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    for k, tri in enumerate(idx_arr.reshape(-1, 3)):
        acc[tri[0]] += fn[k]
        acc[tri[1]] += fn[k]
        acc[tri[2]] += fn[k]
    return pos, _normalize_rows(acc), idx_arr


def generate_apple_glb(out_path: Path) -> Path:
    """Writes a multi-material PBR shiny red apple GLB (CC0 procedural geometry)."""
    parts = [
        (*_lathe_apple_body(), 0),
        (*_stem_mesh(), 1),
        (*_leaf_mesh(), 2),
    ]

    bin_chunks = bytearray()
    buffer_views: list[dict] = []
    accessors: list[dict] = []
    primitives: list[dict] = []

    def append_bytes(raw: bytes, target: int) -> tuple[int, int]:
        while len(bin_chunks) % 4 != 0:
            bin_chunks.append(0)
        offset = len(bin_chunks)
        bin_chunks.extend(raw)
        bv_idx = len(buffer_views)
        buffer_views.append({
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
            "target": target,
        })
        return bv_idx, len(raw)

    for pos, norm, idx, mat_id in parts:
        pos_bv, _ = append_bytes(pos.astype("<f4").tobytes(), 34962)
        pos_acc = len(accessors)
        accessors.append({
            "bufferView": pos_bv,
            "componentType": 5126,
            "count": int(len(pos)),
            "type": "VEC3",
            "min": pos.min(axis=0).astype(float).tolist(),
            "max": pos.max(axis=0).astype(float).tolist(),
        })

        norm_bv, _ = append_bytes(norm.astype("<f4").tobytes(), 34962)
        norm_acc = len(accessors)
        accessors.append({
            "bufferView": norm_bv,
            "componentType": 5126,
            "count": int(len(norm)),
            "type": "VEC3",
        })

        idx_bv, _ = append_bytes(idx.astype("<u2").tobytes(), 34963)
        idx_acc = len(accessors)
        accessors.append({
            "bufferView": idx_bv,
            "componentType": 5123,
            "count": int(len(idx)),
            "type": "SCALAR",
            "min": [int(idx.min())],
            "max": [int(idx.max())],
        })

        primitives.append({
            "attributes": {"POSITION": pos_acc, "NORMAL": norm_acc},
            "indices": idx_acc,
            "material": mat_id,
        })

    while len(bin_chunks) % 4 != 0:
        bin_chunks.append(0)

    gltf = {
        "asset": {"version": "2.0", "generator": "KineticMangaEngine/generate_props.py (CC0)"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "ShinyRedApple"}],
        "meshes": [{"name": "AppleMesh", "primitives": primitives}],
        "materials": [
            {
                "name": "AppleSkin",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.84, 0.06, 0.09, 1.0],
                    "metallicFactor": 0.04,
                    "roughnessFactor": 0.24,
                },
            },
            {
                "name": "AppleStem",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.34, 0.20, 0.10, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.80,
                },
            },
            {
                "name": "AppleLeaf",
                "doubleSided": True,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.16, 0.58, 0.20, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.42,
                },
            },
        ],
        "bufferViews": buffer_views,
        "accessors": accessors,
        "buffers": [{"byteLength": len(bin_chunks)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_chunks)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    json_hdr = struct.pack("<II", len(json_bytes), 0x4E4F534A)
    bin_hdr = struct.pack("<II", len(bin_chunks), 0x004E4942)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + json_hdr + json_bytes + bin_hdr + bytes(bin_chunks))
    return out_path
