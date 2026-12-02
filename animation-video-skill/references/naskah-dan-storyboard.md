# Standar Penulisan Naskah dan Storyboard — Gaya Horor Hangat 2D Nusantara

Dokumen ini merupakan standar baku penulisan **naskah cerita, narasi, dialog, dan storyboard** untuk sistem produksi video animasi vertikal (`9:16`) bergaya **2D Cut-Out Horor Hangat Nusantara**, yang diturunkan langsung dari analisis teknis video referensi *Ayunan Jam Dua (Horor Hangat)*.

---

## 1. Struktur Dokumen Cerita (Story Blueprint)

Setiap proyek video animasi **wajib** memuat komponen naskah berikut sebelum dipecah menjadi file teknis `proyek.json` dan `storyboard.json`:

### 1.1 Format Judul Cerita
- **Pola Judul Utama**: `[Objek/Lokasi Kunci] + [Waktu/Nomor/Kondisi Ikonik]`
  - Contoh referensi: *Ayunan Jam Dua*
  - Contoh baru: *Kamar Kos No 13*, *Vila Embun Pagi*, *Lampu Teras Lorong Empat*
- **Subjudul Deskriptif**: Menjelaskan premis misteri secara singkat dalam 5–9 kata.
  - Contoh: *Ayunan di Rumah Kosong Berayun Sendiri (Horor Hangat)*
- **Tagline / Nada Emosi**: Menetapkan spektrum emosi (mis. *Horor Hangat*, *Horor Psikologis*, *Horor Atmosferik*).

### 1.2 Premis
- Maksimal **2 kalimat** yang merangkum:
  1. Fenomena ganjil/misterius yang terjadi berulang.
  2. Rahasia emosional atau kemanusiaan di balik fenomena tersebut.
- *Aturan gaya referensi*: Tidak menggunakan antagonis monster tanpa motivasi; ketegangan selalu berakar pada kenangan, penyesalan, kesetiaan, atau kasih sayang.

### 1.3 Sinopsis
- Panjang **1–2 paragraf (100–180 kata)** yang menjelaskan alur awal hingga akhir secara kronologis (termasuk twist/resolusi emosional, bukan sinopsis menggantung).

### 1.4 Daftar Karakter (`Character Sheet`)
Setiap karakter wajib memiliki **ID Unik**, **Peran**, **Visual Signature (Tidak Boleh Berubah)**, dan **Palet Kostum**:

| Field | Ketentuan | Contoh (Referensi Video) |
|---|---|---|
| `char_id` | Huruf kecil + underscore | `pak_sobri`, `rana`, `mbok_rukni` |
| `nama` | Nama panggilan dalam cerita | `Pak Sobri` |
| `usia_fisik` | Anak / Remaja / Dewasa / Lansia / Arwah | `Lansia (~65 tahun)` |
| `proporsi_tubuh` | Wajib mengikuti gaya kapsul/chibi 2D | `Kapsul gempal pendek, rasio kepala:badan = 1:1.3` |
| `fitur_wajah_kunci` | Mata besar sorot ganda, bentuk hidung, kumis, kacamata | `Mata lelah berkantung tipis, kumis putih melengkung tebal, rambut uban samping` |
| `pakaian_dikunci` | Warna & atribut yang dikunci di semua scene | `Kupluk merah bata, jaket hansip hijau zaitun 2 garis putih, tas selempang cokelat` |
| `aksesori_ikonik` | Penanda siluet instan | `Tongkat/kentongan terselip di tali selempang` |
| `status_visual` | `normal` atau `arwah_transparan` | `normal` (untuk Mbok Rukni: `arwah_transparan`, opacity 65%, outer soft glow) |

### 1.5 Deskripsi Lokasi (`Location Bible`)
Setiap lokasi wajib mengunci **arsitektur, tata letak properti, palet warna, dan sumber cahaya praktis**:
- `loc_id`: `rumah_kosong_teras`
- `arsitektur`: Rumah panggung rendah kayu papan vertikal pudar (`#5E7878`), atap seng berkarat bolong, jendela kayu berdaun miring dengan kaca pecah tajam, pagar kayu lapuk terbuka miring.
- `properti_kunci`: Ayunan kain batik cokelat bermotif geometris dengan tambalan kotak & simpul tambang ganda di balok teras; bangku kayu panjang di sebelah kiri jendela.
- `pencahayaan`: Cahaya malam teal gelap (`#0B1D26`), tanpa lampu teras menyala, hanya pantulan cahaya bulan redup dan partikel kunang-kunang hangat.

