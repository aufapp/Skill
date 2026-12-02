---
name: animation-video-skill
description: >-
  Sistem produksi video animasi vertikal (9:16) bergaya 2D Cut-Out Horor Hangat
  Nusantara berdasarkan analisis video referensi Ayunan Jam Dua. Mengatur alur
  kerja end-to-end dari ide cerita, naskah, storyboard, konsistensi karakter &
  lokasi, timeline, multi-track audio, hingga rendering MP4 dan Quality Control.
---

# Skill Produksi Video Animasi — Gaya *Horor Hangat 2D Nusantara*

## 1. Identitas & Tujuan Skill

Skill ini adalah paket produksi video animasi modular yang dirancang untuk mereplikasi identitas visual, gaya karakter, tata kamera, atmosfer audio, serta ritme penyuntingan dari video referensi **`Ayunan Jam Dua | Ayunan di Rumah Kosong Berayun Sendiri (Horor Hangat)`** (`720x1280` preview / `1080x1920` standar produksi, `9:16`, `30 FPS`, durasi referensi `174.9s`).

**Tujuan Utama**:
1. Menghasilkan video animasi cerita baru dengan gaya visual dan atmosfer emosional yang konsisten dengan referensi (*misterius, melankolis, hangat, dan manusiawi*).
2. Menjamin konsistensi desain karakter, lokasi, dan properti dari shot pertama hingga shot terakhir menggunakan *Visual Bible*, *Asset ID*, dan injeksi prompt terkunci.
3. Memisahkan secara tegas antara **generasi aset AI/ilustrasi eksternal** (gambar, video animasi, sulih suara) dan **pengolahan, sinkronisasi timeline, mixing audio, rendering, serta Quality Control** berbasis Python 3.11+ dan FFmpeg.

---

## 2. Kemampuan Skill

- Mengubah ide cerita menjadi struktur **5 Babak Horor Hangat** (*Hook Misteri -> Rutinitas & Investigasi -> Backstory Tragedi -> Konfrontasi & Klimaks Emosional -> Resolusi Hangat*).
- Membagi cerita menjadi scene dan shot teknis terstandar (`scenes.py`).
- Mengunci identitas visual karakter dan lokasi ke dalam prompt AI eksternal (`scenes.py` + `galeri.py`).
- Menghitung durasi shot, jeda dramatis, kecepatan ucap WPM, dan subtitle ritmis frasa pendek (`timing.py`).
- Mengelola narasi, dialog, musik latar dengan *ducking*, ambient malam, dan SFX (`audio.py`).
- Merender klip per shot dengan gerakan kamera halus (*Ken Burns*), transisi (*cross-dissolve*, *fade-black*, *hard cut*), burn-in subtitle, dan validasi QC FFprobe (`render.py`).
- Mengorkestrasi seluruh pipeline melalui satu CLI (`praza.py`) dan menyediakan 3 template proyek siap pakai.

---

## 3. Analisis Teknis Video Referensi (Standar Visual Utama)

Seluruh pedoman di bawah ini diturunkan langsung dari observasi video referensi *Ayunan Jam Dua*:

### 3.1 Observasi Fakta Visual & Audio Referensi
1. **Gaya Ilustrasi & Animasi**:
   - **2D Digital Cut-Out / Vector Puppet Motion Graphics** dengan garis tepi (*outline*) hitam bersih konsisten (`~2–4 px`), *cel-shading* minimal yang lembut, serta kedalaman ruang **2.5D Layer Parallax** (lapisan pagar/rumput depan, karakter & teras di tengah, rumah tetangga/pohon kelapa/langit berbintang di latar).
