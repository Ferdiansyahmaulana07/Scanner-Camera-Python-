# -*- coding: utf-8 -*-
"""
=====================================================================
  AI VISION + TEXT-TO-SPEECH (Bahasa Indonesia)
=====================================================================
Program ini:
  1. Membuka kamera/webcam secara real-time (OpenCV).
  2. Menunggu "Trigger" dari keyboard (tombol SPASI atau 'P')
     untuk mengambil satu frame gambar (snapshot).
  3. Mengirim gambar tersebut ke Google Gemini API (AI Vision)
     untuk dideskripsikan secara singkat dalam Bahasa Indonesia.
  4. Mengubah teks hasil deskripsi menjadi suara (TTS) dan
     memutarnya secara otomatis.

Kontrol keyboard (saat jendela kamera aktif):
  [SPASI] atau [P]  -> Ambil gambar & analisis
  [Q] atau [ESC]    -> Keluar dari program
=====================================================================
"""

import os                  # Untuk membaca environment variable (API Key) & file
import io                  # Untuk menampung audio di memori (RAM), tanpa file fisik
import time                # Untuk memberi jeda/timestamp
import threading           # Agar proses analisis tidak membekukan tampilan kamera
from datetime import datetime   # Untuk membuat nama file & catatan waktu

import cv2                 # OpenCV: akses kamera & pengolahan gambar
import google.generativeai as genai   # SDK resmi Google Gemini
from gtts import gTTS      # Google Text-to-Speech (online, suara natural)
import pygame             # Untuk memutar file/stream audio MP3


# =====================================================================
# 1. KONFIGURASI
# =====================================================================

# Ambil API Key dari environment variable bernama "GEMINI_API_KEY".
# Cara mengaturnya dijelaskan di README.md (langkah setup).
# JANGAN menuliskan API Key langsung di dalam kode ini (alasan keamanan).
API_KEY = os.environ.get("GEMINI_API_KEY")

# Model Gemini yang mendukung Vision (melihat gambar) + cepat & murah.
MODEL_NAME = "gemini-2.5-flash"

# Instruksi (prompt) untuk AI. Kita minta deskripsi singkat (maks 2 kalimat)
# dalam Bahasa Indonesia. Mengubah teks ini akan mengubah "kepribadian" AI.
PROMPT_INSTRUKSI = (
    "Lihat gambar ini. Jelaskan objek utama yang terlihat secara singkat, "
    "jelas, dan ramah dalam Bahasa Indonesia. Maksimal 2 kalimat. "
    "Jangan gunakan format markdown atau tanda bintang."
)

# Indeks kamera. 0 = kamera default/bawaan laptop.
# Jika punya beberapa kamera, coba ganti ke 1, 2, dst.
CAMERA_INDEX = 0

# Folder tempat menyimpan riwayat (foto snapshot + catatan deskripsi).
# Folder akan dibuat otomatis jika belum ada.
RIWAYAT_FOLDER = "riwayat"


# =====================================================================
# 2. INISIALISASI LAYANAN (AI & AUDIO)
# =====================================================================

def setup_gemini():
    """Mengonfigurasi koneksi ke Gemini API dan mengembalikan objek model."""
    if not API_KEY:
        # Hentikan program dengan pesan jelas bila API Key belum diatur.
        raise RuntimeError(
            "API Key belum diatur!\n"
            "Set dulu environment variable GEMINI_API_KEY.\n"
            "Lihat langkah setup di README.md."
        )
    genai.configure(api_key=API_KEY)          # Daftarkan API Key ke SDK
    model = genai.GenerativeModel(MODEL_NAME) # Pilih model Vision
    return model


# Inisialisasi modul audio pygame (dipakai untuk memutar MP3 dari gTTS).
pygame.mixer.init()


# =====================================================================
# 3. FUNGSI TEXT-TO-SPEECH (Ubah teks -> suara, lalu putar)
# =====================================================================

def bicara(teks):
    """
    Mengubah `teks` menjadi audio Bahasa Indonesia menggunakan gTTS,
    lalu memutarnya. Audio ditampung di memori (tidak menyimpan file).
    """
    try:
        # Buat objek TTS. lang="id" -> Bahasa Indonesia.
        tts = gTTS(text=teks, lang="id", slow=False)

        # Tulis hasil audio MP3 ke buffer memori (bukan ke disk).
        buffer = io.BytesIO()
        tts.write_to_fp(buffer)
        buffer.seek(0)  # Kembalikan posisi baca ke awal buffer

        # Muat & putar audio melalui pygame.
        pygame.mixer.music.load(buffer, "mp3")
        pygame.mixer.music.play()

        # Tunggu sampai audio selesai diputar sebelum lanjut.
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)

    except Exception as e:
        # Bila gagal (mis. tidak ada internet), cukup tampilkan di terminal.
        print(f"[TTS ERROR] Gagal memutar suara: {e}")


# =====================================================================
# 4. FUNGSI ANALISIS GAMBAR (Kirim frame ke Gemini)
# =====================================================================