---

## 2. Format Naskah Narasi & Dialog

### 2.1 Gaya Bahasa Referensi
- **Bahasa Indonesia kasual-tutur yang akrab dan hangat** (penggunaan kata seperti *tiap malem, dalem, nggak, diem, pelan-pelan, ngeliatin* untuk narasi kontemplatif).
- **Kecepatan Bicara Ideal**: `130 – 145 kata/menit` (~2.2–2.4 kata/detik), diselingi jeda napas dramatis `0.4 – 1.2 detik` pada momen emosional.
- **Format Penulisan**:
  - `NARATOR`: Teks narasi utama (disinkronkan ke subtitle frasa pendek 2–4 kata).
  - `DIALOG [CHAR_ID]`: Kutipan langsung menggunakan tanda petik `"..."`, ditulis dengan catatan intonasi `[pelan]`, `[bergetar]`, `[bisik]`.
  - `JEDA [durasi_detik]`: Penanda jeda sunyi agar visual/animasi bernapas.

```markdown
[NARATOR | pelan, misterius]
Tiap malem jam dua kurang sepuluh, ayunan di teras rumah kosong ujung lorong sebelas goyang sendiri.
[JEDA 0.6s]
[NARATOR | pelan]
Pelan. Ke kiri, ke kanan, sembilan kali, terus berhenti.
```

---

## 3. Pembagian 5 Babak (Struktur "Horor Hangat" ~150–180 Detik)

Video referensi menggunakan ritme **5 Babak** yang presisi agar ketegangan horor bertransformasi menjadi keharuan hangat:

| Babak | Nama Babak | Proporsi Durasi | Tujuan Naratif & Ritme Visual |
|---|---|---|---|
| **Babak 1** | **Hook Misteri** | `10% – 12%` (~18–22 dtk) | Langsung menampilkan fenomena ganjil di 3 detik pertama (objek bergerak sendiri di rumah kosong + angka/jam spesifik). |
| **Babak 2** | **Rutinitas & Investigasi** | `15% – 20%` (~25–35 dtk) | Memperkenalkan tokoh utama & pengamat, memperlihatkan kebiasaan aneh yang terukur (data/hitungan) + petunjuk dari warga lokal. |
| **Babak 3** | **Backstory Tragedi** | `12% – 15%` (~20–25 dtk) | Mengungkap masa lalu lokasi/arwah dengan nada empati, bukan ketakutan murahan. Memperkenalkan motif kasih sayang/kesetiaan. |
| **Babak 4** | **Konfrontasi & Klimaks Emosional** | `40% – 48%` (~70–85 dtk) | Pertemuan langsung pada jam krusial. Boleh menyisipkan 1 beat humor singkat pemecah ketegangan (seperti warga penguntit yang pingsan sopan) sebelum puncak haru: sentuhan, tangis, dan pelepasan. |
| **Babak 5** | **Resolusi / Epilog Hangat** | `10% – 15%` (~18–25 dtk) | Rutinitas baru yang berdamai dengan masa lalu. Ditutup dengan simbol visual yang sama dari Babak 1, namun kini bermakna hangat. |

---

## 4. Aturan Pembagian Scene, Shot, Audio, dan Transisi

1. **Scene**: Dikelompokkan berdasarkan perubahan **lokasi utama** atau **lompatan waktu signifikan** (mis. `SC01` Teras Malam Hook, `SC02` Gang Perumahan Ronda, `SC03` Teras Bu Wati).
2. **Shot**: Setiap scene dipecah menjadi **2 hingga 8 shot**. Durasi ideal per shot adalah **`2.0 – 5.5 detik`** (minimal `1.2 detik` untuk insert cepat, maksimal `7.0 detik` untuk adegan puncak emosional).
3. **Kesinambungan Arah (180-Degree & Eyeline Rule)**:
   - Jika Karakter A menghadap kanan di shot sebelumnya, Karakter B di shot balasan harus menghadap kiri.
   - Posisi properti (mis. posisi ayunan di sisi kiri pintu rumah) **harus tetap sama** pada semua sudut kamera teras.
4. **Pergerakan Kamera Baku**:
   - `slow_push_in`: Zoom masuk halus 3%–8% untuk fokus misteri/emosi.
   - `slow_pull_out`: Zoom keluar halus untuk memperlihatkan kesendirian/skala lokasi.
   - `gentle_pan_left` / `gentle_pan_right`: Geser menyamping halus dengan paralaks pagar/rumput depan.
   - `static_breath`: Kamera diam tenang agar gerakan karakter/ayunan menjadi pusat perhatian.
