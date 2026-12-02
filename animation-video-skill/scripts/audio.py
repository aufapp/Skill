#!/usr/bin/env python3
"""Modul audio.py — Manajemen Narasi, Dialog, Musik Latar, SFX, Ambient, dan Mixing.

Bertanggung jawab menyusun rencana audio (audio_plan.json), mengekspor naskah
sulih suara untuk sistem TTS/aktor eksternal (ExternalAudioAdapter), mensintesis
stem dummy 48kHz stereo bila aset audio produksi belum tersedia, menerapkan
fade-in/fade-out serta audio ducking musik di bawah narasi, dan menghasilkan
master_audio.m4a (AAC 48 kHz) via FFmpeg.
"""

from __future__ import annotations

import argparse
import array
import json
import logging
import math
import shutil
import subprocess
import sys
import wave
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("animation_skill.audio")


class ExternalAudioAdapter(ABC):
    """Antarmuka adapter untuk integrasi TTS / generator musik & SFX eksternal."""

    @abstractmethod
    def export_voice_jobs(
        self,
        timeline: dict[str, Any],
        audio_cfg: dict[str, Any],
        output_dir: Path,
    ) -> Path:
        """Mengekspor daftar job narasi/dialog untuk layanan TTS atau rekaman suara."""


class VoiceScriptExportAdapter(ExternalAudioAdapter):
    """Adapter standar yang mengekspor naskah dubbing/TTS terstruktur dalam JSON."""

    def export_voice_jobs(
        self,
        timeline: dict[str, Any],
        audio_cfg: dict[str, Any],
        output_dir: Path,
    ) -> Path:
        """Menulis voiceover_script.json berisi cue waktu dan target file audio per shot."""
        output_dir.mkdir(parents=True, exist_ok=True)
        jobs: list[dict[str, Any]] = []
        for scene in timeline.get("scenes", []):
            for shot in scene.get("shots", []):
                teks = str(shot.get("teks", "")).strip()
                if not teks:
                    continue
                pembicara = shot.get("pembicara", "narator")
                jobs.append(
                    {
                        "shot_id": shot["shot_id"],
                        "pembicara": pembicara,
                        "voice_profile": (
                            audio_cfg.get("narator_voice", "pria_indonesia_hangat_tenang")
                            if pembicara == "narator"
                            else f"karakter_{pembicara}"
                        ),
                        "start_sec": shot["start"],
                        "end_sec": shot["end"],
                        "jeda_awal": shot.get("jeda_awal", 0.2),
                        "jeda_akhir": shot.get("jeda_akhir", 0.3),
                        "teks": teks,
                        "target_audio_path": f"narration/{shot['shot_id']}.wav",
                    }
                )
        out_path = output_dir / "voiceover_script.json"
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_id": timeline.get("project_id", ""),
            "kecepatan_narasi_wpm": audio_cfg.get("kecepatan_narasi_wpm", 135),
            "total_voice_cues": len(jobs),
            "jobs": jobs,
        }
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Naskah voiceover diekspor ke: %s (%d cue)", out_path, len(jobs))
        return out_path


def _db_to_gain(db: float) -> float:
    """Mengonversi nilai dB ke faktor amplitudo linear."""
    return 10.0 ** (db / 20.0)


def _decode_audio_to_stereo_f32(
    src_path: Path, sample_rate: int = 48000
) -> tuple[list[float], list[float]]:
    """Membaca file audio apa pun (WAV/MP3/M4A/OGG) menjadi kanal L/R float [-1, 1]."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("FFmpeg diperlukan untuk mendekode aset audio.")

    cmd = [
        ffmpeg_bin,
        "-v",
        "quiet",
        "-i",
        str(src_path),
        "-f",
        "s16le",
        "-acodec",
        "pcm_s16le",
        "-ac",
        "2",
        "-ar",
        str(sample_rate),
        "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True, check=True)
    samples = array.array("h")
    samples.frombytes(res.stdout)
    left = [samples[i] / 32768.0 for i in range(0, len(samples), 2)]
    right = [samples[i + 1] / 32768.0 for i in range(0, len(samples), 2)]
    return left, right


def _write_stereo_wav(
    out_path: Path,
    left: list[float],
    right: list[float],
    sample_rate: int = 48000,
) -> None:
    """Menulis buffer float stereo [-1, 1] ke file WAV PCM 16-bit."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    interleaved = array.array("h")
    for l_val, r_val in zip(left, right):
        l_clamped = max(-0.98, min(0.98, l_val))
        r_clamped = max(-0.98, min(0.98, r_val))
        interleaved.append(int(l_clamped * 32767.0))
        interleaved.append(int(r_clamped * 32767.0))

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(interleaved.tobytes())