2. **Desain & Proporsi Karakter**:
   - **Tubuh kapsul membulat (*chibi-capsule*)**: bahu membulat, lengan pendek menempel di sisi torso, rasio kepala besar (`~40–45%` tinggi badan total).
   - **Wajah**: mata besar bulat/oval dengan **dua titik kilau putih**, alis tebal ekspresif, hidung oval/memanjang tumpul pada karakter lansia, mulut sederhana berbentuk oval/lengkung, serta tetesan air mata bening berkilau.
   - **Ciri Ikonik Terkunci**: Setiap karakter memiliki penanda siluet yang langsung dikenali (contoh referensi: kupluk merah bata & tas selempang Pak Sobri; kacamata bulat besar, syal cyan, dan **pensil terselip di cepol rambut** milik Rana; kebaya putih-abu semi-transparan dan bunga melati di sanggul Mbok Rukni).
   - **Aturan Visual Arwah (*Horor Hangat*)**: Tidak berwujud monster/gore; sosok arwah dirender **semi-transparan (`55%–70% opacity`)** dengan **pendaran lembut (*outer white/pale-blue glow*)** sehingga papan kayu atau latar di belakangnya tetap tembus terlihat.
3. **Desain Lingkungan & Palet Warna**:
   - Latar kampung/perumahan malam Indonesia otentik: dinding papan kayu vertikal pudar, pagar kayu lapuk tidak rata, kaca jendela pecah, jalan berubin semen, pohon kelapa siluet, bulan sabit tipis & bintang kecil.
   - **Palet Inti**:
     - Langit & bayangan malam: *Midnight Teal* (`#0B1D26` – `#1B3B48`)
     - Bangunan tua: *Desaturated Dusty Sage* (`#5E7878` – `#7A9491`) & *Weathered Wood* (`#4E3E30`)
     - Cahaya praktis & partikel kunang-kunang: *Warm Amber Glow* (`#F4C87A`)
     - Sorot subtitle: *Golden Yellow* (`#F5C443`) pada teks putih tebal ber-outline hitam gelap.
4. **Sinematografi & Penyuntingan**:
   - Rasio vertikal `9:16` (`1080x1920` standar produksi; `720x1280` pada file referensi), `30 FPS`.
   - Dominan *Wide Establishing Shot*, *Three-Quarter Porch Shot*, *Medium Two-Shot*, *Close-Up Emosional*, dan *Insert Shot* (jam dinding, buku hitungan tally mark).
   - Gerakan kamera tenang & mengalir: *slow push-in*, *slow pull-out*, *gentle pan*, tanpa *shaky cam* agresif.
   - Zona sepertiga bawah (`~72%` vertikal) dijaga tetap bersih untuk subtitle frasa pendek (`2–4 kata` per kemunculan).
5. **Audio & Ritme Cerita**:
   - Narasi tutur Indonesia kasual-hangat (`130–145 WPM`), ambient jangkrik malam konstan volume rendah, SFX halus presisi (derit kayu, detak jam, langkah, isak pelan), dan musik piano/petikan minor yang bertransisi ke progresi mayor hangat saat klimaks haru.

### 3.2 Asumsi Teknis Produksi (Transparansi)
> **ASUMSI**: Karena file proyek sumber asli video referensi tidak disertakan, metode rigging awal (apakah layer vektor digambar di Illustrator/Procreate lalu di-tween di After Effects/Live2D) dicatat sebagai asumsi teknis. Paket skill ini mereplikasi hasil akhirnya secara operasional melalui kombinasi **generasi aset visual terstandar** + **motion compositing & rendering FFmpeg**.

---

## 4. Aturan Konsistensi Karakter, Lokasi, dan Properti

1. **Jangan Mengubah Wajah & Proporsi**: Setiap `char_id` wajib memiliki `fitur_wajah_kunci` dan `proporsi_tubuh` di `proyek.json`. `scenes.py` otomatis menyuntikkannya ke setiap prompt shot.
2. **Kunci Pakaian & Aksesori**: Atribut `pakaian_dikunci` dan `aksesori_ikonik` tidak boleh berubah antar-scene kecuali ada alasan naratif eksplisit (seperti Pak Sobri melepas kupluknya saat duduk menangis di sebelah Mbok Rukni, yang ditulis jelas di `aksi` dan `negative_prompt`).
3. **Kunci Lokasi & Tata Letak Properti**: `loc_id` menyimpan `deskripsi_arsitektur`, `properti_kunci`, dan `lighting`. Properti di kiri/kanan pintu tidak boleh berpindah sisi secara acak antar-shot (*180-degree continuity rule*).
4. **Validasi Otomatis**: `galeri.py` memblokir pipeline bila ditemukan shot yang memakai `char_id` atau `loc_id` yang belum terdaftar atau belum memiliki atribut konsistensi lengkap.

