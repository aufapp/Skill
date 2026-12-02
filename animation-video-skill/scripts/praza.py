#!/usr/bin/env python3
"""Modul praza.py — Pusat Orkestrasi Workflow Produksi Video Animasi.

Menghubungkan seluruh modul (scenes.py, galeri.py, timing.py, audio.py, render.py),
memvalidasi konfigurasi proyek.json, memeriksa dependensi sistem (Python 3.11+,
FFmpeg, FFprobe), menjalankan workflow 15 tahap secara terstruktur, dan
menyediakan antarmuka CLI terpadu.
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from pathlib import Path
from typing import Any

# Pastikan direktori scripts/ berada di sys.path saat dipanggil dari mana saja
SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audio import AudioMixer  # noqa: E402
from galeri import GaleriManager, PromptPackExportAdapter  # noqa: E402
from render import VideoRenderer  # noqa: E402
from scenes import StoryboardBuilder  # noqa: E402
from timing import TimelineManager  # noqa: E402

logger = logging.getLogger("animation_skill.praza")

REQUIRED_TOP_KEYS = (
    "identitas_proyek",
    "judul",
    "genre",
    "premis",
    "gaya_visual",
    "palet_warna",
    "referensi_karakter",
    "referensi_lokasi",
    "spesifikasi_video",
    "struktur_cerita",
    "konfigurasi_scene",
    "konfigurasi_audio",
    "pengaturan_rendering",
    "struktur_folder_output",
)


def check_environment() -> dict[str, Any]:
    """Memeriksa versi Python dan ketersediaan FFmpeg/FFprobe."""
    py_ok = sys.version_info >= (3, 11)
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    return {
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "python_ok": py_ok,
        "ffmpeg": ffmpeg_path or "",
        "ffprobe": ffprobe_path or "",
        "ready": py_ok and bool(ffmpeg_path) and bool(ffprobe_path),
    }


def validate_project_schema(project_data: dict[str, Any]) -> list[str]:
    """Memvalidasi kelengkapan kunci wajib dan tipe data pada proyek.json."""
    errors: list[str] = []
    for key in REQUIRED_TOP_KEYS:
        if key not in project_data:
            errors.append(f"Kunci wajib '{key}' tidak ditemukan di proyek.json.")

    spec = project_data.get("spesifikasi_video", {})
    if isinstance(spec, dict):
        if int(spec.get("lebar", 0)) <= 0 or int(spec.get("tinggi", 0)) <= 0:
            errors.append("spesifikasi_video.lebar dan tinggi harus > 0.")
        if int(spec.get("fps", 0)) <= 0:
            errors.append("spesifikasi_video.fps harus > 0.")
    else:
        errors.append("spesifikasi_video harus berupa objek JSON.")

    scenes = project_data.get("konfigurasi_scene", [])
    if not isinstance(scenes, list) or len(scenes) == 0:
        errors.append("konfigurasi_scene harus berupa array berisi minimal 1 scene.")
    return errors


def resolve_project_path(project_arg: str | None, template_arg: str | None) -> Path:
    """Menentukan path absolut ke file proyek.json dari argumen --project atau --template."""
    if project_arg:
        p = Path(project_arg).resolve()
        if not p.exists():
            raise FileNotFoundError(f"File proyek tidak ditemukan: {p}")
        return p
    if template_arg:
        t_path = (SKILL_ROOT / "templates" / template_arg / "proyek.json").resolve()
        if not t_path.exists():
            available = [
                d.name
                for d in (SKILL_ROOT / "templates").iterdir()
                if d.is_dir() and (d / "proyek.json").exists()
            ]
            raise FileNotFoundError(
                f"Template '{template_arg}' tidak ditemukan. Pilihan tersedia: {available}"
            )
        return t_path
    raise ValueError("Harap tentukan --project <path/proyek.json> atau --template '<nama>'.")


class PrazaOrchestrator:
    """Orkestrator utama pipeline 15 tahap produksi video animasi."""

    def __init__(self, project_path: Path) -> None:
        self.project_path = project_path.resolve()
        try:
            self.project_data = json.loads(self.project_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON tidak valid pada {self.project_path}: {exc}") from exc

        schema_errors = validate_project_schema(self.project_data)
        if schema_errors:
            raise ValueError("Validasi skema proyek gagal: " + " | ".join(schema_errors))

        self.galeri = GaleriManager(self.project_path, self.project_data)
        self.scenes = StoryboardBuilder(self.project_path, self.project_data)
        self.timing = TimelineManager(self.project_path, self.project_data)
        self.audio = AudioMixer(self.project_path, self.project_data)
        self.renderer = VideoRenderer(self.project_path, self.project_data)

    def validate_all(self) -> dict[str, Any]:
        """Menjalankan validasi skema, konsistensi karakter/lokasi, dan lingkungan."""
        env = check_environment()
        consistency = self.galeri.validate_consistency()
        return {
            "environment": env,
            "consistency": consistency,
            "valid": env["ready"] and consistency["valid"],
        }

    def run_pipeline(
        self,
        init_dummy: bool = False,
        export_prompts: bool = True,
        render_scene_id: str | None = None,
        skip_render: bool = False,
    ) -> dict[str, Any]:
        """Menjalankan workflow produksi terpadu dari storyboard hingga QC video final."""
        env = check_environment()
        if not env["ready"]:
            raise RuntimeError(
                f"Dependensi sistem tidak lengkap: {json.dumps(env)}"
            )

        # Tahap 1-4: Validasi konsistensi & bangun storyboard terstandar
        consistency = self.galeri.validate_consistency()
        if not consistency["valid"]:
            raise ValueError("Inkonsistensi visual terdeteksi: " + "; ".join(consistency["errors"]))

        sb_json_path, sb_md_path, storyboard = self.scenes.export_storyboard()

        # Tahap 5-7: Ekspor paket prompt eksternal & kelola aset galeri
        prompt_pack_path: Path | None = None
        if export_prompts:
            prompt_pack_path = PromptPackExportAdapter().prepare_generation_jobs(
                storyboard, self.galeri.assets_dir
            )

        if init_dummy:
            manifest = self.galeri.init_dummy_assets(storyboard=storyboard)
        else:
            manifest = self.galeri.scan_and_build_manifest(storyboard=storyboard)

        # Tahap 10: Pengaturan timeline & subtitle
        tl_path, srt_path, ass_path, timeline = self.timing.export_timeline_and_subtitles(
            storyboard
        )
        if not timeline["valid"]:
            raise ValueError("Konflik timeline terdeteksi: " + "; ".join(timeline["conflicts"]))

        # Tahap 11: Generasi & mixing audio
        audio_plan_path, master_wav, master_m4a = self.audio.mix_master_audio(
            storyboard=storyboard,
            timeline=timeline,
            use_dummy_fallback=True,
        )

        result: dict[str, Any] = {
            "project_id": storyboard["project_id"],
            "storyboard_json": str(sb_json_path),
            "storyboard_md": str(sb_md_path),
            "prompt_pack": str(prompt_pack_path) if prompt_pack_path else None,
            "galeri_manifest": str(self.galeri.manifest_path),
            "missing_assets": manifest["missing_count"],
            "timeline_json": str(tl_path),
            "subtitles_srt": str(srt_path),
            "subtitles_ass": str(ass_path),
            "audio_plan": str(audio_plan_path),
            "master_audio": str(master_m4a),
        }

        if skip_render:
            result["status"] = "PREPARED"
            return result

        if manifest["missing_count"] > 0:
            raise FileNotFoundError(
                f"Masih ada {manifest['missing_count']} aset visual hilang. "
                "Lengkapi aset produksi di folder assets/ atau jalankan dengan --init-dummy."
            )

        # Tahap 12-14: Rendering & Quality Control
        if render_scene_id:
            scene_mp4 = self.renderer.render_scene(storyboard, render_scene_id)
            result["scene_video"] = str(scene_mp4)
            result["status"] = "SCENE_RENDERED"
            return result

        final_mp4 = self.renderer.render_full_project(storyboard)
        qc_report = self.renderer.run_qc()
        result["final_video"] = str(final_mp4)
        result["qc_report"] = str(self.renderer.qc_report_path)
        result["qc_status"] = qc_report["status"]
        result["qc_checks"] = qc_report["checks"]
        result["qc_issues"] = qc_report["issues"]
        result["status"] = qc_report["status"]
        return result


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI untuk praza.py."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Praza — Orkestrator Produksi Video Animasi Horor Hangat Nusantara"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_target_flags(p: argparse.ArgumentParser) -> None:
        p.add_argument("--project", default=None, help="Path ke file proyek.json")
        p.add_argument("--template", default=None, help="Nama folder template di templates/")

    p_val = sub.add_parser("validate", help="Validasi lingkungan, skema JSON, dan konsistensi")
    add_target_flags(p_val)

    p_run = sub.add_parser("run", help="Jalankan workflow produksi penuh")
    add_target_flags(p_run)
    p_run.add_argument(
        "--init-dummy",
        action="store_true",
        help="Buat aset visual dummy bila aset produksi belum tersedia",
    )
    p_run.add_argument(
        "--skip-render",
        action="store_true",
        help="Hanya siapkan storyboard, prompt eksternal, timeline, dan audio",
    )
    p_run.add_argument("--scene", default=None, help="Render satu scene spesifik (mis. SC01)")

    p_sb = sub.add_parser("storyboard", help="Bangun storyboard dan ekspor prompt eksternal")
    add_target_flags(p_sb)

    p_qc = sub.add_parser("qc", help="Jalankan Quality Control pada hasil render terakhir")
    add_target_flags(p_qc)

    args = parser.parse_args(argv)
    try:
        project_path = resolve_project_path(args.project, args.template)
        orch = PrazaOrchestrator(project_path)

        if args.command == "validate":
            res = orch.validate_all()
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0 if res["valid"] else 1

        if args.command == "storyboard":
            res = orch.run_pipeline(init_dummy=False, export_prompts=True, skip_render=True)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0

        if args.command == "qc":
            rep = orch.renderer.run_qc()
            print(json.dumps(rep, indent=2, ensure_ascii=False))
            return 0 if rep["status"] == "PASS" else 1

        if args.command == "run":
            res = orch.run_pipeline(
                init_dummy=args.init_dummy,
                export_prompts=True,
                render_scene_id=args.scene,
                skip_render=args.skip_render,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            if res.get("qc_status") == "FAIL":
                return 1
            return 0

    except Exception as exc:  # noqa: BLE001
        logger.error("Eksekusi praza.py gagal: %s", exc)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
