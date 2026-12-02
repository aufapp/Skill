#!/usr/bin/env python3
"""Modul galeri.py — Manajemen Aset Visual, Visual Bible, dan Konsistensi Referensi.

Bertanggung jawab mengelola referensi karakter, referensi lokasi, properti,
identitas aset (asset ID), metadata, pemeriksaan aset hilang, validasi
konsistensi antar-scene, antarmuka adapter AI eksternal, serta generator
aset dummy berbasis FFmpeg untuk pengujian pipeline produksi.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
import subprocess
import sys
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("animation_skill.galeri")


@dataclass
class AssetRecord:
    """Metadata satu aset visual terkelola."""

    asset_id: str
    kategori: str  # "character_ref" | "location_ref" | "prop_ref" | "shot_visual"
    nama: str
    rel_path: str
    abs_path: str
    exists: bool
    is_dummy: bool = False
    sha256: str = ""
    width: int = 0
    height: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class ExternalAssetAdapter(ABC):
    """Antarmuka adapter untuk integrasi generator gambar/video AI eksternal.

    Catatan arsitektur:
    Python hanya mengatur prompt, penamaan file, dan validasi hasil. Proses
    generasi gambar/video AI dilakukan melalui adapter eksternal (mis. Imagen,
    Midjourney, ComfyUI, Runway, atau Kling) tanpa menyimpan kredensial hardcoded.
    """

    @abstractmethod
    def prepare_generation_jobs(
        self,
        storyboard: dict[str, Any],
        output_dir: Path,
    ) -> Path:
        """Menyiapkan paket instruksi/pekerjaan generasi aset untuk sistem eksternal."""


class PromptPackExportAdapter(ExternalAssetAdapter):
    """Adapter standar yang mengekspor paket prompt JSON terstruktur untuk AI eksternal."""

    def prepare_generation_jobs(
        self,
        storyboard: dict[str, Any],
        output_dir: Path,
    ) -> Path:
        """Mengekspor daftar prompt image & video beserta referensi visual terkunci."""
        output_dir.mkdir(parents=True, exist_ok=True)
        jobs: list[dict[str, Any]] = []
        for scene in storyboard.get("scenes", []):
            for shot in scene.get("shots", []):
                jobs.append(
                    {
                        "shot_id": shot["shot_id"],
                        "scene_id": shot.get("scene_id", scene.get("scene_id", "")),
                        "lokasi": shot.get("lokasi", scene.get("lokasi", "")),
                        "karakter": shot.get("karakter", []),
                        "durasi_detik": shot["durasi"],
                        "aspect_ratio": storyboard.get("spesifikasi_video", {}).get(
                            "aspect_ratio", "9:16"
                        ),
                        "target_image_path": f"shots/{shot['shot_id']}.png",
                        "target_video_path": f"shots/{shot['shot_id']}.mp4",
                        "prompt_image_generation": shot.get("prompt_image_generation", ""),
                        "prompt_video_animation": shot.get("prompt_video_animation", ""),
                        "negative_prompt": shot.get("negative_prompt", ""),
                    }
                )
        export_path = output_dir / "external_generation_prompts.json"
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_id": storyboard.get("project_id", ""),
            "style_bible": storyboard.get("gaya_visual", {}),
            "palette": storyboard.get("palet_warna", {}),
            "total_jobs": len(jobs),
            "jobs": jobs,
        }
        export_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Paket prompt eksternal diekspor ke: %s (%d shot)", export_path, len(jobs))
        return export_path


def compute_sha256(file_path: Path) -> str:
    """Menghitung hash SHA-256 sebuah file aset."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe_image_dimensions(file_path: Path) -> tuple[int, int]:
    """Membaca dimensi (width, height) gambar/video menggunakan ffprobe jika tersedia."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin or not file_path.exists():
        return (0, 0)
    cmd = [
        ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        str(file_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video" or stream.get("width"):
                return (int(stream.get("width", 0)), int(stream.get("height", 0)))
    except (subprocess.SubprocessError, ValueError, json.JSONDecodeError):
        return (0, 0)
    return (0, 0)


def _escape_drawtext(text: str) -> str:
    """Melakukan escaping karakter khusus untuk filter drawtext FFmpeg."""
    cleaned = (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "")
        .replace('"', "")
        .replace("%", "\\%")
    )
    return cleaned


def _find_usable_font() -> str | None:
    """Mencari font sans-serif yang tersedia di sistem secara portabel."""
    candidates = [
        Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    fc_list = shutil.which("fc-list")
    if fc_list:
        try:
            res = subprocess.run(
                [fc_list, ":lang=en", "file"],
                capture_output=True,
                text=True,
                check=False,
            )
            for line in res.stdout.splitlines():
                path_part = line.split(":", 1)[0].strip()
                if path_part.endswith((".ttf", ".otf")) and Path(path_part).exists():
                    return path_part
        except OSError:
            pass
    return None


def _normalize_hex_color(color_str: str, fallback: str = "0B1D26") -> str:
    """Mengonversi warna #RRGGBB menjadi format 0xRRGGBB / RRGGBB aman untuk FFmpeg."""
    raw = color_str.strip().lstrip("#")
    if len(raw) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in raw):
        return raw.upper()
    return fallback


