#!/usr/bin/env python3
"""Modul render.py — Sistem Rendering Video, Transisi, Subtitle, dan Quality Control.

Bertanggung jawab merender setiap shot (dengan pergerakan kamera Ken Burns halus),
menerapkan transisi antar-shot tanpa menggeser durasi total timeline, membakar
subtitle ASS bergaya Horor Hangat (opsional), menggabungkan master_audio.m4a,
mendukung render per-scene maupun proyek penuh, serta menjalankan QC otomatis
berbasis FFprobe.
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("animation_skill.render")


def _escape_filter_path(path: Path) -> str:
    """Melakukan escaping path untuk filter FFmpeg (mis. ass=...)."""
    s = str(path).replace("\\", "/")
    return s.replace(":", "\\:").replace("'", "\\'")


def _build_zoompan_expr(motion: str, frames: int, width: int, height: int, intensity: float) -> str:
    """Menghasilkan ekspresi filter zoompan FFmpeg yang halus tanpa jitter."""
    frames = max(1, frames)
    step = intensity / frames
    if motion == "slow_push_in":
        z_expr = f"min(1+{intensity:.4f},1+{step:.6f}*on)"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "slow_pull_out":
        z_expr = f"max(1.0,{1+intensity:.4f}-{step:.6f}*on)"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "gentle_pan_left":
        z_expr = f"{1+intensity:.4f}"
        x_expr = f"(iw-iw/zoom)*(1-on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "gentle_pan_right":
        z_expr = f"{1+intensity:.4f}"
        x_expr = f"(iw-iw/zoom)*(on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "tilt_up":
        z_expr = f"{1+intensity:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(1-on/{frames})"
    elif motion == "tilt_down":
        z_expr = f"{1+intensity:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(on/{frames})"
    else:  # static_breath
        z_expr = f"1+0.015*sin(on/{frames}*PI)"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    return (
        f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
        f"crop={width*2}:{height*2},"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={{FPS}},"
        f"setsar=1,format=yuv420p"
    )


class VideoRenderer:
    """Mesin rendering FFmpeg untuk shot, scene, video final, dan QC otomatis."""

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
        self.storyboard_dir = self.output_root / out_cfg.get("storyboard", "storyboard")
        self.audio_dir = self.output_root / out_cfg.get("audio_mix", "audio")
        self.scene_renders_dir = self.output_root / out_cfg.get("scene_renders", "renders/scenes")
        self.shots_render_dir = self.output_root / "renders" / "shots"
        self.final_video_path = self.output_root / out_cfg.get(
            "final_video", "renders/final/output.mp4"
        )
        self.qc_report_path = self.output_root / out_cfg.get("laporan_qc", "qc_report.json")

        self.spec = project_data.get("spesifikasi_video", {})
        self.render_cfg = project_data.get("pengaturan_rendering", {})

    def _find_shot_asset(self, shot_id: str) -> Path:
        """Menemukan aset video (.mp4) atau gambar (.png/.jpg) untuk shot tertentu."""
        shots_dir = self.assets_dir / "shots"
        for ext in (".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp"):
            p = shots_dir / f"{shot_id}{ext}"
            if p.exists():
                return p
        raise FileNotFoundError(
            f"Aset visual untuk shot '{shot_id}' tidak ditemukan di {shots_dir}."
        )

    def render_shot_clip(
        self,
        shot: dict[str, Any],
        extra_tail_sec: float = 0.0,
    ) -> Path:
        """Merender satu klip shot ke MP4 terstandar (tanpa audio) dengan gerak kamera."""
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise RuntimeError("FFmpeg tidak ditemukan di PATH.")

        self.shots_render_dir.mkdir(parents=True, exist_ok=True)
        shid = shot["shot_id"]
        asset = self._find_shot_asset(shid)
        width = int(self.spec.get("lebar", 1080))
        height = int(self.spec.get("tinggi", 1920))
        fps = int(self.spec.get("fps", 30))
        dur = float(shot.get("durasi", 3.5)) + max(0.0, extra_tail_sec)
        frames = max(1, int(round(dur * fps)))
        intensity = float(self.render_cfg.get("ken_burns_intensitas", 0.06))
        crf = int(self.spec.get("crf", 20))
        preset = str(self.spec.get("preset", "medium"))

        out_clip = self.shots_render_dir / f"{shid}.mp4"
        if asset.suffix.lower() in (".mp4", ".mov"):
            # Normalisasi klip video eksternal ke resolusi, FPS, dan durasi tepat
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},fps={fps},setsar=1,format=yuv420p"
            )
            if extra_tail_sec > 0:
                vf += f",tpad=stop_mode=clone:stop_duration={extra_tail_sec:.3f}"
            cmd = [
                ffmpeg_bin,
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                str(asset),
                "-t",
                f"{dur:.3f}",
                "-vf",
                vf,
                "-an",
                "-c:v",
                self.spec.get("video_codec", "libx264"),
                "-preset",
                preset,
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                str(out_clip),
            ]
        else:
            motion = shot.get("pergerakan_kamera", "slow_push_in")
            vf = _build_zoompan_expr(motion, frames, width, height, intensity).replace(
                "{FPS}", str(fps)
            )
            cmd = [
                ffmpeg_bin,
                "-y",
                "-loop",
                "1",
                "-i",
                str(asset),
                "-vf",
                vf,
                "-t",
                f"{dur:.3f}",
                "-r",
                str(fps),
                "-an",
                "-c:v",
                self.spec.get("video_codec", "libx264"),
                "-preset",
                preset,
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                str(out_clip),
            ]

        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not out_clip.exists():
            raise RuntimeError(f"Gagal merender shot '{shid}': {res.stderr.strip()}")
        return out_clip

    def _concat_clips_with_transitions(
        self,
        clips_and_shots: list[tuple[Path, dict[str, Any]]],
        output_video_only: Path,
    ) -> Path:
        """Menggabungkan klip-klip shot dengan transisi xfade tanpa memotong total durasi."""
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise RuntimeError("FFmpeg tidak ditemukan.")

        output_video_only.parent.mkdir(parents=True, exist_ok=True)
        crf = int(self.spec.get("crf", 20))
        preset = str(self.spec.get("preset", "medium"))
        codec = self.spec.get("video_codec", "libx264")
        fps = int(self.spec.get("fps", 30))

        if len(clips_and_shots) == 1:
            shutil.copy2(clips_and_shots[0][0], output_video_only)
            return output_video_only

        # Bangun filter_complex xfade berantai. Setiap klip i < N-1 sudah diberi extra_tail_sec = trans_dur
        inputs: list[str] = []
        for clip_path, _shot in clips_and_shots:
            inputs.extend(["-i", str(clip_path)])

        filter_parts: list[str] = []
        n = len(clips_and_shots)
        for i in range(n):
            filter_parts.append(f"[{i}:v]settb=1/{fps},fps={fps},format=yuv420p[v{i}]")

        cumulative_duration = 0.0
        prev_label = "v0"
        for i in range(n - 1):
            shot = clips_and_shots[i][1]
            shot_dur = float(shot.get("durasi", 3.5))
            trans = shot.get("transisi_berikutnya", {})
            t_type = trans.get("tipe", "cross_dissolve")
            t_dur = float(trans.get("durasi", 0.4)) if t_type != "hard_cut" else 0.0
            t_dur = min(t_dur, shot_dur * 0.45)

            cumulative_duration += shot_dur
            if t_dur <= 0.02:
                # Hard cut: xfade durasi 1 frame (~0.033s) atau fade 0.01s agar mulus dalam satu graph
                xf_type = "fade"
                xf_dur = 1.0 / fps
                offset = max(0.0, cumulative_duration - xf_dur)
            else:
                xf_type = "fadeblack" if t_type == "fade_black" else "fade"
                xf_dur = t_dur
                offset = max(0.0, cumulative_duration)

            out_label = f"xf{i}" if i < n - 2 else "vout"
            filter_parts.append(
                f"[{prev_label}][v{i+1}]xfade=transition={xf_type}:duration={xf_dur:.3f}:offset={offset:.3f}[{out_label}]"
            )
            prev_label = out_label

        filter_complex = ";".join(filter_parts)
        cmd = [
            ffmpeg_bin,
            "-y",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-c:v",
            codec,
            "-preset",
            preset,
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            str(output_video_only),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not output_video_only.exists():
            raise RuntimeError(
                f"Gagal menggabungkan transisi video: {res.stderr.strip()}"
            )
        return output_video_only

    def render_scene(self, storyboard: dict[str, Any], scene_id: str) -> Path:
        """Merender satu scene spesifik beserta potongan audio yang sesuai."""
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise RuntimeError("FFmpeg tidak ditemukan.")

        target_scene = next(
            (s for s in storyboard.get("scenes", []) if s["scene_id"] == scene_id),
            None,
        )
        if not target_scene:
            raise ValueError(f"Scene '{scene_id}' tidak ditemukan di storyboard.")

        self.scene_renders_dir.mkdir(parents=True, exist_ok=True)
        shots = target_scene.get("shots", [])
        clips_and_shots: list[tuple[Path, dict[str, Any]]] = []
        for idx, shot in enumerate(shots):
            extra_tail = 0.0
            if idx < len(shots) - 1:
                trans = shot.get("transisi_berikutnya", {})
                t_type = trans.get("tipe", "cross_dissolve")
                extra_tail = float(trans.get("durasi", 0.4)) if t_type != "hard_cut" else (1.0 / int(self.spec.get("fps", 30)))
            clip = self.render_shot_clip(shot, extra_tail_sec=extra_tail)
            clips_and_shots.append((clip, shot))

        scene_video_only = self.scene_renders_dir / f"{scene_id}_video_only.mp4"
        self._concat_clips_with_transitions(clips_and_shots, scene_video_only)

        # Jika timeline & master_audio ada, potong audio sesuai jendela scene
        tl_path = self.storyboard_dir / "timeline.json"
        master_audio = self.audio_dir / "master_audio.m4a"
        scene_final = self.scene_renders_dir / f"{scene_id}.mp4"

        if tl_path.exists() and master_audio.exists():
            tl = json.loads(tl_path.read_text(encoding="utf-8"))
            sc_tl = next((s for s in tl.get("scenes", []) if s["scene_id"] == scene_id), None)
            if sc_tl:
                cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(scene_video_only),
                    "-ss",
                    f"{sc_tl['start']:.3f}",
                    "-t",
                    f"{sc_tl['durasi']:.3f}",
                    "-i",
                    str(master_audio),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c:v",
                    "copy",
                    "-c:a",
                    self.spec.get("audio_codec", "aac"),
                    "-ar",
                    str(self.spec.get("audio_sample_rate", 48000)),
                    "-shortest",
                    str(scene_final),
                ]
                res = subprocess.run(cmd, capture_output=True, text=True, check=False)
                if res.returncode == 0 and scene_final.exists():
                    logger.info("Scene '%s' selesai dirender ke %s", scene_id, scene_final)
                    return scene_final

        shutil.copy2(scene_video_only, scene_final)
        logger.info("Scene '%s' selesai dirender (video-only) ke %s", scene_id, scene_final)
        return scene_final

    def render_full_project(self, storyboard: dict[str, Any]) -> Path:
        """Merender seluruh proyek menjadi video MP4 final lengkap dengan audio dan subtitle."""
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise RuntimeError("FFmpeg tidak ditemukan.")

        all_shots: list[dict[str, Any]] = []
        for scene in storyboard.get("scenes", []):
            all_shots.extend(scene.get("shots", []))
        if not all_shots:
            raise ValueError("Storyboard tidak memiliki shot untuk dirender.")

        fps = int(self.spec.get("fps", 30))
        clips_and_shots: list[tuple[Path, dict[str, Any]]] = []
        for idx, shot in enumerate(all_shots):
            extra_tail = 0.0
            if idx < len(all_shots) - 1:
                trans = shot.get("transisi_berikutnya", {})
                t_type = trans.get("tipe", "cross_dissolve")
                extra_tail = (
                    float(trans.get("durasi", 0.4))
                    if t_type != "hard_cut"
                    else (1.0 / fps)
                )
            clip = self.render_shot_clip(shot, extra_tail_sec=extra_tail)
            clips_and_shots.append((clip, shot))

        self.final_video_path.parent.mkdir(parents=True, exist_ok=True)
        merged_video = self.output_root / "renders" / "merged_video_only.mp4"
        self._concat_clips_with_transitions(clips_and_shots, merged_video)

        # Terapkan burn-in subtitle ASS jika aktif dan tersedia
        ass_path = self.storyboard_dir / "subtitles.ass"
        burn_subs = bool(self.render_cfg.get("burn_subtitles", True)) and bool(
            self.project_data.get("konfigurasi_audio", {}).get("subtitle", {}).get("aktifkan", True)
        )
        video_for_mux = merged_video
        if burn_subs and ass_path.exists():
            subbed_video = self.output_root / "renders" / "merged_subtitled.mp4"
            ass_esc = _escape_filter_path(ass_path)
            cmd_sub = [
                ffmpeg_bin,
                "-y",
                "-i",
                str(merged_video),
                "-vf",
                f"ass='{ass_esc}'",
                "-c:v",
                self.spec.get("video_codec", "libx264"),
                "-preset",
                str(self.spec.get("preset", "medium")),
                "-crf",
                str(self.spec.get("crf", 20)),
                "-pix_fmt",
                "yuv420p",
                str(subbed_video),
            ]
            res_sub = subprocess.run(cmd_sub, capture_output=True, text=True, check=False)
            if res_sub.returncode == 0 and subbed_video.exists():
                video_for_mux = subbed_video
            else:
                logger.warning("Burn-in subtitle gagal, melanjutkan tanpa subtitle terbakar: %s", res_sub.stderr.strip())

        # Mux dengan master_audio.m4a
        master_audio = self.audio_dir / "master_audio.m4a"
        if not master_audio.exists():
            raise FileNotFoundError(
                f"master_audio.m4a tidak ditemukan di {master_audio}. Jalankan audio.py terlebih dahulu."
            )

        cmd_mux = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(video_for_mux),
            "-i",
            str(master_audio),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            self.spec.get("audio_codec", "aac"),
            "-b:a",
            str(self.spec.get("audio_bitrate", "192k")),
            "-ar",
            str(self.spec.get("audio_sample_rate", 48000)),
            "-movflags",
            "+faststart",
            "-shortest",
            str(self.final_video_path),
        ]
        res_mux = subprocess.run(cmd_mux, capture_output=True, text=True, check=False)
        if res_mux.returncode != 0 or not self.final_video_path.exists():
            raise RuntimeError(f"Gagal muxing video final: {res_mux.stderr.strip()}")

        logger.info("Video final berhasil dirender ke: %s", self.final_video_path)
        return self.final_video_path

    def run_qc(self) -> dict[str, Any]:
        """Menjalankan pemeriksaan Quality Control otomatis menyeluruh terhadap output."""
        ffprobe_bin = shutil.which("ffprobe")
        issues: list[dict[str, str]] = []
        checks: dict[str, Any] = {}

        # 1. Cek manifest galeri & kelengkapan aset
        manifest_path = self.assets_dir / "galeri_manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            checks["missing_assets"] = manifest.get("missing_count", 0)
            checks["consistency_valid"] = manifest.get("consistency", {}).get("valid", False)
            if manifest.get("missing_count", 0) > 0:
                issues.append(
                    {
                        "kategori": "Kelengkapan Aset",
                        "masalah": f"Terdapat {manifest['missing_count']} aset hilang.",
                        "solusi": "Lengkapi file di folder assets/ atau jalankan galeri.py --init-dummy.",
                    }
                )
            if not checks["consistency_valid"]:
                issues.append(
                    {
                        "kategori": "Konsistensi Karakter/Lokasi",
                        "masalah": "; ".join(manifest.get("consistency", {}).get("errors", [])),
                        "solusi": "Perbaiki char_id/loc_id pada proyek.json agar terdaftar lengkap.",
                    }
                )
        else:
            issues.append(
                {
                    "kategori": "Kelengkapan Aset",
                    "masalah": "galeri_manifest.json belum dibuat.",
                    "solusi": "Jalankan galeri.py sebelum rendering.",
                }
            )

        # 2. Cek timeline
        tl_path = self.storyboard_dir / "timeline.json"
        if tl_path.exists():
            tl = json.loads(tl_path.read_text(encoding="utf-8"))
            checks["timeline_valid"] = tl.get("valid", False)
            if not tl.get("valid", False):
                issues.append(
                    {
                        "kategori": "Timeline & Durasi",
                        "masalah": "; ".join(tl.get("conflicts", [])),
                        "solusi": "Sesuaikan durasi shot atau target_durasi_detik di proyek.json.",
                    }
                )
        else:
            issues.append(
                {
                    "kategori": "Timeline & Durasi",
                    "masalah": "timeline.json tidak ditemukan.",
                    "solusi": "Jalankan timing.py sebelum rendering.",
                }
            )

        # 3. Cek integritas file video final via ffprobe
        if not self.final_video_path.exists() or self.final_video_path.stat().st_size == 0:
            issues.append(
                {
                    "kategori": "File Output",
                    "masalah": f"File video final tidak ditemukan atau kosong: {self.final_video_path}",
                    "solusi": "Jalankan render.py untuk menghasilkan video MP4 final.",
                }
            )
        elif not ffprobe_bin:
            issues.append(
                {
                    "kategori": "Integritas Video",
                    "masalah": "ffprobe tidak tersedia untuk memverifikasi stream.",
                    "solusi": "Pastikan FFmpeg/FFprobe terpasang di sistem.",
                }
            )
        else:
            cmd = [
                ffprobe_bin,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(self.final_video_path),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode != 0:
                issues.append(
                    {
                        "kategori": "Integritas Video",
                        "masalah": "File video tidak dapat dibaca oleh ffprobe.",
                        "solusi": "Render ulang video final dengan preset H.264 standar.",
                    }
                )
            else:
                probe = json.loads(res.stdout)
                v_stream = next(
                    (s for s in probe.get("streams", []) if s.get("codec_type") == "video"),
                    None,
                )
                a_stream = next(
                    (s for s in probe.get("streams", []) if s.get("codec_type") == "audio"),
                    None,
                )
                fmt = probe.get("format", {})
                actual_dur = float(fmt.get("duration", 0.0))
                target_dur = float(self.spec.get("target_durasi_detik", actual_dur))
                tolerance = float(self.render_cfg.get("batas_toleransi_durasi_detik", 2.5))

                checks["video_file_size_bytes"] = self.final_video_path.stat().st_size
                checks["actual_duration_sec"] = round(actual_dur, 3)

                if not v_stream:
                    issues.append(
                        {
                            "kategori": "Stream Video",
                            "masalah": "Stream video tidak ditemukan di MP4.",
                            "solusi": "Periksa parameter mapping video pada render.py.",
                        }
                    )
                else:
                    w = int(v_stream.get("width", 0))
                    h = int(v_stream.get("height", 0))
                    codec = v_stream.get("codec_name", "")
                    fps_parts = str(v_stream.get("r_frame_rate", "0/1")).split("/")
                    fps_val = (
                        float(fps_parts[0]) / float(fps_parts[1])
                        if len(fps_parts) == 2 and float(fps_parts[1]) != 0
                        else 0.0
                    )
                    checks.update({"width": w, "height": h, "video_codec": codec, "fps": round(fps_val, 2)})
                    exp_w = int(self.spec.get("lebar", 1080))
                    exp_h = int(self.spec.get("tinggi", 1920))
                    exp_fps = float(self.spec.get("fps", 30))
                    if (w, h) != (exp_w, exp_h):
                        issues.append(
                            {
                                "kategori": "Resolusi",
                                "masalah": f"Resolusi aktual {w}x{h} != target {exp_w}x{exp_h}.",
                                "solusi": "Sesuaikan spesifikasi_video di proyek.json dan render ulang.",
                            }
                        )
                    if abs(fps_val - exp_fps) > 0.5:
                        issues.append(
                            {
                                "kategori": "Frame Rate",
                                "masalah": f"FPS aktual {fps_val:.2f} != target {exp_fps}.",
                                "solusi": "Periksa flag -r dan zoompan fps pada render.py.",
                            }
                        )
                    if codec != "h264":
                        issues.append(
                            {
                                "kategori": "Encoding Video",
                                "masalah": f"Codec video '{codec}' bukan H.264.",
                                "solusi": "Gunakan video_codec='libx264' di proyek.json.",
                            }
                        )

                if not a_stream:
                    issues.append(
                        {
                            "kategori": "Sinkronisasi Audio",
                            "masalah": "Stream audio tidak ditemukan di MP4.",
                            "solusi": "Pastikan master_audio.m4a tersedia saat muxing.",
                        }
                    )
                else:
                    a_codec = a_stream.get("codec_name", "")
                    a_sr = int(a_stream.get("sample_rate", 0))
                    exp_sr = int(self.spec.get("audio_sample_rate", 48000))
                    checks.update({"audio_codec": a_codec, "audio_sample_rate": a_sr})
                    if a_codec != "aac" or a_sr != exp_sr:
                        issues.append(
                            {
                                "kategori": "Encoding Audio",
                                "masalah": f"Audio aktual {a_codec}@{a_sr}Hz != target aac@{exp_sr}Hz.",
                                "solusi": "Jalankan ulang audio.py dan render.py.",
                            }
                        )

                if abs(actual_dur - target_dur) > tolerance:
                    issues.append(
                        {
                            "kategori": "Ketepatan Durasi",
                            "masalah": f"Durasi video ({actual_dur:.2f}s) melampaui toleransi target ({target_dur:.2f}s ±{tolerance:.2f}s).",
                            "solusi": "Periksa durasi tiap shot dan padding transisi.",
                        }
                    )

        report = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "status": "PASS" if len(issues) == 0 else "FAIL",
            "final_video_path": str(self.final_video_path),
            "checks": checks,
            "issues": issues,
        }
        self.qc_report_path.parent.mkdir(parents=True, exist_ok=True)
        self.qc_report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        logger.info("Laporan QC (%s) disimpan ke: %s", report["status"], self.qc_report_path)
        return report


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI untuk render.py."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Mesin Rendering Video & Quality Control Otomatis"
    )
    parser.add_argument("--project", required=True, help="Path ke file proyek.json")
    parser.add_argument("--storyboard", default=None, help="Path ke storyboard.json")
    parser.add_argument("--scene", default=None, help="Render satu scene spesifik (mis. SC01)")
    parser.add_argument("--qc-only", action="store_true", help="Jalankan pemeriksaan QC saja")
    args = parser.parse_args(argv)

    project_path = Path(args.project).resolve()
    project_data = json.loads(project_path.read_text(encoding="utf-8"))
    renderer = VideoRenderer(project_path=project_path, project_data=project_data)

    if args.qc_only:
        report = renderer.run_qc()
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 1

    sb_path = (
        Path(args.storyboard).resolve()
        if args.storyboard
        else (renderer.storyboard_dir / "storyboard.json")
    )
    if not sb_path.exists():
        logger.error("storyboard.json tidak ditemukan di %s.", sb_path)
        return 1
    storyboard = json.loads(sb_path.read_text(encoding="utf-8"))

    if args.scene:
        out_scene = renderer.render_scene(storyboard, args.scene)
        print(json.dumps({"status": "ok", "scene_video": str(out_scene)}, indent=2))
        return 0

    final_mp4 = renderer.render_full_project(storyboard)
    report = renderer.run_qc()
    print(
        json.dumps(
            {
                "status": report["status"],
                "final_video": str(final_mp4),
                "qc_report": str(renderer.qc_report_path),
                "checks": report["checks"],
                "issues": report["issues"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
