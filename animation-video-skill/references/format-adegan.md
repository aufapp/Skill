# Standar Teknis Format Adegan (Shot Specification Schema)

Dokumen ini mendefinisikan **struktur data teknis setiap adegan (shot)** agar dapat dibaca dengan mudah oleh sutradara/seniman AI maupun diproses secara deterministik oleh modul Python (`scenes.py`, `galeri.py`, `timing.py`, `audio.py`, dan `render.py`).

---

## 1. Field Wajib Setiap Shot

Setiap unit adegan (`shot`) di dalam `proyek.json` dan `storyboard.json` **wajib** memuat seluruh 23 atribut berikut (baik eksplisit maupun diwarisi/diperkaya otomatis oleh `scenes.py`):

| No | Field JSON / Teknis | Tipe | Keterangan & Nilai Baku |
|---|---|---|---|
| 1 | `scene_id` | `string` | ID scene induk, format `SC01`, `SC02`, dst. |
| 2 | `shot_id` | `string` | ID shot unik global, format `SC01_SH01`, `SC01_SH02`, dst. |
| 3 | `durasi` | `float` | Durasi shot dalam detik (mis. `3.5`). Minimal `1.0`, disarankan `2.0–6.0`. |
| 4 | `lokasi` | `string` | `loc_id` yang terdaftar di `referensi_lokasi` (mis. `teras_rumah_kosong`). |
| 5 | `waktu_kejadian` | `string` | Waktu naratif (mis. `Malam - 01:50 WIB`, `Malam - 02:00 WIB`, `Kilas Balik Malam`). |
| 6 | `karakter` | `list[string]` | Daftar `char_id` yang muncul di frame (boleh `[]` untuk *empty environment shot*). |
| 7 | `posisi_karakter` | `dict[str, string]` | Posisi spasial & arah hadap per `char_id` (mis. `{"pak_sobri": "kiri_tengah_menghadap_kanan"}`). |
| 8 | `ekspresi` | `dict[str, string]` | Ekspresi wajah per `char_id` (mis. `{"pak_sobri": "berkaca_kaca_menahan_sedih"}`). |
| 9 | `gerakan_karakter` | `dict[str, string]` | Aksi kinetik animasi 2D per `char_id` (mis. `{"mbok_rukni": "mengangkat_tangan_kanan_mengusap_pelan"}`). |
| 10 | `aksi` | `string` | Ringkasan aksi utama yang terjadi di dalam shot (termasuk gerak properti/lingkungan). |
| 11 | `komposisi_kamera` | `string` | `extreme_wide`, `wide_shot`, `medium_wide`, `medium_shot`, `two_shot`, `medium_close_up`, `close_up`, `extreme_close_up`, `insert_shot`. |
| 12 | `sudut_kamera` | `string` | `eye_level`, `low_angle`, `high_angle`, `three_quarter_left`, `three_quarter_right`, `over_the_shoulder`, `front_symmetrical`. |
| 13 | `pergerakan_kamera` | `string` | `static_breath`, `slow_push_in`, `slow_pull_out`, `gentle_pan_left`, `gentle_pan_right`, `tilt_up`, `tilt_down`. |
| 14 | `deskripsi_visual` | `string` | Deskripsi lengkap layer foreground, midground, background, posisi properti, dan efek partikel. |
| 15 | `lighting` | `string` | Kondisi pencahayaan konsisten lokasi (mis. `low_key_midnight_teal_with_warm_street_lamp_halo`). |
| 16 | `atmosfer` | `string` | Suasana emosional & visual (mis. `misterius_sunyi_hangat`, `haru_mendalam`, `tegang_pelan`). |
| 17 | `prompt_image_generation` | `string` | Prompt lengkap siap pakai untuk generator gambar AI eksternal, **wajib menyertakan kunci gaya referensi & visual signature karakter/lokasi**. |
| 18 | `prompt_video_animation` | `string` | Prompt gerak untuk generator video AI / animator 2D cut-out (menjelaskan gerak kamera, karakter, properti, dan partikel tanpa mengubah desain). |
| 19 | `negative_prompt` | `string` | Daftar elemen terlarang (mis. `3d realistic, photorealistic, anime sharp chin, gore, blood, neon cyberpunk, changing outfit, extra fingers, text watermark`). |
| 20 | `dialog_atau_narasi` | `object` | `{ "tipe": "narasi" \| "dialog" \| "campuran" \| "hening", "pembicara": "narator" \| char_id, "teks": "...", "jeda_awal": 0.2, "jeda_akhir": 0.4 }`. |
| 21 | `sound_effect` | `list[object]` | Daftar SFX: `[{"id": "sfx_ayunan_derit", "mulai_offset": 0.3, "durasi": 2.5, "volume_db": -14.0}]`. |
| 22 | `musik_latar` | `object` | Pengaturan musik pada shot: `{"track_id": "bgm_horor_hangat", "mood": "sendu_misterius", "volume_db": -20.0, "ducking": true}`. |
| 23 | `transisi_berikutnya` | `object` | `{"tipe": "hard_cut" \| "cross_dissolve" \| "fade_black", "durasi": 0.4}`. |

---

## 2. Template Prompt Baku (Mengunci Konsistensi Referensi)

Agar gambar dan video hasil generasi AI eksternal tetap konsisten dengan gaya *Ayunan Jam Dua*, modul `scenes.py` membentuk `prompt_image_generation` dan `prompt_video_animation` menggunakan pola berikut:

