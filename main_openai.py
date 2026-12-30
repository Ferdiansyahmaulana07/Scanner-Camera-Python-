# -*- coding: utf-8 -*-
"""
=====================================================================
  AI VISION + TEXT-TO-SPEECH (Bahasa Indonesia) -- VERSI OPENAI
=====================================================================
Versi alternatif dari main.py yang memakai OpenAI API (GPT-4o)
sebagai mesin AI Vision, menggantikan Google Gemini.

Fitur sama persis dengan main.py:
  1. Kamera real-time (OpenCV).
  2. Trigger SPASI / 'P' untuk ambil snapshot.
  3. Analisis gambar oleh AI -> deskripsi singkat Bahasa Indonesia.
  4. Output suara (gTTS) + simpan riwayat foto & deskripsi.

Kontrol keyboard:
  [SPASI] atau [P]  -> Ambil gambar & analisis
  [Q] atau [ESC]    -> Keluar
=====================================================================
"""

import os                  # Environment variable (API Key) & operasi file
import io                  # Menampung audio di memori
import time                # Jeda / timestamp
import base64              # Meng-encode gambar menjadi teks (dibutuhkan OpenAI)
import threading           # Agar analisis tidak membekukan kamera
from datetime import datetime   # Nama file & catatan waktu

import cv2                 # OpenCV: kamera & pengolahan gambar
from openai import OpenAI  # SDK resmi OpenAI
from gtts import gTTS      # Text-to-Speech Bahasa Indonesia
import pygame             # Memutar audio MP3


# =====================================================================
# 1. KONFIGURASI
# =====================================================================

# API Key dibaca dari environment variable "OPENAI_API_KEY".
# Cara mengaturnya ada di README.md.
API_KEY = os.environ.get("OPENAI_API_KEY")

# Model OpenAI yang mendukung Vision (melihat gambar).
MODEL_NAME = "gpt-4o-mini"   # Cepat & murah. Bisa diganti "gpt-4o" (lebih pintar).

# Instruksi untuk AI: deskripsi singkat (maks 2 kalimat) Bahasa Indonesia.
PROMPT_INSTRUKSI = (
    "Lihat gambar ini. Jelaskan objek utama yang terlihat secara singkat, "
    "jelas, dan ramah dalam Bahasa Indonesia. Maksimal 2 kalimat. "
    "Jangan gunakan format markdown atau tanda bintang."
)

CAMERA_INDEX = 0             # 0 = kamera default
RIWAYAT_FOLDER = "riwayat"   # Folder penyimpanan snapshot + log


# =====================================================================
# 2. INISIALISASI LAYANAN (AI & AUDIO)
# =====================================================================

def setup_openai():
    """Membuat & mengembalikan client OpenAI yang siap dipakai."""
    if not API_KEY:
        raise RuntimeError(
            "API Key belum diatur!\n"
            "Set dulu environment variable OPENAI_API_KEY.\n"
            "Lihat langkah setup di README.md."
        )
    client = OpenAI(api_key=API_KEY)
    return client


# Inisialisasi modul audio untuk memutar MP3 hasil gTTS.
pygame.mixer.init()


# =====================================================================
# 3. FUNGSI TEXT-TO-SPEECH (sama seperti versi Gemini)
# =====================================================================

def bicara(teks):
    """Ubah `teks` -> audio Bahasa Indonesia (gTTS) lalu putar via pygame."""
    try:
        tts = gTTS(text=teks, lang="id", slow=False)
        buffer = io.BytesIO()
        tts.write_to_fp(buffer)
        buffer.seek(0)

        pygame.mixer.music.load(buffer, "mp3")
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1) 
    except Exception as e:
        print(f"[TTS ERROR] Gagal memutar suara: {e}")


# =====================================================================
# 4. FUNGSI ANALISIS GAMBAR (Kirim frame ke OpenAI GPT-4o)
# =====================================================================