def _synth_ambient_bed(total_sec: float, sample_rate: int, gain: float) -> tuple[list[float], list[float]]:
    """Mensintesis suara malam kampung lembut (jangkrik berirama halus + pad angin hangat)."""
    n_samples = max(1, int(round(total_sec * sample_rate)))
    left = [0.0] * n_samples
    right = [0.0] * n_samples
    two_pi = 2.0 * math.pi

    for i in range(n_samples):
        t = i / sample_rate
        # Pad angin malam frekuensi rendah yang sangat halus
        wind = 0.08 * math.sin(two_pi * 110.0 * t) * (0.6 + 0.4 * math.sin(two_pi * 0.23 * t))
        # Pulsa jangkrik malam lembut tiap ~2.4 detik
        cycle = t % 2.4
        cricket = 0.0
        if 0.2 < cycle < 0.55:
            env = math.sin(math.pi * (cycle - 0.2) / 0.35)
            pulse = 0.5 + 0.5 * math.sin(two_pi * 18.0 * t)
            cricket = 0.12 * env * pulse * math.sin(two_pi * 3850.0 * t)
        val = (wind + cricket) * gain
        left[i] = val
        right[i] = val * 0.96
    return left, right


def _synth_bgm_pad(
    total_sec: float,
    sample_rate: int,
    gain: float,
    fade_in: float,
    fade_out: float,
) -> tuple[list[float], list[float]]:
    """Mensintesis musik latar piano/pad minimalis minor-ke-mayor bergaya Horor Hangat."""
    n_samples = max(1, int(round(total_sec * sample_rate)))
    left = [0.0] * n_samples
    right = [0.0] * n_samples
    two_pi = 2.0 * math.pi

    # Progresi lembut: Am (awal) -> F -> Dm -> C hangat (akhir)
    chords_minor = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63)]
    chords_warm = [(261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]

    for i in range(n_samples):
        t = i / sample_rate
        progress = t / max(0.01, total_sec)
        chord_set = chords_warm if progress > 0.68 else chords_minor
        chord_idx = int(t / 4.0) % len(chord_set)
        f1, f2, f3 = chord_set[chord_idx]
        bar_t = t % 4.0
        note_env = min(1.0, bar_t / 0.35) * math.exp(-0.55 * bar_t)

        tone = (
            0.45 * math.sin(two_pi * f1 * t)
            + 0.32 * math.sin(two_pi * f2 * t)
            + 0.23 * math.sin(two_pi * f3 * t)
        )
        env = 1.0
        if fade_in > 0 and t < fade_in:
            env *= t / fade_in
        if fade_out > 0 and t > total_sec - fade_out:
            env *= max(0.0, (total_sec - t) / fade_out)
        val = tone * note_env * env * gain * 0.55
        left[i] = val
        right[i] = val
    return left, right


def _overlay_soft_cue(
    left: list[float],
    right: list[float],
    start_sec: float,
    dur_sec: float,
    freq: float,
    gain: float,
    sample_rate: int,
) -> None:
    """Menempatkan nada lembut (placeholder voice cadence atau SFX) pada rentang waktu."""
    start_idx = max(0, int(round(start_sec * sample_rate)))
    end_idx = min(len(left), int(round((start_sec + dur_sec) * sample_rate)))
    two_pi = 2.0 * math.pi
    span = max(1, end_idx - start_idx)
    for idx in range(start_idx, end_idx):
        rel = (idx - start_idx) / span
        env = math.sin(math.pi * rel)
        val = (
            0.65 * math.sin(two_pi * freq * (idx / sample_rate))
            + 0.35 * math.sin(two_pi * (freq * 1.5) * (idx / sample_rate))
        ) * env * gain * 0.22
        left[idx] += val
        right[idx] += val


def _mix_clip_into_buffer(
    buf_l: list[float],
    buf_r: list[float],
    clip_l: list[float],
    clip_r: list[float],
    offset_sec: float,
    gain: float,
    sample_rate: int,
    max_dur_sec: float | None = None,
) -> None:
    """Menggabungkan klip audio eksternal ke buffer master pada offset tertentu."""
    start_idx = max(0, int(round(offset_sec * sample_rate)))
    limit = len(clip_l)
    if max_dur_sec is not None:
        limit = min(limit, int(round(max_dur_sec * sample_rate)))
    fade_samples = min(int(0.03 * sample_rate), max(1, limit // 8))
    for i in range(limit):
        target = start_idx + i
        if target >= len(buf_l):
            break
        env = 1.0
        if i < fade_samples:
            env = i / fade_samples
        elif i > limit - fade_samples:
            env = max(0.0, (limit - i) / fade_samples)
        buf_l[target] += clip_l[i] * gain * env
        buf_r[target] += clip_r[i] * gain * env


class AudioMixer:
    """Pengelola rencana audio, sinkronisasi timeline, ducking, dan mixing final."""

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
        self.audio_out_dir = self.output_root / out_cfg.get("audio_mix", "audio")
        self.audio_assets_dir = self.assets_dir / "audio"

    def _find_real_audio(self, subfolder: str, base_name: str) -> Path | None:
        """Mencari file audio nyata di folder assets/audio/<subfolder>/<base_name>.*."""
        for ext in (".wav", ".mp3", ".m4a", ".ogg", ".flac"):
            candidate = self.audio_assets_dir / subfolder / f"{base_name}{ext}"
            if candidate.exists():
                return candidate
        return None

    def build_audio_plan(
        self, storyboard: dict[str, Any], timeline: dict[str, Any]
    ) -> dict[str, Any]:
        """Menyusun jadwal detail seluruh track narasi, SFX, ambient, dan BGM."""
        audio_cfg = self.project_data.get("konfigurasi_audio", {})
        tl_shot_map: dict[str, dict[str, Any]] = {}
        for sc in timeline.get("scenes", []):
            for sh in sc.get("shots", []):
                tl_shot_map[sh["shot_id"]] = sh

        voice_tracks: list[dict[str, Any]] = []
        sfx_tracks: list[dict[str, Any]] = []
        duck_windows: list[tuple[float, float]] = []

        for sc in storyboard.get("scenes", []):
            for sh in sc.get("shots", []):
                shid = sh["shot_id"]
                tl_sh = tl_shot_map.get(shid, {})
                start = float(tl_sh.get("start", 0.0))
                dur = float(sh.get("durasi", 3.0))
                dn = sh.get("dialog_atau_narasi", {})
                teks = str(dn.get("teks", "")).strip()

                if teks:
                    jeda_a = float(dn.get("jeda_awal", 0.2))
                    jeda_b = float(dn.get("jeda_akhir", 0.25))
                    v_start = start + min(jeda_a, dur * 0.25)
                    v_dur = max(0.5, dur - jeda_a - jeda_b)
                    real_voice = self._find_real_audio("narration", shid)
                    voice_tracks.append(
                        {
                            "shot_id": shid,
                            "pembicara": dn.get("pembicara", "narator"),
                            "start_sec": round(v_start, 3),
                            "durasi_sec": round(v_dur, 3),
                            "volume_db": -3.0,
                            "source_file": str(real_voice) if real_voice else None,
                        }
                    )
                    duck_windows.append((round(v_start, 3), round(v_start + v_dur, 3)))

                for sfx in sh.get("sound_effect", []):
                    sfx_id = sfx.get("id", "sfx_generic")
                    sfx_start = start + float(sfx.get("mulai_offset", 0.0))
                    sfx_dur = float(sfx.get("durasi", 1.5))
                    real_sfx = self._find_real_audio("sfx", sfx_id)
                    sfx_tracks.append(
                        {
                            "sfx_id": sfx_id,
                            "shot_id": shid,
                            "start_sec": round(sfx_start, 3),
                            "durasi_sec": round(sfx_dur, 3),
                            "volume_db": float(sfx.get("volume_db", -14.0)),
                            "source_file": str(real_sfx) if real_sfx else None,
                        }
                    )

        amb_cfg = audio_cfg.get("ambient_default", {})
        bgm_cfg = audio_cfg.get("musik_default", {})
        real_amb = self._find_real_audio("ambient", amb_cfg.get("id", "amb_default"))
        real_bgm = self._find_real_audio("music", bgm_cfg.get("id", "bgm_default"))

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_id": timeline.get("project_id", ""),
            "total_durasi_detik": timeline.get("total_durasi_detik", 0.0),
            "sample_rate": int(
                self.project_data.get("spesifikasi_video", {}).get("audio_sample_rate", 48000)
            ),
            "ambient": {
                **amb_cfg,
                "source_file": str(real_amb) if real_amb else None,
            },
            "musik_latar": {
                **bgm_cfg,
                "source_file": str(real_bgm) if real_bgm else None,
                "duck_windows": duck_windows,
            },
            "voice_tracks": voice_tracks,
            "sfx_tracks": sfx_tracks,
        }

    def mix_master_audio(
        self,
        storyboard: dict[str, Any],
        timeline: dict[str, Any],
        use_dummy_fallback: bool = True,
    ) -> tuple[Path, Path, Path]:
        """Menggabungkan seluruh track audio menjadi master_audio.wav dan master_audio.m4a."""
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise RuntimeError("FFmpeg tidak ditemukan di PATH. Tidak dapat melakukan mixing audio.")

        self.audio_out_dir.mkdir(parents=True, exist_ok=True)
        plan = self.build_audio_plan(storyboard, timeline)
        plan_path = self.audio_out_dir / "audio_plan.json"
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")

        # Ekspor skrip voiceover untuk adapter TTS / pengisi suara
        VoiceScriptExportAdapter().export_voice_jobs(
            timeline=timeline,
            audio_cfg=self.project_data.get("konfigurasi_audio", {}),
            output_dir=self.audio_out_dir,
        )

        sr = int(plan["sample_rate"])
        total_sec = max(1.0, float(plan["total_durasi_detik"]))
        n_samples = int(round(total_sec * sr))

        # 1. Ambient bed
        amb = plan["ambient"]
        amb_gain = _db_to_gain(float(amb.get("volume_db", -21.0)))
        if amb.get("source_file"):
            cl, cr = _decode_audio_to_stereo_f32(Path(amb["source_file"]), sr)
            amb_l, amb_r = [0.0] * n_samples, [0.0] * n_samples
            _mix_clip_into_buffer(amb_l, amb_r, cl, cr, 0.0, amb_gain, sr, total_sec)
        elif use_dummy_fallback:
            amb_l, amb_r = _synth_ambient_bed(total_sec, sr, amb_gain)
        else:
            amb_l, amb_r = [0.0] * n_samples, [0.0] * n_samples

        # 2. Musik latar + ducking di bawah narasi
        bgm = plan["musik_latar"]
        bgm_gain = _db_to_gain(float(bgm.get("volume_db", -19.0)))
        duck_factor = _db_to_gain(float(bgm.get("ducking_db", -6.0)))
        if bgm.get("source_file"):
            cl, cr = _decode_audio_to_stereo_f32(Path(bgm["source_file"]), sr)
            bgm_l, bgm_r = [0.0] * n_samples, [0.0] * n_samples
            _mix_clip_into_buffer(bgm_l, bgm_r, cl, cr, 0.0, bgm_gain, sr, total_sec)
        elif use_dummy_fallback:
            bgm_l, bgm_r = _synth_bgm_pad(
                total_sec,
                sr,
                bgm_gain,
                float(bgm.get("fade_in_detik", 1.2)),
                float(bgm.get("fade_out_detik", 2.0)),
            )
        else:
            bgm_l, bgm_r = [0.0] * n_samples, [0.0] * n_samples

        # Terapkan envelope ducking pada musik latar saat narasi aktif
        for w_start, w_end in bgm.get("duck_windows", []):
            i0 = max(0, int(round(w_start * sr)))
            i1 = min(n_samples, int(round(w_end * sr)))
            for idx in range(i0, i1):
                bgm_l[idx] *= duck_factor
                bgm_r[idx] *= duck_factor

        # 3. Narasi & dialog + 4. SFX
        voice_l, voice_r = [0.0] * n_samples, [0.0] * n_samples
        for idx, vt in enumerate(plan["voice_tracks"]):
            v_gain = _db_to_gain(float(vt.get("volume_db", -3.0)))
            if vt.get("source_file"):
                cl, cr = _decode_audio_to_stereo_f32(Path(vt["source_file"]), sr)
                _mix_clip_into_buffer(
                    voice_l, voice_r, cl, cr, vt["start_sec"], v_gain, sr, vt["durasi_sec"]
                )
            elif use_dummy_fallback:
                freq = 293.66 if vt["pembicara"] == "narator" else 349.23 + (idx % 3) * 30.0
                _overlay_soft_cue(
                    voice_l,
                    voice_r,
                    vt["start_sec"],
                    min(0.45, vt["durasi_sec"]),
                    freq,
                    v_gain,
                    sr,
                )

        sfx_l, sfx_r = [0.0] * n_samples, [0.0] * n_samples
        for st in plan["sfx_tracks"]:
            s_gain = _db_to_gain(float(st.get("volume_db", -14.0)))
            if st.get("source_file"):
                cl, cr = _decode_audio_to_stereo_f32(Path(st["source_file"]), sr)
                _mix_clip_into_buffer(
                    sfx_l, sfx_r, cl, cr, st["start_sec"], s_gain, sr, st["durasi_sec"]
                )
            elif use_dummy_fallback:
                _overlay_soft_cue(
                    sfx_l,
                    sfx_r,
                    st["start_sec"],
                    min(0.35, st["durasi_sec"]),
                    523.25,
                    s_gain,
                    sr,
                )

        # Gabungkan keempat stem dengan limiter lembut (tanh soft-clip)
        master_l = [math.tanh(amb_l[i] + bgm_l[i] + voice_l[i] + sfx_l[i]) for i in range(n_samples)]
        master_r = [math.tanh(amb_r[i] + bgm_r[i] + voice_r[i] + sfx_r[i]) for i in range(n_samples)]

        master_wav = self.audio_out_dir / "master_audio.wav"
        _write_stereo_wav(master_wav, master_l, master_r, sample_rate=sr)

        master_m4a = self.audio_out_dir / "master_audio.m4a"
        spec = self.project_data.get("spesifikasi_video", {})
        bitrate = spec.get("audio_bitrate", "192k")
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(master_wav),
            "-c:a",
            spec.get("audio_codec", "aac"),
            "-b:a",
            str(bitrate),
            "-ar",
            str(sr),
            "-ac",
            "2",
            str(master_m4a),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not master_m4a.exists():
            raise RuntimeError(f"Gagal mengodekan master_audio.m4a: {res.stderr.strip()}")

        logger.info("Master audio selesai: %s (%.2fs @ %d Hz)", master_m4a, total_sec, sr)
        return plan_path, master_wav, master_m4a


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI untuk audio.py."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Pengelola & Mixer Multi-Track Audio (Narasi, BGM, Ambient, SFX)"
    )
    parser.add_argument("--project", required=True, help="Path ke file proyek.json")
    parser.add_argument("--storyboard", default=None, help="Path ke storyboard.json")
    parser.add_argument("--timeline", default=None, help="Path ke timeline.json")
    parser.add_argument(
        "--no-dummy",
        action="store_true",
        help="Jangan gunakan sintesis dummy bila file audio produksi belum ada",
    )
    args = parser.parse_args(argv)

    project_path = Path(args.project).resolve()
    project_data = json.loads(project_path.read_text(encoding="utf-8"))
    mixer = AudioMixer(project_path=project_path, project_data=project_data)

    out_cfg = project_data.get("struktur_folder_output", {})
    sb_dir = mixer.output_root / out_cfg.get("storyboard", "storyboard")
    sb_path = Path(args.storyboard).resolve() if args.storyboard else (sb_dir / "storyboard.json")
    tl_path = Path(args.timeline).resolve() if args.timeline else (sb_dir / "timeline.json")

    if not sb_path.exists() or not tl_path.exists():
        logger.error("storyboard.json dan timeline.json harus tersedia sebelum mixing audio.")
        return 1

    storyboard = json.loads(sb_path.read_text(encoding="utf-8"))
    timeline = json.loads(tl_path.read_text(encoding="utf-8"))
    plan_path, wav_path, m4a_path = mixer.mix_master_audio(
        storyboard=storyboard,
        timeline=timeline,
        use_dummy_fallback=not args.no_dummy,
    )
    print(
        json.dumps(
            {
                "status": "ok",
                "audio_plan": str(plan_path),
                "master_wav": str(wav_path),
                "master_m4a": str(m4a_path),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
