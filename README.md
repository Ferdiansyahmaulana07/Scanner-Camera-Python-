# 🤖 Ngobrol Lewat Bahasa Isyarat Tangan (Proyek Utama)

> File: **`gesture_chat.py`** — kamera mengenali beberapa isyarat tangan lalu
> **merespons dengan suara** yang berbeda-beda (seolah mengajak ngobrol).

### Isyarat yang dikenali & responsnya
| Isyarat | Cara | Respons suara (acak) |
|---------|------|----------------------|
| 👋 Lambaian | Goyangkan tangan kiri-kanan | "Halo! Apa kabar?" |
| 👍 Jempol | Acungkan jempol ke atas | "Bagus sekali!" |
| ✋ Telapak/Stop | Buka 5 jari, **tahan diam** | "Oke, aku berhenti dulu ya." |
| ✌️ Peace | Telunjuk + tengah | "Damai!" |
| ☝️ Menunjuk | Hanya telunjuk | "Kamu menunjuk apa?" |
| ✊ Kepalan | Kepalkan tangan | "Siap!" |

> Catatan: **lambaian** = telapak terbuka yang *digerakkan*; **stop** = telapak terbuka
> yang *diam*. Jadi program membedakan keduanya dari gerakannya.

### Cara kerja
1. MediaPipe memberi 21 titik koordinat tangan.
2. **Gerakan dinamis** (bolak-balik sumbu X) → dikenali sebagai *lambaian*.
3. **Pola jari statis** (jari mana terbuka/menutup) → dikenali sebagai jempol, peace, dll.
4. Tiap isyarat memicu kalimat acak yang diucapkan via gTTS, dengan *cooldown* 3 detik.

### Setup & menjalankan
```powershell
cd d:\scanercamera
python -m venv venv
.\venv\Scripts\Activate
pip install -r requirements_wave.txt
python gesture_chat.py
```

### Atur sensitivitas (di bagian atas `gesture_chat.py`)
| Parameter | Arti |
|-----------|------|
| `JEDA_COOLDOWN` | Jeda sebelum isyarat sama bersuara lagi |
| `TAHAN_FRAME` | Berapa lama isyarat statis harus ditahan agar dianggap sengaja |
| `AMBANG_DIAM` | Batas "diam vs bergerak" (memisahkan Stop dari Lambaian) |
| `RESPONS` | Daftar kalimat — tambah/ubah sesuka Anda di sini |

> 💡 **Mau menambah isyarat baru?** Tambahkan polanya di fungsi `klasifikasi()`
> dan kalimatnya di dict `RESPONS` + `LABEL`. Sudah ada komentar penuntunnya.

---

# 👋 Deteksi Lambaian Tangan Saja (Versi Sederhana)

> File: **`wave_detector.py`** — versi ringkas, hanya lambaian → "Halo".
> Cocok untuk belajar dasarnya sebelum ke `gesture_chat.py`.

Program membuka webcam, melacak tangan dengan **MediaPipe**, dan ketika Anda
**melambaikan tangan**, program langsung mengucapkan **"Halo"**. Ada *cooldown*
~2,5 detik agar suara tidak berisik.

```
Webcam (OpenCV) → Lacak tangan (MediaPipe) → Logika bolak-balik X → "Halo!" (gTTS) → Cooldown
```

### Cara kerja deteksi (logika sederhana)
1. MediaPipe memberi koordinat **pergelangan tangan** (nilai X = 0..1, kiri→kanan).
2. Posisi X disimpan ke riwayat singkat (≈1,5 detik terakhir).
3. Program menghitung berapa kali **arah gerak berbalik** (kiri↔kanan).
4. Jika berbalik ≥ 3 kali dalam waktu singkat → dianggap **lambaian** → bunyi "Halo".

### Setup & menjalankan
```powershell
cd d:\scanercamera
python -m venv venv
.\venv\Scripts\Activate
pip install -r requirements_wave.txt
python wave_detector.py
```

> Lalu lambaikan tangan ke kamera. Tekan **Q** / **ESC** untuk keluar.

### Atur sensitivitas (di bagian atas `wave_detector.py`)
| Parameter | Arti | Naikkan jika... |
|-----------|------|-----------------|
| `MIN_PERGANTIAN_ARAH` | Jumlah bolak-balik agar dianggap melambai | Terlalu mudah terpicu |
| `MIN_GESER_X` | Ambang gerakan minimal (abaikan getaran kecil) | Banyak deteksi palsu |
| `JENDELA_WAKTU` | Rentang waktu menilai gerakan | Lambaian Anda lambat |
| `JEDA_COOLDOWN` | Jeda diam setelah "Halo" | Suara terlalu sering |

### ⚠️ Catatan kompatibilitas MediaPipe
- MediaPipe paling stabil di **Python 3.9 – 3.12** (hindari 3.13 jika `pip install` gagal).
- **PENTING:** MediaPipe versi baru (0.10.x ke atas) sudah **menghapus** API lama
  `mp.solutions.hands`. File `gesture_chat.py` sudah memakai **Tasks API** baru
  (`HandLandmarker`), jadi kompatibel dengan versi terbaru. Saat pertama dijalankan,
  program **mengunduh model `hand_landmarker.task` otomatis** (butuh internet sekali).