def analisis_gambar(client, frame_bgr):
    """
    Menerima frame OpenCV (BGR), mengirim ke OpenAI Vision,
    dan mengembalikan teks deskripsi.
    """
    # Encode frame menjadi JPEG (bytes).
    sukses, buffer = cv2.imencode(".jpg", frame_bgr)
    if not sukses:
        return "Maaf, gagal memproses gambar."

    # OpenAI Vision menerima gambar dalam bentuk URL "data:" berbasis base64.
    b64 = base64.b64encode(buffer.tobytes()).decode("utf-8")
    data_url = f"data:image/jpeg;base64,{b64}"

    # Kirim pesan berisi teks instruksi + gambar ke model.
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT_INSTRUKSI},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ],
        max_tokens=150,  # Batasi panjang jawaban (cukup untuk 2 kalimat).
    )

    # Ambil teks jawaban dari respons.
    return response.choices[0].message.content.strip()


# =====================================================================
# 5. SIMPAN RIWAYAT (foto + deskripsi)
# =====================================================================

def simpan_riwayat(frame, deskripsi):
    """Simpan snapshot JPG + catat deskripsi ke riwayat/log.txt."""
    os.makedirs(RIWAYAT_FOLDER, exist_ok=True)

    stempel = datetime.now().strftime("%Y%m%d_%H%M%S")
    nama_foto = f"snapshot_{stempel}.jpg"
    path_foto = os.path.join(RIWAYAT_FOLDER, nama_foto)
    cv2.imwrite(path_foto, frame)

    waktu_baca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    path_log = os.path.join(RIWAYAT_FOLDER, "log.txt")
    with open(path_log, "a", encoding="utf-8") as f:
        f.write(f"[{waktu_baca}] {nama_foto} -> {deskripsi}\n")

    return path_foto


def proses_snapshot(client, frame, state):
    """Thread terpisah: analisis -> cetak -> simpan -> suarakan."""
    try:
        print("\n[INFO] Menganalisis gambar... mohon tunggu.")
        deskripsi = analisis_gambar(client, frame)
        print(f"[AI]  {deskripsi}")

        path_foto = simpan_riwayat(frame, deskripsi)
        print(f"[SIMPAN] Riwayat tersimpan: {path_foto}")

        bicara(deskripsi)
    except Exception as e:
        print(f"[ERROR] Gagal menganalisis: {e}")
        bicara("Maaf, terjadi kesalahan saat menganalisis gambar.")
    finally:
        state["sedang_proses"] = False


# =====================================================================
# 6. PROGRAM UTAMA
# =====================================================================

def main():
    client = setup_openai()
    print("[INFO] Koneksi ke OpenAI berhasil.")

    kamera = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not kamera.isOpened():
        print("[ERROR] Tidak bisa membuka kamera. Cek CAMERA_INDEX atau izin kamera.")
        return

    print("[INFO] Kamera aktif. Tekan [SPASI]/[P] untuk analisis, [Q]/[ESC] untuk keluar.")
    state = {"sedang_proses": False}

    while True:
        ret, frame = kamera.read()
        if not ret:
            print("[ERROR] Gagal membaca frame dari kamera.")
            break

        tampilan = frame.copy()
        if state["sedang_proses"]:
            status = "Status: MENGANALISIS..."
            warna = (0, 165, 255)
        else:
            status = "SPASI/P: Analisis | Q/ESC: Keluar"
            warna = (0, 255, 0)
        cv2.putText(tampilan, status, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, warna, 2)

        cv2.imshow("AI Vision - Kamera (OpenAI)", tampilan)
        key = cv2.waitKey(1) & 0xFF

        # TRIGGER: SPASI (32) atau 'P'
        if key == 32 or key == ord("p"):
            if not state["sedang_proses"]:
                state["sedang_proses"] = True
                t = threading.Thread(
                    target=proses_snapshot,
                    args=(client, frame.copy(), state),
                    daemon=True,
                )
                t.start()

        # KELUAR: 'Q' atau ESC (27)
        elif key == ord("q") or key == 27:
            print("[INFO] Menutup program...")
            break

    kamera.release()
    cv2.destroyAllWindows()
    pygame.mixer.quit()


if __name__ == "__main__":
    main()