---

## 5. Standar Output Video & Spesifikasi Default

Pengaturan bawaan pada seluruh template `proyek.json` (dapat disesuaikan per proyek):
- **Aspect Ratio**: `9:16`
- **Resolusi**: `1080 x 1920`
- **Frame Rate**: `30 FPS`
- **Format**: `MP4`
- **Video Codec**: `H.264` (`libx264`, `yuv420p`, `CRF 20`)
- **Audio Codec**: `AAC` (`48000 Hz`, stereo, `192 kbps`)

---

## 6. Alur Kerja Produksi 15 Tahap

```text
1. IDE CERITA          -> Input premis & tema Horor Hangat
2. ANALISIS CERITA     -> Pembagian 5 babak & konflik emosional
3. PENULISAN NASKAH    -> Narasi tutur + dialog kutipan (references/naskah-dan-storyboard.md)
4. STORYBOARD          -> praza.py / scenes.py -> storyboard.json & storyboard.md
5. DESAIN KARAKTER     -> referensi_karakter di proyek.json & assets/characters/
6. DESAIN LINGKUNGAN   -> referensi_lokasi di proyek.json & assets/locations/
7. PEMBUATAN SHOT      -> Spesifikasi 23 field per shot (references/format-adegan.md)
8. GENERASI ASET       -> Ekspor prompt via galeri.py -> generate via AI eksternal -> assets/shots/
9. ANIMASI             -> Klip animasi 2D per shot (.mp4/.png + gerak kamera render.py)
10. TIMELINE           -> timing.py -> timeline.json, subtitles.srt, subtitles.ass
11. AUDIO              -> audio.py -> audio_plan.json, voiceover_script.json, master_audio.m4a
12. VIDEO EDITING      -> render.py -> potong/gabung shot, transisi xfade, burn-in subtitle
13. RENDERING          -> render.py -> encoding final MP4 H.264 + AAC 48kHz
14. QUALITY CONTROL    -> render.py --qc-only / praza.py qc -> qc_report.json (PASS/FAIL)
15. VIDEO FINAL        -> renders/final/<nama_proyek>.mp4 siap tayang
```

---

## 7. Panduan Penggunaan Script Python & Template

Seluruh script dijalankan menggunakan **Python 3.11+** dengan **FFmpeg & FFprobe** tersedia di `PATH`. Tidak memerlukan library pihak ketiga eksternal.

### 7.1 Template Proyek Tersedia
1. `templates/Misteri Kamar Kos No 13/proyek.json` — Horor psikologis & misteri kamar terkunci.
2. `templates/Vila Berhantu/proyek.json` — Horor supernatural & eksplorasi vila berkabut.
3. `templates/Hantu Rumah Kosong/proyek.json` — Horor atmosferik & kesunyian rumah ujung gang.

### 7.2 Menjalankan Orkestrator Utama (`praza.py`)

```bash
# 1. Validasi lingkungan, skema JSON, dan konsistensi karakter/lokasi
python3 scripts/praza.py validate --template "Misteri Kamar Kos No 13"

# 2. Siapkan storyboard, paket prompt AI eksternal, timeline, subtitle, dan audio
python3 scripts/praza.py storyboard --template "Vila Berhantu"

# 3. Jalankan pipeline lengkap dengan aset dummy (untuk uji produksi end-to-end)
python3 scripts/praza.py run --template "Hantu Rumah Kosong" --init-dummy

# 4. Jalankan produksi penuh dengan aset nyata (taruh gambar/video di folder output/<id>/assets/shots/)
python3 scripts/praza.py run --project "templates/Misteri Kamar Kos No 13/proyek.json"

# 5. Render satu scene saja (misal SC01) untuk pratinjau cepat
python3 scripts/praza.py run --template "Misteri Kamar Kos No 13" --init-dummy --scene SC01

# 6. Jalankan ulang pemeriksaan Quality Control
python3 scripts/praza.py qc --template "Misteri Kamar Kos No 13"
```

