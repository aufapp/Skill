#!/usr/bin/env python3
"""Modul scenes.py — Manajemen Scene, Storyboard, dan Generator Prompt Konsisten.

Bertanggung jawab membaca konfigurasi cerita dari proyek.json, membagi cerita
menjadi babak/scene/shot sesuai standar references/format-adegan.md, menyuntikkan
deskripsi visual terkunci untuk setiap karakter dan lokasi agar tidak berubah
antar-scene, serta mengekspor storyboard.json dan storyboard.md.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("animation_skill.scenes")

DEFAULT_NEGATIVE_PROMPT = (
    "photorealistic, 3D CGI render, Unreal Engine, hyper-detailed skin, "
    "anime sharp proportions, blood, gore, grotesque monster, harsh neon lighting, "
    "changing character clothes, different hairstyle, extra limbs, distorted face, "
    "text overlay, watermark, horizontal 16:9 framing"
)


class StoryboardBuilder:
    """Membangun storyboard teknis lengkap dengan prompt visual terkunci."""

    def __init__(self, project_path: Path, project_data: dict[str, Any]) -> None:
        self.project_path = project_path.resolve()
        self.project_dir = self.project_path.parent
        self.project_data = project_data

        out_cfg = project_data.get("struktur_folder_output", {})
        root_out = Path(out_cfg.get("root_output", "output/project"))
        self.output_root = (
            root_out if root_out.is_absolute() else (self.project_dir / root_out).resolve()
        )
        self.storyboard_dir = self.output_root / out_cfg.get("storyboard", "storyboard")

        self.characters: dict[str, dict[str, Any]] = {
            ch["char_id"]: ch
            for ch in project_data.get("referensi_karakter", [])
            if ch.get("char_id")
        }
        self.locations: dict[str, dict[str, Any]] = {
            loc["loc_id"]: loc
            for loc in project_data.get("referensi_lokasi", [])
            if loc.get("loc_id")
        }

    def _build_character_lock_block(self, shot: dict[str, Any]) -> str:
        """Membentuk deskripsi karakter terkunci untuk prompt generasi gambar."""
        char_ids = shot.get("karakter", [])
        if not char_ids:
            return "No characters in frame (empty atmospheric environment shot)."

        posisi_map = shot.get("posisi_karakter", {})
        ekspresi_map = shot.get("ekspresi", {})
        parts: list[str] = []
        for cid in char_ids:
            ch = self.characters.get(cid)
            if not ch:
                raise ValueError(f"Karakter '{cid}' tidak terdaftar di referensi_karakter.")
            ghost_note = (
                "SEMI-TRANSPARENT GHOSTLY APPARITION (65% opacity, soft pale-white outer aura, translucent over background)"
                if ch.get("status_visual") == "arwah_transparan"
                else "solid normal 2D character"
            )
            parts.append(
                f"{ch['nama']} ({ghost_note}): {ch['proporsi_tubuh']}; "
                f"face/hair: {ch['fitur_wajah_kunci']}; "
                f"locked outfit: {ch['pakaian_dikunci']}; "
                f"iconic prop: {ch.get('aksesori_ikonik', 'none')}; "
                f"pose/position: {posisi_map.get(cid, 'centered_in_frame')}; "
                f"expression: {ekspresi_map.get(cid, 'calm_emotional')}"
            )
        return " | ".join(parts)

    def _build_image_prompt(
        self,
        shot: dict[str, Any],
        loc_data: dict[str, Any],
        lighting: str,
    ) -> str:
        """Menghasilkan prompt image generation konsisten gaya Horor Hangat Nusantara."""
        gaya = self.project_data.get("gaya_visual", {})
        palet = self.project_data.get("palet_warna", {})
        spec = self.project_data.get("spesifikasi_video", {})
        aspect = spec.get("aspect_ratio", "9:16")

        style_anchor = (
            f"2D flat-vector cut-out cartoon animation frame, "
            f"clean bold black outlines ({gaya.get('outline', '3px')}), "
            f"soft minimal cel-shading, vertical {aspect} composition, "
            f"Indonesian night neighborhood horor-hangat aesthetic, "
            f"palette midnight {palet.get('latar_malam', '#0B1D26')} with warm amber highlights"
        )
        framing = (
            f"{shot.get('komposisi_kamera', 'medium_shot')}, "
            f"{shot.get('sudut_kamera', 'eye_level')}, "
            f"lower-third clean safe zone for vertical subtitles"
        )
        loc_lock = (
            f"Location '{loc_data.get('nama', '')}': {loc_data.get('deskripsi_arsitektur', '')}, "
            f"key props: {', '.join(loc_data.get('properti_kunci', []))}, "
            f"lighting: {lighting}"
        )
        char_lock = self._build_character_lock_block(shot)
        details = (
            f"{shot.get('deskripsi_visual', '')} | "
            f"Atmosphere: {shot.get('atmosfer', 'misterius_hangat')} | "
            f"floating pale-yellow fireflies and soft dust motes"
        )
        return (
            f"[STYLE_ANCHOR]: {style_anchor}. "
            f"[FRAMING]: {framing}. "
            f"[LOCATION_LOCK]: {loc_lock}. "
            f"[CHARACTER_LOCK]: {char_lock}. "
            f"[SCENE_DETAILS]: {details}."
        )

    def _build_video_prompt(self, shot: dict[str, Any]) -> str:
        """Menghasilkan prompt animasi 2D cut-out yang stabil dan konsisten."""
        dur = float(shot.get("durasi", 3.5))
        cam_move = shot.get("pergerakan_kamera", "slow_push_in")
        gerak_karakter = shot.get("gerakan_karakter", {})
        if gerak_karakter:
            char_motion = "; ".join(f"{k}: {v}" for k, v in gerak_karakter.items())
        else:
            char_motion = "no character motion, subtle environmental sway only"

        return (
            f"2D cut-out puppet animation, smooth subtle tweening, {cam_move} over {dur:.1f}s. "
            f"Character motion: {char_motion}. "
            f"Action: {shot.get('aksi', '')}. "
            f"Environment motion: gentle swaying plants, drifting warm fireflies, stable architectural lines. "
            f"Maintain exact character face, proportions, outline thickness, and color palette. "
            f"No morphing, no erratic camera shake."
        )

    def build_storyboard(self) -> dict[str, Any]:
        """Menyusun seluruh scene dan shot menjadi storyboard tervalidasi."""
        default_trans = self.project_data.get("pengaturan_rendering", {}).get(
            "transisi_default", "cross_dissolve"
        )
        default_trans_dur = float(
            self.project_data.get("pengaturan_rendering", {}).get(
                "durasi_transisi_default", 0.4
            )
        )
        musik_default = self.project_data.get("konfigurasi_audio", {}).get("musik_default", {})

        enriched_scenes: list[dict[str, Any]] = []
        total_shots = 0
        total_duration = 0.0

        for scene in self.project_data.get("konfigurasi_scene", []):
            scene_id = scene["scene_id"]
            scene_loc = scene.get("lokasi", "")
            scene_time = scene.get("waktu_kejadian", "Malam")
            enriched_shots: list[dict[str, Any]] = []

            for shot in scene.get("shots", []):
                shot_id = shot["shot_id"]
                loc_id = shot.get("lokasi", scene_loc)
                if loc_id not in self.locations:
                    raise ValueError(
                        f"Shot '{shot_id}' mereferensikan lokasi tidak dikenal: '{loc_id}'."
                    )
                loc_data = self.locations[loc_id]
                lighting = shot.get("lighting") or loc_data.get(
                    "lighting", "low_key_midnight_teal"
                )
                durasi = float(shot.get("durasi", 3.5))
                if durasi <= 0:
                    raise ValueError(f"Durasi shot '{shot_id}' harus > 0 detik.")

                trans = shot.get("transisi_berikutnya") or {
                    "tipe": default_trans,
                    "durasi": default_trans_dur,
                }
                musik = shot.get("musik_latar") or {
                    "track_id": musik_default.get("id", "bgm_default"),
                    "mood": "hangat_misterius",
                    "volume_db": musik_default.get("volume_db", -19.0),
                    "ducking": True,
                }

                img_prompt = shot.get("prompt_image_generation") or self._build_image_prompt(
                    shot, loc_data, lighting
                )
                vid_prompt = shot.get("prompt_video_animation") or self._build_video_prompt(shot)
                neg_prompt = shot.get("negative_prompt") or DEFAULT_NEGATIVE_PROMPT

                enriched_shot = {
                    "scene_id": scene_id,
                    "shot_id": shot_id,
                    "durasi": round(durasi, 3),
                    "lokasi": loc_id,
                    "waktu_kejadian": shot.get("waktu_kejadian", scene_time),
                    "karakter": shot.get("karakter", []),
                    "posisi_karakter": shot.get("posisi_karakter", {}),
                    "ekspresi": shot.get("ekspresi", {}),
                    "gerakan_karakter": shot.get("gerakan_karakter", {}),
                    "aksi": shot.get("aksi", ""),
                    "komposisi_kamera": shot.get("komposisi_kamera", "medium_shot"),
                    "sudut_kamera": shot.get("sudut_kamera", "eye_level"),
                    "pergerakan_kamera": shot.get("pergerakan_kamera", "slow_push_in"),
                    "deskripsi_visual": shot.get("deskripsi_visual", ""),
                    "lighting": lighting,
                    "atmosfer": shot.get("atmosfer", "misterius_hangat"),
                    "prompt_image_generation": img_prompt,
                    "prompt_video_animation": vid_prompt,
                    "negative_prompt": neg_prompt,
                    "dialog_atau_narasi": shot.get(
                        "dialog_atau_narasi",
                        {
                            "tipe": "hening",
                            "pembicara": "narator",
                            "teks": "",
                            "jeda_awal": 0.0,
                            "jeda_akhir": 0.0,
                        },
                    ),
                    "sound_effect": shot.get("sound_effect", []),
                    "musik_latar": musik,
                    "transisi_berikutnya": trans,
                }
                enriched_shots.append(enriched_shot)
                total_shots += 1
                total_duration += durasi

            enriched_scenes.append(
                {
                    "scene_id": scene_id,
                    "judul_scene": scene.get("judul_scene", scene_id),
                    "babak_id": scene.get("babak_id", ""),
                    "lokasi": scene_loc,
                    "waktu_kejadian": scene_time,
                    "durasi_scene": round(sum(s["durasi"] for s in enriched_shots), 3),
                    "shots": enriched_shots,
                }
            )

        storyboard = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_id": self.project_data.get("identitas_proyek", {}).get("project_id", ""),
            "judul": self.project_data.get("judul", ""),
            "genre": self.project_data.get("genre", []),
            "premis": self.project_data.get("premis", ""),
            "gaya_visual": self.project_data.get("gaya_visual", {}),
            "palet_warna": self.project_data.get("palet_warna", {}),
            "spesifikasi_video": self.project_data.get("spesifikasi_video", {}),
            "total_scenes": len(enriched_scenes),
            "total_shots": total_shots,
            "total_durasi_detik": round(total_duration, 3),
            "scenes": enriched_scenes,
        }
        return storyboard

    def export_storyboard(self) -> tuple[Path, Path, dict[str, Any]]:
        """Menulis storyboard.json dan storyboard.md ke folder output proyek."""
        self.storyboard_dir.mkdir(parents=True, exist_ok=True)
        storyboard = self.build_storyboard()

        json_path = self.storyboard_dir / "storyboard.json"
        json_path.write_text(
            json.dumps(storyboard, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        md_lines: list[str] = [
            f"# Storyboard Produksi: {storyboard['judul']}",
            "",
            f"- **Project ID**: `{storyboard['project_id']}`",
            f"- **Genre**: {', '.join(storyboard.get('genre', []))}",
            f"- **Total Scene**: {storyboard['total_scenes']} | **Total Shot**: {storyboard['total_shots']} | **Total Durasi**: {storyboard['total_durasi_detik']:.2f}s",
            f"- **Premis**: {storyboard['premis']}",
            "",
        ]

        for scene in storyboard["scenes"]:
            md_lines.extend(
                [
                    f"## {scene['scene_id']} — {scene['judul_scene']} ({scene['durasi_scene']:.1f}s)",
                    f"- **Babak**: `{scene['babak_id']}` | **Lokasi**: `{scene['lokasi']}` | **Waktu**: {scene['waktu_kejadian']}",
                    "",
                    "| Shot | Durasi | Kamera & Gerak | Karakter | Narasi / Dialog | Transisi |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for shot in scene["shots"]:
                chars = ", ".join(shot["karakter"]) if shot["karakter"] else "-"
                dn = shot["dialog_atau_narasi"]
                teks = dn.get("teks", "").replace("|", "/") or "*(hening)*"
                trans = f"{shot['transisi_berikutnya']['tipe']} ({shot['transisi_berikutnya']['durasi']}s)"
                cam = f"{shot['komposisi_kamera']} / {shot['sudut_kamera']} / {shot['pergerakan_kamera']}"
                md_lines.append(
                    f"| `{shot['shot_id']}` | {shot['durasi']:.1f}s | {cam} | {chars} | {teks} | {trans} |"
                )
            md_lines.append("")
            for shot in scene["shots"]:
                md_lines.extend(
                    [
                        f"### Detail `{shot['shot_id']}`",
                        f"- **Aksi**: {shot['aksi']}",
                        f"- **Prompt Image**: `{shot['prompt_image_generation']}`",
                        f"- **Prompt Video**: `{shot['prompt_video_animation']}`",
                        "",
                    ]
                )

        md_path = self.storyboard_dir / "storyboard.md"
        md_path.write_text("\n".join(md_lines), encoding="utf-8")
        logger.info("Storyboard diekspor ke %s dan %s", json_path, md_path)
        return json_path, md_path, storyboard


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI untuk scenes.py."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Generator Storyboard & Prompt Visual Konsisten"
    )
    parser.add_argument("--project", required=True, help="Path ke file proyek.json")
    args = parser.parse_args(argv)

    project_path = Path(args.project).resolve()
    if not project_path.exists():
        logger.error("File proyek tidak ditemukan: %s", project_path)
        return 1
    project_data = json.loads(project_path.read_text(encoding="utf-8"))

    builder = StoryboardBuilder(project_path=project_path, project_data=project_data)
    json_path, md_path, sb = builder.export_storyboard()
    print(
        json.dumps(
            {
                "status": "ok",
                "storyboard_json": str(json_path),
                "storyboard_md": str(md_path),
                "total_scenes": sb["total_scenes"],
                "total_shots": sb["total_shots"],
                "total_durasi_detik": sb["total_durasi_detik"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
