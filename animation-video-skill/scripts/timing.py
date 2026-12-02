#!/usr/bin/env python3
"""Modul timing.py — Pengaturan Timeline, Durasi, Jeda Dramatis, dan Subtitle.

Bertanggung jawab menghitung waktu mulai/selesai setiap scene dan shot,
menyelaraskan timing dialog/narasi berdasarkan kecepatan bicara (WPM),
mendeteksi konflik timeline (overlap, gap, durasi negatif, deviasi target),
serta menghasilkan subtitle SRT dan ASS bergaya Horor Hangat 9:16.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("animation_skill.timing")


def _format_srt_timestamp(seconds: float) -> str:
    """Memformat detik menjadi timestamp SRT HH:MM:SS,mmm."""
    ms_total = max(0, int(round(seconds * 1000)))
    hours = ms_total // 3_600_000
    minutes = (ms_total % 3_600_000) // 60_000
    secs = (ms_total % 60_000) // 1000
    millis = ms_total % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _format_ass_timestamp(seconds: float) -> str:
    """Memformat detik menjadi timestamp ASS H:MM:SS.cc."""
    cs_total = max(0, int(round(seconds * 100)))
    hours = cs_total // 360_000
    minutes = (cs_total % 360_000) // 6_000
    secs = (cs_total % 6_000) // 100
    centis = cs_total % 100
    return f"{hours:d}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _split_subtitle_chunks(text: str, words_per_chunk: int = 3) -> list[str]:
    """Memecah kalimat narasi/dialog menjadi frasa pendek 2–4 kata seperti video referensi."""
    words = [w for w in text.strip().split() if w]
    if not words:
        return []
    chunks: list[str] = []
    idx = 0
    while idx < len(words):
        chunk = words[idx : idx + words_per_chunk]
        # Hindari sisa 1 kata sendirian di akhir jika kalimat panjang
        if len(words) - (idx + words_per_chunk) == 1 and len(chunk) >= 2:
            chunk = words[idx : idx + words_per_chunk + 1]
            idx += words_per_chunk + 1
        else:
            idx += words_per_chunk
        chunks.append(" ".join(chunk))
    return chunks


def _hex_to_ass_bgr(hex_color: str, fallback: str = "&H00FFFFFF") -> str:
    """Mengonversi warna #RRGGBB ke format ASS &H00BBGGRR."""
    raw = hex_color.strip().lstrip("#")
    if len(raw) == 6 and all(c in "0123456789abcdefABCDEF" for c in raw):
        rr, gg, bb = raw[0:2], raw[2:4], raw[4:6]
        return f"&H00{bb}{gg}{rr}".upper()
    return fallback