### 7.3 Menjalankan Modul Secara Mandiri (Modular CLI)

```bash
# Storyboard & prompt konsisten
python3 scripts/scenes.py --project "templates/Vila Berhantu/proyek.json"

# Validasi galeri, ekspor prompt AI eksternal, atau buat dummy frame
python3 scripts/galeri.py --project "templates/Vila Berhantu/proyek.json" --init-dummy --export-prompts

# Kalkulasi timeline, deteksi konflik, & ekspor SRT/ASS
python3 scripts/timing.py --project "templates/Vila Berhantu/proyek.json"

# Mixing multi-track audio (menggunakan file nyata di assets/audio/ atau sintesis fallback 48kHz)
python3 scripts/audio.py --project "templates/Vila Berhantu/proyek.json"

# Rendering penuh + QC otomatis
python3 scripts/render.py --project "templates/Vila Berhantu/proyek.json"
```

---

## 8. Integrasi Aset Eksternal (Pemisahan Tanggung Jawab)

1. **Aset Visual (`galeri.py`)**:
   - Jalankan `praza.py storyboard` untuk menghasilkan `assets/external_generation_prompts.json`.
   - Gunakan prompt tersebut di generator gambar/video AI pilihan (atau studio ilustrasi 2D), lalu simpan hasilnya sebagai `assets/shots/<SHOT_ID>.png` atau `assets/shots/<SHOT_ID>.mp4`, serta referensi di `assets/characters/` dan `assets/locations/`.
2. **Aset Audio (`audio.py`)**:
   - Gunakan `audio/voiceover_script.json` untuk merekam narator/TTS.
   - Letakkan file audio nyata di `assets/audio/narration/<SHOT_ID>.wav`, `assets/audio/sfx/<SFX_ID>.wav`, `assets/audio/music/<TRACK_ID>.wav`, dan `assets/audio/ambient/<AMB_ID>.wav`.
   - Saat file nyata tersedia, `audio.py` otomatis memakainya; jika belum tersedia dan mode dummy aktif, sistem mensintesis trek cadangan 48 kHz agar timeline tetap dapat diuji.

---

## 9. Validasi & Penanganan Kesalahan (Quality Control)

Sebelum video final dinyatakan selesai, `render.py` (`run_qc`) memeriksa:
- **Kelengkapan aset**: `missing_count == 0` pada `galeri_manifest.json`.
- **Konsistensi**: Semua `char_id` & `loc_id` valid dan atribut kunci terisi.
- **Timeline**: Tidak ada overlap, gap, atau selisih durasi melampaui `batas_toleransi_durasi_detik`.
- **Integritas Video (`ffprobe`)**: Resolusi tepat (`1080x1920`), `30 FPS`, video codec `h264`, audio codec `aac` pada `48000 Hz`, ukuran file > 0 byte.

Jika terjadi kegagalan (`status: "FAIL"`), periksa `qc_report.json` bagian `issues` yang berisi kategori masalah, penyebab spesifik, dan langkah perbaikan langsung.

---

## 10. Contoh Workflow Cepat (Dari Ide Cerita ke Video Final)

1. Gandakan salah satu template di `templates/` ke folder proyek baru (mis. `proyek_baru/proyek.json`).
2. Isi `judul`, `premis`, `referensi_karakter`, `referensi_lokasi`, dan `konfigurasi_scene` sesuai `references/naskah-dan-storyboard.md` dan `references/format-adegan.md`.
3. Jalankan `python3 scripts/praza.py validate --project proyek_baru/proyek.json` untuk memastikan tidak ada kesalahan skema atau konsistensi.
4. Jalankan `python3 scripts/praza.py storyboard --project proyek_baru/proyek.json` untuk mengekspor `storyboard.md` dan `external_generation_prompts.json` + `voiceover_script.json`.
5. Hasilkan aset visual & audio (atau uji struktur & ritme lebih dulu dengan `--init-dummy`).
6. Jalankan `python3 scripts/praza.py run --project proyek_baru/proyek.json` untuk merender MP4 final dan memverifikasi status `PASS` di `qc_report.json`.