### 2.1 Formula `prompt_image_generation`
```text
[STYLE_ANCHOR]: 2D flat-vector cut-out cartoon animation frame, clean bold black outlines, soft minimal cel-shading, vertical 9:16 composition, Indonesian night neighborhood horor-hangat aesthetic.
[SHOT_FRAMING]: {komposisi_kamera}, {sudut_kamera}, lower-third clean safe zone for subtitles.
[LOCATION_LOCK]: {deskripsi_lokasi_terkunci}, lighting: {lighting}.
[CHARACTER_LOCK]: {setiap karakter dengan proporsi kapsul, ciri wajah, dan pakaian yang dikunci persis + posisi + ekspresi}.
[ACTION_AND_DETAILS]: {deskripsi_visual} | {atmosfer} | floating pale-yellow fireflies and subtle dust motes.
```

### 2.2 Formula `prompt_video_animation`
```text
2D cut-out puppet animation, smooth subtle tweening, {pergerakan_kamera} over {durasi}s.
Character motion: {gerakan_karakter}.
Environment motion: gentle swaying plants, drifting fireflies, stable architectural lines.
Maintain exact character face, proportions, outline thickness, and color palette. No morphing, no camera shake.
```

### 2.3 Standar `negative_prompt` Global
```text
photorealistic, 3D CGI render, Unreal Engine, hyper-detailed skin, anime sharp proportions, blood, gore, grotesque monster, harsh neon lighting, changing character clothes, different hairstyle, extra limbs, distorted face, text overlay, watermark, horizontal 16:9 framing
```

---

## 3. Contoh Lengkap Satu Shot dalam Format JSON

```json
{
  "scene_id": "SC04",
  "shot_id": "SC04_SH05",
  "durasi": 4.8,
  "lokasi": "teras_rumah_kosong",
  "waktu_kejadian": "Malam - 02:04 WIB",
  "karakter": ["mbok_rukni", "pak_sobri"],
  "posisi_karakter": {
    "mbok_rukni": "kiri_teras_duduk_bersila_menghadap_kanan",
    "pak_sobri": "kanan_teras_duduk_bersandar_menghadap_kiri"
  },
  "ekspresi": {
    "mbok_rukni": "senyum_lembut_mata_berkaca_penuh_kasih",
    "pak_sobri": "menunduk_haru_air_mata_mengalir"
  },
  "gerakan_karakter": {
    "mbok_rukni": "tangan_kanan_terangkat_pelan_mengusap_kepala_pak_sobri",
    "pak_sobri": "bahu_bergetar_halus_kepala_menerima_usapan"
  },
  "aksi": "Arwah Mbok Rukni mengulurkan tangan tembus pandang dan mengusap rambut putih Pak Sobri dengan lembut seperti mengusap kepala bayi.",
  "komposisi_kamera": "medium_two_shot",
  "sudut_kamera": "eye_level",
  "pergerakan_kamera": "slow_push_in",
  "deskripsi_visual": "Di lantai papan kayu teras yang gelap, Mbok Rukni dalam wujud arwah kebaya putih-biru semi-transparan duduk bersila di kiri sambil mengulurkan tangan kanannya menyentuh rambut putih Pak Sobri yang duduk bersandar di kanan (kupluk merah tergeletak di lantai sampingnya). Kaca jendela pecah dan dinding kayu pudar terlihat tembus di balik tubuh Mbok Rukni. Partikel kunang-kunang hangat melayang pelan di sekitar keduanya.",
  "lighting": "low_key_midnight_teal_with_soft_ghostly_white_glow",
  "atmosfer": "haru_hangat_penuh_keikhlasan",
  "prompt_image_generation": "2D flat-vector cut-out cartoon animation frame, clean bold black outlines, soft minimal cel-shading, vertical 9:16 composition, Indonesian night neighborhood horor-hangat aesthetic. Medium two-shot, eye-level, lower-third clean safe zone for subtitles. Old weathered wooden porch floor and faded sage-teal vertical wooden planks with broken window glass at night, midnight teal atmosphere. Left side: Mbok Rukni, semi-transparent glowing ghostly Javanese mother (65% opacity, soft pale-white outer aura), round bun hair with small white jasmine flower, pale blue-white kebaya with gold brooch, dotted brown batik sarong, sitting cross-legged, gentle loving teary smile, extending translucent right hand onto Pak Sobri's head. Right side: Pak Sobri, short stout capsule-bodied elderly man, white hair exposed (brick-red beanie resting on porch floor beside him), thick white mustache, olive green jacket with two white chest stripes and brown sling strap, sitting on floor weeping softly. Floating pale-yellow fireflies and subtle dust motes.",
  "prompt_video_animation": "2D cut-out puppet animation, smooth subtle tweening, slow push-in 5% over 4.8s. Translucent hand of Mbok Rukni gently strokes Pak Sobri's white hair in a slow rhythmic arc while tears shimmer and trickle down both cheeks. Subtle breathing bob on Pak Sobri, floating fireflies drift upward, soft glow pulses gently around Mbok Rukni. Exact character consistency, no morphing.",
  "negative_prompt": "photorealistic, 3D CGI render, hyper-detailed skin, blood, gore, changing character clothes, pak sobri wearing beanie on head, harsh neon lighting, watermark, text overlay",
  "dialog_atau_narasi": {
    "tipe": "narasi",
    "pembicara": "narator",
    "teks": "Tangan yang tembus pandang itu ngusap rambutnya yang udah putih, pelan, kayak ngusap kepala bayi.",
    "jeda_awal": 0.25,
    "jeda_akhir": 0.55
  },
  "sound_effect": [
    {
      "id": "sfx_isak_pelan",
      "mulai_offset": 1.2,
      "durasi": 2.4,
      "volume_db": -16.0
    }
  ],
  "musik_latar": {
    "track_id": "bgm_piano_hangat",
    "mood": "haru_nostalgia_mayor",
    "volume_db": -18.0,
    "ducking": true
  },
  "transisi_berikutnya": {
    "tipe": "cross_dissolve",
    "durasi": 0.45
  }
}
```