def analisis_gambar(model, frame_bgr):
    """
    Menerima satu frame dari OpenCV (format BGR), mengirimnya ke Gemini,
    dan mengembalikan teks deskripsi dari AI.
    """
    # OpenCV memakai urutan warna BGR, sedangkan standar gambar adalah RGB.
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

    # Encode frame menjadi format JPEG (bytes) agar bisa dikirim ke API.
    sukses, buffer = cv2.imencode(".jpg", cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR))
    if not sukses:
        return "Maaf, gagal memproses gambar."

    # Susun data gambar sesuai format yang diminta Gemini.
    gambar_part = {
        "mime_type": "image/jpeg",
        "data": buffer.tobytes(),
    }

    # Kirim prompt instruksi + gambar ke model, lalu ambil teks jawabannya.
    response = model.generate_content([PROMPT_INSTRUKSI, gambar_part])
    return response.text.strip()


def simpan_riwayat(frame, deskripsi):
    """
    Menyimpan snapshot sebagai file JPG dan mencatat deskripsinya ke
    file teks `riwayat/log.txt`. Mengembalikan path file foto yang dibuat.
    """
    # Pastikan folder riwayat tersedia (dibuat jika belum ada).
    os.makedirs(RIWAYAT_FOLDER, exist_ok=True)

    # Buat penanda waktu, mis. 20260619_143052 (tahunbulantanggal_jammenitdetik).
    stempel = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Simpan foto snapshot ke dalam folder riwayat.
    nama_foto = f"snapshot_{stempel}.jpg"
    path_foto = os.path.join(RIWAYAT_FOLDER, nama_foto)
    cv2.imwrite(path_foto, frame)

    # Tambahkan satu baris catatan ke log.txt (mode "a" = append/menambah).
    waktu_baca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    path_log = os.path.join(RIWAYAT_FOLDER, "log.txt")
    with open(path_log, "a", encoding="utf-8") as f:
        f.write(f"[{waktu_baca}] {nama_foto} -> {deskripsi}\n")

    return path_foto


def proses_snapshot(model, frame, state):
    """
    Dijalankan di thread terpisah: analisis gambar -> cetak -> simpan -> suarakan.
    `state` dipakai sebagai penanda agar tidak memproses 2 gambar sekaligus.
    """
    try:
        print("\n[INFO] Menganalisis gambar... mohon tunggu.")
        deskripsi = analisis_gambar(model, frame)
        print(f"[AI]  {deskripsi}")

        # Simpan foto + deskripsi ke folder riwayat untuk dokumentasi.
        path_foto = simpan_riwayat(frame, deskripsi)
        print(f"[SIMPAN] Riwayat tersimpan: {path_foto}")

        bicara(deskripsi)  # Ubah hasil teks menjadi suara
    except Exception as e:
        print(f"[ERROR] Gagal menganalisis: {e}")
        bicara("Maaf, terjadi kesalahan saat menganalisis gambar.")
    finally:
        state["sedang_proses"] = False  # Tandai proses selesai


# =====================================================================
# 5. PROGRAM UTAMA (Loop kamera + deteksi tombol)
# =====================================================================

def main():
    # Siapkan model AI terlebih dahulu.
    model = setup_gemini()
    print("[INFO] Koneksi ke Gemini berhasil.")

    # Buka kamera. cv2.CAP_DSHOW membantu mempercepat pembukaan kamera di Windows.
    kamera = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not kamera.isOpened():
        print("[ERROR] Tidak bisa membuka kamera. Cek CAMERA_INDEX atau izin kamera.")
        return

    print("[INFO] Kamera aktif. Tekan [SPASI]/[P] untuk analisis, [Q]/[ESC] untuk keluar.")

    # `state` dipakai bersama antar-thread untuk menandai sedang sibuk atau tidak.
    state = {"sedang_proses": False}

    while True:
        # Baca satu frame dari kamera.
        ret, frame = kamera.read()
        if not ret:
            print("[ERROR] Gagal membaca frame dari kamera.")
            break

        # Buat salinan frame untuk ditampilkan (agar bisa kita tambahi teks bantuan).
        tampilan = frame.copy()

        # Tulis teks petunjuk & status di pojok kiri atas layar kamera.
        if state["sedang_proses"]:
            status = "Status: MENGANALISIS..."
            warna = (0, 165, 255)  # Oranye
        else:
            status = "SPASI/P: Analisis | Q/ESC: Keluar"
            warna = (0, 255, 0)    # Hijau

        cv2.putText(tampilan, status, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, warna, 2)

        # Tampilkan jendela kamera.
        cv2.imshow("AI Vision - Kamera (Bahasa Indonesia)", tampilan)

        # Tunggu input keyboard selama 1 ms. Hasilnya kode tombol yang ditekan.
        key = cv2.waitKey(1) & 0xFF

        # --- TRIGGER: SPASI (kode 32) atau 'P' untuk mengambil snapshot ---
        if key == 32 or key == ord("p"):
            # Hanya proses jika tidak sedang menganalisis gambar sebelumnya.
            if not state["sedang_proses"]:
                state["sedang_proses"] = True
                # Jalankan analisis di thread terpisah supaya video kamera
                # tetap lancar (tidak freeze) selama menunggu jawaban AI.
                t = threading.Thread(
                    target=proses_snapshot,
                    args=(model, frame.copy(), state),
                    daemon=True,
                )
                t.start()

        # --- KELUAR: 'Q' atau ESC (kode 27) ---
        elif key == ord("q") or key == 27:
            print("[INFO] Menutup program...")
            break

    # Bersihkan: lepaskan kamera & tutup semua jendela OpenCV.
    kamera.release()
    cv2.destroyAllWindows()
    pygame.mixer.quit()


# Titik masuk program: jalankan main() hanya jika file ini dieksekusi langsung.
if __name__ == "__main__":
    main()