def generate_dummy_frame_png(
    output_path: Path,
    width: int,
    height: int,
    bg_hex: str,
    accent_hex: str,
    wall_hex: str,
    title_text: str,
    subtitle_text: str,
    char_badges: list[str],
    is_ghost_present: bool = False,
) -> Path:
    """Menghasilkan gambar PNG placeholder bergaya Horor Hangat 2D menggunakan FFmpeg."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("FFmpeg tidak ditemukan di PATH. Tidak dapat membuat aset dummy.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    bg = _normalize_hex_color(bg_hex, "0B1D26")
    accent = _normalize_hex_color(accent_hex, "F4C87A")
    wall = _normalize_hex_color(wall_hex, "5E7878")

    # Bangun komposisi layer sederhana yang mencerminkan proporsi 9:16
    sky_h = int(height * 0.42)
    porch_y = int(height * 0.40)
    porch_h = int(height * 0.34)
    floor_y = int(height * 0.72)
    floor_h = height - floor_y

    filters: list[str] = [
        # Lapisan bangunan/dinding tengah
        f"drawbox=x={int(width*0.08)}:y={porch_y}:w={int(width*0.84)}:h={porch_h}:color=0x{wall}@0.88:t=fill",
        f"drawbox=x={int(width*0.08)}:y={porch_y}:w={int(width*0.84)}:h={porch_h}:color=0x111111@0.95:t=5",
        # Jendela hangat di kiri
        f"drawbox=x={int(width*0.16)}:y={int(porch_y + porch_h*0.22)}:w={int(width*0.22)}:h={int(porch_h*0.42)}:color=0x{accent}@0.55:t=fill",
        f"drawbox=x={int(width*0.16)}:y={int(porch_y + porch_h*0.22)}:w={int(width*0.22)}:h={int(porch_h*0.42)}:color=0x111111@0.95:t=4",
        # Pintu di tengah
        f"drawbox=x={int(width*0.45)}:y={int(porch_y + porch_h*0.18)}:w={int(width*0.22)}:h={int(porch_h*0.78)}:color=0x3B2E24@0.95:t=fill",
        f"drawbox=x={int(width*0.45)}:y={int(porch_y + porch_h*0.18)}:w={int(width*0.22)}:h={int(porch_h*0.78)}:color=0x111111@0.95:t=4",
        # Lantai / jalan malam di bawah
        f"drawbox=x=0:y={floor_y}:w={width}:h={floor_h}:color=0x162933@0.96:t=fill",
        # Pendaran kunang-kunang hangat
        f"drawbox=x={int(width*0.22)}:y={int(height*0.28)}:w=14:h=14:color=0x{accent}@0.85:t=fill",
        f"drawbox=x={int(width*0.74)}:y={int(height*0.33)}:w=12:h=12:color=0x{accent}@0.75:t=fill",
        f"drawbox=x={int(width*0.82)}:y={int(height*0.58)}:w=16:h=16:color=0x{accent}@0.80:t=fill",
    ]

    # Siluet kapsul karakter dummy bila ada karakter di dalam shot
    for idx, _badge in enumerate(char_badges[:3]):
        cx = int(width * (0.28 + idx * 0.24))
        cy = int(height * 0.56)
        cw = int(width * 0.14)
        ch = int(height * 0.16)
        alpha = "0.58" if (is_ghost_present and idx == 0) else "0.92"
        body_col = "DCE8EE" if (is_ghost_present and idx == 0) else "C98C63"
        filters.append(f"drawbox=x={cx}:y={cy}:w={cw}:h={ch}:color=0x{body_col}@{alpha}:t=fill")
        filters.append(f"drawbox=x={cx}:y={cy}:w={cw}:h={ch}:color=0x111111@0.95:t=4")

    # Garis batas zona aman subtitle (bawah)
    sub_box_y = int(height * 0.67)
    filters.append(
        f"drawbox=x={int(width*0.06)}:y={int(height*0.05)}:w={int(width*0.88)}:h=84:color=0x08131A@0.72:t=fill"
    )
    filters.append(
        f"drawbox=x={int(width*0.06)}:y={sub_box_y}:w={int(width*0.88)}:h=4:color=0x{accent}@0.35:t=fill"
    )

    font_path = _find_usable_font()
    if font_path:
        font_esc = _escape_drawtext(font_path)
        t_esc = _escape_drawtext(title_text)
        s_esc = _escape_drawtext(subtitle_text[:68])
        chars_str = ", ".join(char_badges) if char_badges else "Environment Only"
        c_esc = _escape_drawtext(f"Karakter: {chars_str}")
        filters.append(
            f"drawtext=fontfile='{font_esc}':text='{t_esc}':x={int(width*0.09)}:y={int(height*0.062)}:"
            f"fontsize=30:fontcolor=0x{accent}"
        )
        filters.append(
            f"drawtext=fontfile='{font_esc}':text='{s_esc}':x={int(width*0.09)}:y={int(height*0.082)}:"
            f"fontsize=22:fontcolor=0xFFFFFF"
        )
        filters.append(
            f"drawtext=fontfile='{font_esc}':text='{c_esc}':x={int(width*0.09)}:y={int(height*0.88)}:"
            f"fontsize=22:fontcolor=0xCFE2E6"
        )

    vf_chain = ",".join(filters)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=0x{bg}:s={width}x{height}:d=1",
        "-vf",
        vf_chain,
        "-frames:v",
        "1",
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not output_path.exists():
        raise RuntimeError(
            f"Gagal membuat PNG dummy {output_path.name}: {res.stderr.strip()}"
        )
    return output_path


class GaleriManager:
    """Pengelola seluruh aset visual dan validasi konsistensi karakter/lokasi."""

    def __init__(self, project_path: Path, project_data: dict[str, Any]) -> None:
        self.project_path = project_path.resolve()
        self.project_dir = self.project_path.parent
        self.project_data = project_data
        out_cfg = project_data.get("struktur_folder_output", {})
        root_out = Path(out_cfg.get("root_output", "output/project"))
        self.output_root = (
            root_out if root_out.is_absolute() else (self.project_dir / root_out).resolve()
        )
        self.assets_dir = self.output_root / out_cfg.get("aset_visual", "assets")
        self.manifest_path = self.assets_dir / "galeri_manifest.json"

    def validate_consistency(self) -> dict[str, Any]:
        """Memvalidasi konsistensi visual karakter, lokasi, dan referensi seluruh scene."""
        errors: list[str] = []
        warnings: list[str] = []

        char_map: dict[str, dict[str, Any]] = {}
        for ch in self.project_data.get("referensi_karakter", []):
            cid = ch.get("char_id", "").strip()
            if not cid:
                errors.append("Karakter tanpa char_id ditemukan di referensi_karakter.")
                continue
            if cid in char_map:
                errors.append(f"Duplikasi char_id '{cid}' di referensi_karakter.")
            for req_key in ("fitur_wajah_kunci", "pakaian_dikunci", "proporsi_tubuh", "status_visual"):
                if not str(ch.get(req_key, "")).strip():
                    errors.append(
                        f"Karakter '{cid}' kekurangan atribut konsistensi wajib: '{req_key}'."
                    )
            char_map[cid] = ch

        loc_map: dict[str, dict[str, Any]] = {}
        for loc in self.project_data.get("referensi_lokasi", []):
            lid = loc.get("loc_id", "").strip()
            if not lid:
                errors.append("Lokasi tanpa loc_id ditemukan di referensi_lokasi.")
                continue
            if lid in loc_map:
                errors.append(f"Duplikasi loc_id '{lid}' di referensi_lokasi.")
            for req_key in ("deskripsi_arsitektur", "lighting"):
                if not str(loc.get(req_key, "")).strip():
                    errors.append(
                        f"Lokasi '{lid}' kekurangan atribut konsistensi wajib: '{req_key}'."
                    )
            loc_map[lid] = loc

        # Periksa seluruh scene & shot
        seen_shots: set[str] = set()
        for scene in self.project_data.get("konfigurasi_scene", []):
            sid = scene.get("scene_id", "")
            scene_loc = scene.get("lokasi", "")
            if scene_loc and scene_loc not in loc_map:
                errors.append(
                    f"Scene '{sid}' mereferensikan lokasi '{scene_loc}' yang tidak terdaftar."
                )
            for shot in scene.get("shots", []):
                shid = shot.get("shot_id", "")
                if shid in seen_shots:
                    errors.append(f"Duplikasi shot_id '{shid}'.")
                seen_shots.add(shid)

                shot_loc = shot.get("lokasi", scene_loc)
                if shot_loc not in loc_map:
                    errors.append(
                        f"Shot '{shid}' memakai lokasi '{shot_loc}' yang tidak ada di referensi_lokasi."
                    )
                for cid in shot.get("karakter", []):
                    if cid not in char_map:
                        errors.append(
                            f"Shot '{shid}' memakai karakter '{cid}' yang tidak ada di referensi_karakter."
                        )
                # Pastikan karakter di shot juga memiliki posisi/ekspresi atau memberi warning
                for cid in shot.get("karakter", []):
                    if cid not in shot.get("posisi_karakter", {}):
                        warnings.append(
                            f"Shot '{shid}': karakter '{cid}' belum memiliki entri posisi_karakter."
                        )

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "total_characters": len(char_map),
            "total_locations": len(loc_map),
            "total_shots_checked": len(seen_shots),
        }

    def scan_and_build_manifest(self, storyboard: dict[str, Any] | None = None) -> dict[str, Any]:
        """Memindai keberadaan seluruh aset karakter, lokasi, dan shot lalu menulis manifest."""
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        records: list[AssetRecord] = []
        missing_assets: list[str] = []

        # 1. Karakter referensi
        for ch in self.project_data.get("referensi_karakter", []):
            cid = ch["char_id"]
            rel = ch.get("asset_ref_path", f"characters/{cid}_ref.png")
            # Normalisasi agar relatif ke assets_dir bila diawali 'assets/'
            rel_clean = rel[7:] if rel.startswith("assets/") else rel
            abs_p = (self.assets_dir / rel_clean).resolve()
            exists = abs_p.exists()
            w, h = probe_image_dimensions(abs_p) if exists else (0, 0)
            sha = compute_sha256(abs_p) if exists else ""
            if not exists:
                missing_assets.append(f"character_ref:{cid} -> {abs_p}")
            records.append(
                AssetRecord(
                    asset_id=f"CHAR_{cid.upper()}",
                    kategori="character_ref",
                    nama=ch.get("nama", cid),
                    rel_path=str(Path(rel_clean)),
                    abs_path=str(abs_p),
                    exists=exists,
                    sha256=sha,
                    width=w,
                    height=h,
                    metadata={
                        "char_id": cid,
                        "status_visual": ch.get("status_visual", "normal"),
                        "pakaian_dikunci": ch.get("pakaian_dikunci", ""),
                    },
                )
            )

        # 2. Lokasi referensi
        for loc in self.project_data.get("referensi_lokasi", []):
            lid = loc["loc_id"]
            rel = loc.get("asset_ref_path", f"locations/{lid}_ref.png")
            rel_clean = rel[7:] if rel.startswith("assets/") else rel
            abs_p = (self.assets_dir / rel_clean).resolve()
            exists = abs_p.exists()
            w, h = probe_image_dimensions(abs_p) if exists else (0, 0)
            sha = compute_sha256(abs_p) if exists else ""
            if not exists:
                missing_assets.append(f"location_ref:{lid} -> {abs_p}")
            records.append(
                AssetRecord(
                    asset_id=f"LOC_{lid.upper()}",
                    kategori="location_ref",
                    nama=loc.get("nama", lid),
                    rel_path=str(Path(rel_clean)),
                    abs_path=str(abs_p),
                    exists=exists,
                    sha256=sha,
                    width=w,
                    height=h,
                    metadata={"loc_id": lid, "lighting": loc.get("lighting", "")},
                )
            )

        # 3. Aset visual per shot (dari storyboard atau proyek.json)
        scenes_source = (
            storyboard.get("scenes", [])
            if storyboard
            else self.project_data.get("konfigurasi_scene", [])
        )
        for scene in scenes_source:
            for shot in scene.get("shots", []):
                shid = shot["shot_id"]
                mp4_p = (self.assets_dir / "shots" / f"{shid}.mp4").resolve()
                png_p = (self.assets_dir / "shots" / f"{shid}.png").resolve()
                chosen = mp4_p if mp4_p.exists() else png_p
                exists = chosen.exists()
                w, h = probe_image_dimensions(chosen) if exists else (0, 0)
                sha = compute_sha256(chosen) if exists else ""
                if not exists:
                    missing_assets.append(f"shot_visual:{shid} -> {png_p} (atau .mp4)")
                records.append(
                    AssetRecord(
                        asset_id=f"SHOT_{shid}",
                        kategori="shot_visual",
                        nama=shid,
                        rel_path=str(Path("shots") / chosen.name),
                        abs_path=str(chosen),
                        exists=exists,
                        sha256=sha,
                        width=w,
                        height=h,
                        metadata={
                            "scene_id": scene.get("scene_id", ""),
                            "shot_id": shid,
                            "karakter": shot.get("karakter", []),
                            "lokasi": shot.get("lokasi", scene.get("lokasi", "")),
                        },
                    )
                )

        consistency = self.validate_consistency()
        manifest = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_id": self.project_data.get("identitas_proyek", {}).get("project_id", ""),
            "assets_dir": str(self.assets_dir),
            "consistency": consistency,
            "missing_count": len(missing_assets),
            "missing_assets": missing_assets,
            "assets": [asdict(rec) for rec in records],
        }
        self.manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        logger.info(
            "Manifest galeri disimpan (%d aset, %d hilang).",
            len(records),
            len(missing_assets),
        )
        return manifest

    def init_dummy_assets(self, storyboard: dict[str, Any] | None = None) -> dict[str, Any]:
        """Menghasilkan aset PNG dummy terstruktur untuk seluruh karakter, lokasi, dan shot."""
        spec = self.project_data.get("spesifikasi_video", {})
        width = int(spec.get("lebar", 1080))
        height = int(spec.get("tinggi", 1920))
        palette = self.project_data.get("palet_warna", {})
        bg_hex = palette.get("latar_malam", "#0B1D26")
        accent_hex = palette.get("aksen_teks_highlight", "#F5C443")
        wall_hex = (
            palette.get("dinding_koridor")
            or palette.get("dinding_vila_tua")
            or palette.get("dinding_rumah_kosong")
            or "#5E7878"
        )

        # Buat referensi karakter & lokasi dummy bila belum ada
        char_status_map: dict[str, str] = {}
        for ch in self.project_data.get("referensi_karakter", []):
            cid = ch["char_id"]
            char_status_map[cid] = ch.get("status_visual", "normal")
            rel = ch.get("asset_ref_path", f"characters/{cid}_ref.png")
            rel_clean = rel[7:] if rel.startswith("assets/") else rel
            out_p = (self.assets_dir / rel_clean).resolve()
            if not out_p.exists():
                generate_dummy_frame_png(
                    output_path=out_p,
                    width=width,
                    height=height,
                    bg_hex=bg_hex,
                    accent_hex=accent_hex,
                    wall_hex=wall_hex,
                    title_text=f"CHAR REF: {ch.get('nama', cid)}",
                    subtitle_text=ch.get("pakaian_dikunci", ""),
                    char_badges=[cid],
                    is_ghost_present=(ch.get("status_visual") == "arwah_transparan"),
                )

        for loc in self.project_data.get("referensi_lokasi", []):
            lid = loc["loc_id"]
            rel = loc.get("asset_ref_path", f"locations/{lid}_ref.png")
            rel_clean = rel[7:] if rel.startswith("assets/") else rel
            out_p = (self.assets_dir / rel_clean).resolve()
            if not out_p.exists():
                generate_dummy_frame_png(
                    output_path=out_p,
                    width=width,
                    height=height,
                    bg_hex=bg_hex,
                    accent_hex=accent_hex,
                    wall_hex=wall_hex,
                    title_text=f"LOC REF: {loc.get('nama', lid)}",
                    subtitle_text=loc.get("lighting", ""),
                    char_badges=[],
                    is_ghost_present=False,
                )

        scenes_source = (
            storyboard.get("scenes", [])
            if storyboard
            else self.project_data.get("konfigurasi_scene", [])
        )
        for scene in scenes_source:
            sid = scene.get("scene_id", "")
            for shot in scene.get("shots", []):
                shid = shot["shot_id"]
                shot_png = (self.assets_dir / "shots" / f"{shid}.png").resolve()
                shot_mp4 = (self.assets_dir / "shots" / f"{shid}.mp4").resolve()
                if shot_png.exists() or shot_mp4.exists():
                    continue
                chars = shot.get("karakter", [])
                ghost_here = any(char_status_map.get(c) == "arwah_transparan" for c in chars)
                generate_dummy_frame_png(
                    output_path=shot_png,
                    width=width,
                    height=height,
                    bg_hex=bg_hex,
                    accent_hex=accent_hex,
                    wall_hex=wall_hex,
                    title_text=f"{shid} ({shot.get('komposisi_kamera', 'shot')})",
                    subtitle_text=shot.get("aksi", sid),
                    char_badges=chars,
                    is_ghost_present=ghost_here,
                )

        manifest = self.scan_and_build_manifest(storyboard=storyboard)
        for item in manifest["assets"]:
            item["is_dummy"] = True
        self.manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return manifest


def load_project_json(project_path: Path) -> dict[str, Any]:
    """Memuat dan memvalidasi eksistensi file proyek.json."""
    if not project_path.exists():
        raise FileNotFoundError(f"File proyek tidak ditemukan: {project_path}")
    try:
        return json.loads(project_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON tidak valid pada {project_path}: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI untuk galeri.py."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Manajer Galeri Aset Visual & Konsistensi Referensi"
    )
    parser.add_argument("--project", required=True, help="Path ke file proyek.json")
    parser.add_argument(
        "--storyboard", default=None, help="Path opsional ke storyboard.json"
    )
    parser.add_argument(
        "--init-dummy",
        action="store_true",
        help="Buat aset PNG dummy untuk pengujian rendering bila aset produksi belum ada",
    )
    parser.add_argument(
        "--export-prompts",
        action="store_true",
        help="Ekspor external_generation_prompts.json untuk generator AI eksternal",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Jalankan validasi konsistensi karakter & lokasi saja",
    )
    args = parser.parse_args(argv)

    project_path = Path(args.project).resolve()
    project_data = load_project_json(project_path)
    manager = GaleriManager(project_path=project_path, project_data=project_data)

    storyboard_data: dict[str, Any] | None = None
    default_sb = (
        manager.output_root
        / project_data.get("struktur_folder_output", {}).get("storyboard", "storyboard")
        / "storyboard.json"
    )
    sb_path = Path(args.storyboard).resolve() if args.storyboard else default_sb
    if sb_path.exists():
        storyboard_data = json.loads(sb_path.read_text(encoding="utf-8"))

    consistency = manager.validate_consistency()
    if not consistency["valid"]:
        for err in consistency["errors"]:
            logger.error("Inkonsistensi: %s", err)
        return 1

    if args.validate:
        print(json.dumps(consistency, indent=2, ensure_ascii=False))
        return 0

    if args.init_dummy:
        manifest = manager.init_dummy_assets(storyboard=storyboard_data)
    else:
        manifest = manager.scan_and_build_manifest(storyboard=storyboard_data)

    if args.export_prompts:
        if not storyboard_data:
            logger.warning(
                "Storyboard belum diberikan (--storyboard); menggunakan struktur scene dari proyek.json."
            )
            sb_fallback = {
                "project_id": project_data.get("identitas_proyek", {}).get("project_id", ""),
                "gaya_visual": project_data.get("gaya_visual", {}),
                "palet_warna": project_data.get("palet_warna", {}),
                "spesifikasi_video": project_data.get("spesifikasi_video", {}),
                "scenes": project_data.get("konfigurasi_scene", []),
            }
            PromptPackExportAdapter().prepare_generation_jobs(sb_fallback, manager.assets_dir)
        else:
            PromptPackExportAdapter().prepare_generation_jobs(storyboard_data, manager.assets_dir)

    print(
        json.dumps(
            {
                "status": "ok",
                "manifest_path": str(manager.manifest_path),
                "total_assets": len(manifest["assets"]),
                "missing_count": manifest["missing_count"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