- Jika muncul pesan `TensorFlow Lite XNNPACK delegate...` atau `W0000...` di terminal,
  itu **normal** (info/peringatan), bukan error — program tetap berjalan.

---

# 🎥🗣️ (Arsip) AI Vision + Suara — versi snapshot

> File: **`main.py`** (Gemini) & **`main_openai.py`** (OpenAI). Versi lama berbasis
> ambil foto. Disimpan sebagai referensi; proyek aktif adalah `wave_detector.py` di atas.

Program Python yang membuka kamera, mengambil snapshot saat Anda menekan tombol,
lalu **AI mendeskripsikan objek** yang terlihat dan **membacakannya dengan suara**
Bahasa Indonesia.

Alur kerja:

```
Kamera (OpenCV)  →  Tekan SPASI/P  →  Gemini AI (Vision)  →  Teks deskripsi  →  Suara (gTTS)
```

---

## 🧩 Yang Dibutuhkan

- **Python 3.9+** (cek dengan `python --version`)
- Webcam / kamera laptop
- Koneksi internet (untuk Gemini API & gTTS)
- **API Key Gemini** (gratis)

---

## 🚀 Langkah Setup (dari awal)

### 1. Buka terminal di folder proyek

```powershell
cd d:\scanercamera
```

### 2. (Disarankan) Buat virtual environment

Agar library proyek ini terpisah dari Python sistem Anda.

```powershell
python -m venv venv
.\venv\Scripts\Activate
```

> Jika muncul error "running scripts is disabled", jalankan sekali perintah ini lalu coba lagi:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

### 3. Install semua library

```powershell
pip install -r requirements.txt
```

### 4. Dapatkan API Key Gemini (GRATIS)

1. Buka **https://aistudio.google.com/app/apikey**
2. Login dengan akun Google.
3. Klik **"Create API Key"** → salin kunci yang muncul.

### 5. Atur API Key sebagai Environment Variable

**PowerShell (untuk sesi terminal saat ini):**
```powershell
$env:GEMINI_API_KEY = "TEMPEL_API_KEY_ANDA_DI_SINI"
```

> Cara ini hanya bertahan selama jendela terminal terbuka. Agar **permanen**
> (tersimpan untuk seterusnya), jalankan:
> ```powershell
> setx GEMINI_API_KEY "TEMPEL_API_KEY_ANDA_DI_SINI"
> ```
> Lalu **tutup dan buka kembali** terminalnya.

### 6. Jalankan program

```powershell
python main.py
```

---

## 🎮 Cara Pakai

Setelah jendela kamera muncul:

| Tombol            | Fungsi                                  |
|-------------------|-----------------------------------------|
| **SPASI** atau **P** | Ambil gambar & minta AI mendeskripsikan |
| **Q** atau **ESC**   | Keluar dari program                     |

Arahkan kamera ke sebuah objek, tekan **SPASI**, tunggu sebentar, lalu AI akan
**berbicara** menjelaskan objek tersebut.

---

## ⚙️ Kustomisasi

Semua pengaturan ada di bagian atas `main.py`:

- `MODEL_NAME` — ganti model Gemini (mis. `gemini-2.5-flash` / `gemini-2.0-flash`).
- `PROMPT_INSTRUKSI` — ubah gaya/panjang penjelasan AI.
- `CAMERA_INDEX` — ganti `0` ke `1`/`2` jika kamera salah.

---

## 🔌 Opsi: TTS Tanpa Internet (Offline)

`gTTS` butuh internet. Jika ingin suara **offline**, Anda bisa pakai `pyttsx3`.

1. Install: `pip install pyttsx3`
2. Ganti isi fungsi `bicara()` di `main.py` dengan versi ini:

```python
import pyttsx3  # taruh di bagian import atas

def bicara(teks):
    """Versi offline memakai pyttsx3 (tidak butuh internet)."""
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 160)  # Kecepatan bicara
        # Coba pilih suara Bahasa Indonesia bila tersedia di Windows
        for v in engine.getProperty("voices"):
            if "indones" in v.name.lower() or "id" in v.id.lower():
                engine.setProperty("voice", v.id)
                break
        engine.say(teks)
        engine.runAndWait()
    except Exception as e:
        print(f"[TTS ERROR] {e}")
```

> Catatan: kualitas & ketersediaan suara Indonesia pada `pyttsx3` tergantung
> "voice" yang terpasang di Windows. `gTTS` (default) biasanya terdengar lebih natural.

---

## 🛠️ Troubleshooting

| Masalah | Solusi |
|---------|--------|
| `API Key belum diatur!` | Ulangi **Langkah 5**, pastikan terminal di-restart jika pakai `setx`. |
| Kamera tidak terbuka / layar hitam | Ganti `CAMERA_INDEX = 0` jadi `1` atau `2`. Tutup aplikasi lain yang memakai kamera (Zoom, dll). |
| Tidak ada suara | Pastikan ada internet (gTTS) & volume tidak mute. Coba opsi `pyttsx3` di atas. |
| `ModuleNotFoundError` | Jalankan ulang `pip install -r requirements.txt` (pastikan venv aktif). |
| Error kuota/limit Gemini | Tunggu beberapa saat, atau cek kuota di Google AI Studio. |