5. **Transisi Baku**:
   - `hard_cut`: Potongan langsung (untuk ritme dialog, insert jam/buku, atau beat komedi).
   - `cross_dissolve` (`0.35s – 0.60s`): Transisi lembut antar suasana batin atau perpindahan sudut pandang.
   - `fade_black` (`0.40s – 0.70s`): Penanda pergantian babak atau perubahan malam ke malam berikutnya.

---

## 5. Contoh Storyboard Lengkap (Acuan Produksi)

Berikut contoh cuplikan storyboard lengkap 4 shot pembuka yang sesuai format sistem:

### Contoh: *Ayunan Jam Dua* — Babak 1 (Hook Misteri)

| Shot ID | Scene | Durasi | Jenis & Sudut Shot | Deskripsi Visual & Karakter | Gerakan Karakter / Properti | Gerakan Kamera | Audio (Narasi / SFX / Musik) | Transisi |
|---|---|---|---|---|---|---|---|---|
| `SC01_SH01` | `SC01` (Teras Rumah Kosong) | `3.5s` | Wide Shot, Eye-Level simetris dari seberang jalan | Rumah panggung kayu cat pudar di balik pagar kayu lapuk miring. Langit malam biru-teal berbintang, 3 siluet pohon kelapa. Ayunan kain cokelat menggantung di teras gelap. Kunang-kunang kuning kecil melayang. | Pagar & rumput liar bergoyang sangat pelan; partikel kunang-kunang melayang naik. | `slow_push_in` (skala `1.00 -> 1.06`) | **Narasi**: "Tiap malem jam dua kurang sepuluh..." **Ambient**: Jangkrik malam (-18 dB). **Musik**: Pad piano minor masuk pelan (-20 dB). | `cross_dissolve (0.4s)` |
| `SC01_SH02` | `SC01` (Teras Rumah Kosong) | `3.2s` | Medium-Wide, Three-Quarter Angle dari kanan luar teras | Sudut serong memperlihatkan tangga beton retak, pilar kayu gelap di foreground kiri, daun rambat menggantung, jendela kayu terbuka, dan ayunan kain cokelat. | Ayunan mulai berayun pelan ke kiri dan kanan; bayangan oval di papan teras bergerak sinkron. | `gentle_pan_left` | **Narasi**: "...ayunan di teras rumah kosong ujung lorong sebelas..." **SFX**: Derit tali tambang & kayu pelan (-14 dB). | `cross_dissolve (0.35s)` |
| `SC01_SH03` | `SC01` (Teras Rumah Kosong) | `3.8s` | Medium Close-Up pada ayunan | Fokus dekat ke ayunan kain bermotif titik cokelat dengan tambalan kotak di sudut kanan bawah. Latar jendela berpalang kayu dan pohon kelapa sedikit blur. Debu malam melayang. | Ayunan berayun pendulum stabil: kiri -> kanan -> kiri dengan perlambatan natural di puncak ayunan. | `slow_push_in` (skala `1.00 -> 1.05`) | **Narasi**: "...goyang sendiri. Pelan." **SFX**: Derit kayu berirama + hembusan angin malam. | `hard_cut` |
| `SC01_SH04` | `SC01` (Teras Rumah Kosong) | `4.5s` | Medium Shot dari sudut kiri dalam teras | Memperlihatkan keseluruhan panjang tali ayunan dari balok atap ke lantai papan, bangku kayu di kanan, rumput tinggi di depan tangga. | Ayunan melambat secara bertahap hingga berhenti tepat di tengah. | `static_breath` | **Narasi**: "Ke kiri, ke kanan, sembilan kali, terus berhenti." **SFX**: Derit kayu memelan hingga senyap. | `fade_black (0.45s)` |

---

## 6. Checklist Kesiapan Naskah Sebelum Masuk ke `scenes.py`

- [ ] Seluruh karakter punya `char_id` dan atribut visual terkunci (tidak ada deskripsi pakaian yang berubah mendadak).
- [ ] Seluruh lokasi punya `loc_id` dan pencahayaan terkunci.
- [ ] Total kata narasi + dialog sebanding dengan target durasi (`~2.2 kata/detik` + jeda dramatis).
- [ ] Tidak ada adegan gore, darah eksplisit, atau jump-scare berisik yang merusak identitas *Horor Hangat*.
- [ ] Subtitle dipersiapkan dalam potongan frasa pendek `2–4 kata` agar terbaca nyaman di layar vertikal `9:16`.