class TimelineManager:
    """Pengelola kalkulasi timeline, validasi durasi, dan pembuatan subtitle."""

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

    def build_timeline(self, storyboard: dict[str, Any]) -> dict[str, Any]:
        """Menghitung timeline penuh dan memvalidasi seluruh potensi konflik waktu."""
        audio_cfg = self.project_data.get("konfigurasi_audio", {})
        wpm = float(audio_cfg.get("kecepatan_narasi_wpm", 135))
        words_per_sec = max(1.2, wpm / 60.0)

        spec = self.project_data.get("spesifikasi_video", {})
        target_dur = float(spec.get("target_durasi_detik", 0.0))
        tolerance = float(
            self.project_data.get("pengaturan_rendering", {}).get(
                "batas_toleransi_durasi_detik", 2.5
            )
        )

        cursor = 0.0
        timeline_scenes: list[dict[str, Any]] = []
        subtitle_events: list[dict[str, Any]] = []
        conflicts: list[str] = []
        warnings: list[str] = []

        for scene in storyboard.get("scenes", []):
            scene_start = cursor
            scene_shots: list[dict[str, Any]] = []

            for shot in scene.get("shots", []):
                shid = shot["shot_id"]
                dur = float(shot.get("durasi", 0.0))
                if dur <= 0:
                    conflicts.append(f"Shot '{shid}' memiliki durasi tidak valid: {dur}s.")
                    continue

                shot_start = round(cursor, 3)
                shot_end = round(cursor + dur, 3)
                dn = shot.get("dialog_atau_narasi", {})
                teks = str(dn.get("teks", "")).strip()
                jeda_awal = float(dn.get("jeda_awal", 0.15))
                jeda_akhir = float(dn.get("jeda_akhir", 0.25))

                available_speech_window = max(0.0, dur - jeda_awal - jeda_akhir)
                word_count = len(teks.split()) if teks else 0
                estimated_speech_sec = round(word_count / words_per_sec, 3) if word_count else 0.0

                if teks and estimated_speech_sec > available_speech_window + 0.6:
                    warnings.append(
                        f"Shot '{shid}': estimasi ucap ({estimated_speech_sec:.2f}s) "
                        f"melebihi jendela bicara ({available_speech_window:.2f}s); "
                        f"pertimbangkan memperpanjang durasi shot atau meringkas teks."
                    )

                # Validasi SFX terhadap durasi shot
                for sfx in shot.get("sound_effect", []):
                    sfx_start = float(sfx.get("mulai_offset", 0.0))
                    sfx_dur = float(sfx.get("durasi", 0.0))
                    if sfx_start < 0:
                        conflicts.append(
                            f"Shot '{shid}': SFX '{sfx.get('id')}' memiliki mulai_offset negatif."
                        )
                    if sfx_start + sfx_dur > dur + 0.5:
                        warnings.append(
                            f"Shot '{shid}': SFX '{sfx.get('id')}' berakhir sedikit melewati batas shot."
                        )

                # Buat segmen subtitle berirama pendek
                if teks:
                    speech_start = shot_start + min(jeda_awal, dur * 0.25)
                    speech_end = max(speech_start + 0.4, shot_end - min(jeda_akhir, dur * 0.25))
                    chunks = _split_subtitle_chunks(teks, words_per_chunk=3)
                    total_chars = max(1, sum(len(c) for c in chunks))
                    sub_cursor = speech_start
                    speech_span = max(0.4, speech_end - speech_start)
                    for idx, chunk in enumerate(chunks):
                        weight = len(chunk) / total_chars
                        c_dur = speech_span * weight
                        c_end = speech_end if idx == len(chunks) - 1 else min(speech_end, sub_cursor + c_dur)
                        subtitle_events.append(
                            {
                                "index": len(subtitle_events) + 1,
                                "shot_id": shid,
                                "pembicara": dn.get("pembicara", "narator"),
                                "start": round(sub_cursor, 3),
                                "end": round(c_end, 3),
                                "text": chunk,
                            }
                        )
                        sub_cursor = c_end

                scene_shots.append(
                    {
                        "shot_id": shid,
                        "scene_id": scene["scene_id"],
                        "start": shot_start,
                        "end": shot_end,
                        "durasi": round(dur, 3),
                        "jeda_awal": jeda_awal,
                        "jeda_akhir": jeda_akhir,
                        "estimasi_ucap_detik": estimated_speech_sec,
                        "teks": teks,
                        "pembicara": dn.get("pembicara", "narator"),
                        "transisi_berikutnya": shot.get("transisi_berikutnya", {}),
                    }
                )
                cursor = shot_end

            timeline_scenes.append(
                {
                    "scene_id": scene["scene_id"],
                    "start": round(scene_start, 3),
                    "end": round(cursor, 3),
                    "durasi": round(cursor - scene_start, 3),
                    "shots": scene_shots,
                }
            )

        total_dur = round(cursor, 3)
        if target_dur > 0 and abs(total_dur - target_dur) > tolerance:
            conflicts.append(
                f"Total durasi timeline ({total_dur:.2f}s) berbeda dari target "
                f"({target_dur:.2f}s) melebihi toleransi ±{tolerance:.2f}s."
            )

        # Cek overlap antar subtitle
        for i in range(1, len(subtitle_events)):
            prev = subtitle_events[i - 1]
            curr = subtitle_events[i]
            if curr["start"] < prev["start"]:
                conflicts.append(
                    f"Konflik urutan subtitle antara indeks {prev['index']} dan {curr['index']}."
                )

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_id": storyboard.get("project_id", ""),
            "target_durasi_detik": target_dur,
            "total_durasi_detik": total_dur,
            "toleransi_detik": tolerance,
            "valid": len(conflicts) == 0,
            "conflicts": conflicts,
            "warnings": warnings,
            "scenes": timeline_scenes,
            "subtitles": subtitle_events,
        }

    def export_timeline_and_subtitles(
        self, storyboard: dict[str, Any]
    ) -> tuple[Path, Path, Path, dict[str, Any]]:
        """Menulis timeline.json, subtitles.srt, dan subtitles.ass."""
        self.storyboard_dir.mkdir(parents=True, exist_ok=True)
        timeline = self.build_timeline(storyboard)

        tl_path = self.storyboard_dir / "timeline.json"
        tl_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")

        # Tulis SRT
        srt_lines: list[str] = []
        for sub in timeline["subtitles"]:
            srt_lines.extend(
                [
                    str(sub["index"]),
                    f"{_format_srt_timestamp(sub['start'])} --> {_format_srt_timestamp(sub['end'])}",
                    sub["text"],
                    "",
                ]
            )
        srt_path = self.storyboard_dir / "subtitles.srt"
        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        # Tulis ASS bergaya Horor Hangat 9:16
        spec = self.project_data.get("spesifikasi_video", {})
        res_x = int(spec.get("lebar", 1080))
        res_y = int(spec.get("tinggi", 1920))
        sub_cfg = self.project_data.get("konfigurasi_audio", {}).get("subtitle", {})
        font_size = int(sub_cfg.get("ukuran_font", 56))
        outline_px = int(sub_cfg.get("outline_px", 4))
        pos_pct = float(sub_cfg.get("posisi_vertikal_persen", 72))
        margin_v = max(40, int(res_y * (100.0 - pos_pct) / 100.0))
        primary_col = _hex_to_ass_bgr(sub_cfg.get("warna_utama", "#FFFFFF"), "&H00FFFFFF")
        highlight_col = _hex_to_ass_bgr(sub_cfg.get("warna_sorot", "#F5C443"), "&H0043C4F5")

        ass_header = [
            "[Script Info]",
            f"Title: {storyboard.get('judul', 'Animation')}",
            "ScriptType: v4.00+",
            f"PlayResX: {res_x}",
            f"PlayResY: {res_y}",
            "WrapStyle: 0",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Default,Noto Sans,{font_size},{primary_col},{highlight_col},&H00081014,&H80000000,-1,0,0,0,100,100,0,0,1,{outline_px},2,2,60,60,{margin_v},1",
            f"Style: DialogHighlight,Noto Sans,{font_size},{highlight_col},{primary_col},&H00081014,&H80000000,-1,0,0,0,100,100,0,0,1,{outline_px},2,2,60,60,{margin_v},1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
        for sub in timeline["subtitles"]:
            style = "Default" if sub["pembicara"] == "narator" else "DialogHighlight"
            txt = sub["text"].replace("\n", "\\N")
            ass_header.append(
                f"Dialogue: 0,{_format_ass_timestamp(sub['start'])},{_format_ass_timestamp(sub['end'])},{style},,0,0,0,,{txt}"
            )
        ass_path = self.storyboard_dir / "subtitles.ass"
        ass_path.write_text("\n".join(ass_header), encoding="utf-8")

        logger.info(
            "Timeline (%.2fs) & subtitle (%d baris) diekspor ke %s",
            timeline["total_durasi_detik"],
            len(timeline["subtitles"]),
            self.storyboard_dir,
        )
        return tl_path, srt_path, ass_path, timeline


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI untuk timing.py."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(description="Pengelola Timeline & Subtitle Sinkron")
    parser.add_argument("--project", required=True, help="Path ke file proyek.json")
    parser.add_argument("--storyboard", default=None, help="Path ke storyboard.json")
    args = parser.parse_args(argv)

    project_path = Path(args.project).resolve()
    project_data = json.loads(project_path.read_text(encoding="utf-8"))
    tm = TimelineManager(project_path=project_path, project_data=project_data)

    sb_path = (
        Path(args.storyboard).resolve()
        if args.storyboard
        else (tm.storyboard_dir / "storyboard.json")
    )
    if not sb_path.exists():
        logger.error("storyboard.json belum ada di %s. Jalankan scenes.py terlebih dahulu.", sb_path)
        return 1
    storyboard = json.loads(sb_path.read_text(encoding="utf-8"))

    tl_path, srt_path, ass_path, timeline = tm.export_timeline_and_subtitles(storyboard)
    print(
        json.dumps(
            {
                "status": "ok" if timeline["valid"] else "conflict",
                "timeline_json": str(tl_path),
                "subtitles_srt": str(srt_path),
                "subtitles_ass": str(ass_path),
                "total_durasi_detik": timeline["total_durasi_detik"],
                "conflicts": timeline["conflicts"],
                "warnings": timeline["warnings"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if timeline["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
