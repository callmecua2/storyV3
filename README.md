# storyV3-skia — Pipeline Video Code-Based Flat 2D & Stickman

Engine render video vertikal (`1080x1920 @ 30fps`) berbasis **`skia-python` + FFmpeg (`h264_nvenc`)**. Dirancang sebagai pengganti Remotion + Three.js agar render di Google Colab (GPU T4) jauh lebih cepat, tanpa overhead *headless browser* Chromium, dan mendukung karakter stickman flat 2D yang konsisten.

## Struktur Folder

```text
storyV3-skia/
├── rig.py                  # Rig stickman berbasis forward kinematics (reusable)
├── render.py               # Mesin render utama (Skia -> RAM pipe -> FFmpeg NVENC)
├── characters.json         # Registry karakter global (bisa dipakai lintas project)
├── requirements.txt        # Dependency Python
├── assets/                 # Cadangan untuk font/ikon tambahan
├── README.md               # Panduan lengkap ini
└── projects/
    └── contoh-judol/       # Contoh project (copy folder ini untuk project baru)
        ├── storyboard.json
        └── audio/
            ├── audio.mp3   # Letakkan file audio narasi di sini
            └── transcript.srt
```

## Cara Menggunakan di Google Colab (GPU T4)

1. **Aktifkan GPU T4** di Colab: `Runtime` -> `Change runtime type` -> pilih `T4 GPU`.
2. **Clone dari GitHub atau mount Google Drive**:
   ```python
   from google.colab import drive
   drive.mount('/content/drive')
   %cd /content/drive/MyDrive/storyV3-skia
   ```
3. **Install dependencies**:
   ```bash
   !pip install -r requirements.txt
   !ffmpeg -encoders | grep nvenc  # Pastikan h264_nvenc tersedia
   ```
4. **Render project**:
   ```bash
   # Render penuh dengan GPU T4 (h264_nvenc)
   !python render.py --project projects/contoh-judol

   # Uji cepat 5 detik pertama
   !python render.py --project projects/contoh-judol --test-seconds 5

   # Fallback CPU jika tidak pakai GPU
   !python render.py --project projects/contoh-judol --cpu
   ```
   Hasil video akan tersimpan di `projects/<nama-project>/output.mp4`.

## Cara Membuat Project Video Baru

1. Duplikasi folder `projects/contoh-judol` menjadi misalnya `projects/video-baru`.
2. Masukkan file `audio.mp3` dan `transcript.srt` ke dalam `projects/video-baru/audio/`.
3. Perbarui `projects/video-baru/storyboard.json` sesuai format `storyV3-skia` (tetap mendukung preset lama `floating-cards`, `network-nodes`, `isometric-blocks`, dan `paper-flip-stage`).
4. Jalankan `python render.py --project projects/video-baru`.

## Mengelola Karakter (`characters.json`)

- **Memakai karakter yang sama lintas project:** Cukup panggil `"id": "narrator"` di array `characters` pada `storyboard.json`.
- **Dua karakter dalam satu scene:** Tambahkan lebih dari satu objek di dalam array `characters` dengan koordinat `x` dan `facing` berbeda.
- **Menambah karakter baru:** Tambahkan entri baru di `characters.json` (`stroke_color`, `head_fill`, `scale`, `stroke_width`) tanpa perlu mengedit `rig.py`.

## Daftar Pose & Ekspresi Tersedia (`rig.py`)

- **Pose:** `idle`, `explaining`, `pointing_right`, `pointing_left`, `shock`, `thinking`
- **Ekspresi:** `neutral`, `talking`, `smile`, `shock`, `thinking`
