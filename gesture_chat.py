# -*- coding: utf-8 -*-
"""
=====================================================================
  KAMERA "NGOBROL" LEWAT BAHASA ISYARAT TANGAN
=====================================================================
Kamera melacak tangan Anda secara real-time (MediaPipe Tasks API),
mengenali beberapa gerakan/isyarat, lalu MERESPONS dengan suara
Bahasa Indonesia yang berbeda-beda — seolah mengajak ngobrol.

Isyarat yang dikenali:
  👋 Lambaian tangan        -> "Halo! Apa kabar?"
  👍 Jempol ke atas         -> "Bagus sekali!"
  ✋ Telapak terbuka (diam) -> "Stop / berhenti"
  ✌️ Dua jari (peace)       -> "Damai!"
  ☝️ Telunjuk (menunjuk)    -> "Kamu menunjuk apa?"
  ✊ Kepalan tangan         -> "Siap!"

CATATAN PENTING:
  Kode ini memakai MediaPipe Tasks API (HandLandmarker) yang berlaku
  untuk MediaPipe versi baru (0.10.x ke atas), di mana API lama
  `mp.solutions.hands` sudah dihapus. Model tangan (file .task) akan
  diunduh otomatis sekali saja saat pertama dijalankan.

Kontrol keyboard: [Q] atau [ESC] untuk keluar.
=====================================================================
"""

import io                  # Menampung audio di memori
import os                  # Cek keberadaan file model
import time                # Mengukur waktu (cooldown, kecepatan gerak)
import random              # Memilih variasi kalimat agar terasa "ngobrol"
import threading           # Memutar suara tanpa membekukan video
import urllib.request      # Mengunduh file model tangan
from collections import deque   # Antrian riwayat posisi tangan

import cv2                 # OpenCV: webcam & menggambar
import numpy as np         # Pengolahan array gambar (dibutuhkan MediaPipe Image)
import mediapipe as mp     # MediaPipe (Tasks API)
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
from gtts import gTTS      # Text-to-Speech Bahasa Indonesia
import pygame             # Memutar audio MP3


# =====================================================================
# 1. PENGATURAN
# =====================================================================

CAMERA_INDEX = 0           # 0 = webcam default

JEDA_COOLDOWN = 3.0        # Detik. Jeda sebelum isyarat yang sama bersuara lagi.
TAHAN_FRAME = 6            # Isyarat statis harus bertahan N frame agar dianggap sengaja.

# --- Parameter logika lambaian (dinamis) ---
MIN_PERGANTIAN_ARAH = 3    # Berapa kali tangan berbalik arah (kiri<->kanan).
JENDELA_WAKTU = 1.5        # Detik. Rentang waktu menilai gerakan.
MIN_GESER_X = 0.03         # Ambang gerakan minimal (abaikan getaran kecil).
PANJANG_RIWAYAT = 32       # Banyak posisi terakhir yang disimpan.
AMBANG_DIAM = 0.04         # Jika gerakan tangan di bawah ini -> dianggap "diam".

# --- Model tangan MediaPipe (diunduh otomatis bila belum ada) ---
MODEL_FILE = "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)

# --- Daftar respons (beberapa variasi -> dipilih acak agar tidak monoton) ---
RESPONS = {
    "lambaian": ["Halo! Apa kabar?", "Hai, senang melihatmu!", "Halo juga!"],
    "jempol":   ["Bagus sekali! Kamu hebat.", "Mantap, keren!", "Oke, bagus!"],
    "stop":     ["Oke, aku berhenti dulu ya.", "Baik, stop.", "Siap, berhenti."],
    "peace":    ["Damai! Salam dua jari.", "Peace! Semoga harimu menyenangkan."],
    "menunjuk": ["Kamu menunjuk apa itu?", "Ada apa di sana?", "Itu apa ya?"],
    "kepalan":  ["Siap! Aku mengerti.", "Oke, siap laksanakan!", "Baik, siap!"],
}

# Label yang tampil di layar untuk tiap isyarat.
LABEL = {
    "lambaian": "Lambaian 👋",
    "jempol":   "Jempol 👍",
    "stop":     "Telapak/Stop ✋",
    "peace":    "Peace ✌️",
    "menunjuk": "Menunjuk ☝️",
    "kepalan":  "Kepalan ✊",
}

# Pasangan titik yang dihubungkan garis saat menggambar kerangka tangan.
KONEKSI_TANGAN = [
    (0, 1), (1, 2), (2, 3), (3, 4),         # Jempol
    (0, 5), (5, 6), (6, 7), (7, 8),         # Telunjuk
    (5, 9), (9, 10), (10, 11), (11, 12),    # Tengah
    (9, 13), (13, 14), (14, 15), (15, 16),  # Manis
    (13, 17), (17, 18), (18, 19), (19, 20), # Kelingking
    (0, 17),                                # Pangkal telapak
]


# =====================================================================
# 2. MODUL SUARA (TTS dengan cache)
# =====================================================================

class Suara:
    """Mengubah teks -> suara & memutarnya. Hasil di-cache agar instan."""

    def __init__(self):
        pygame.mixer.init()
        self.cache = {}     # teks -> bytes audio MP3
        self.sibuk = False  # True saat sedang memutar suara

    def prabuat(self, teks):
        """Buat audio lebih dulu (tanpa diputar) supaya pemutaran pertama cepat."""
        if teks not in self.cache:
            tts = gTTS(text=teks, lang="id", slow=False)
            buf = io.BytesIO()
            tts.write_to_fp(buf)
            self.cache[teks] = buf.getvalue()

    def ucap(self, teks):
        """Putar suara untuk `teks` di thread terpisah (video tetap lancar)."""
        def kerja():
            self.sibuk = True
            try:
                self.prabuat(teks)  # Pastikan audio sudah ada (buat bila perlu)
                pygame.mixer.music.load(io.BytesIO(self.cache[teks]), "mp3")
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    time.sleep(0.05)
            except Exception as e:
                print(f"[SUARA ERROR] {e}")
            finally:
                self.sibuk = False

        threading.Thread(target=kerja, daemon=True).start()


# =====================================================================
# 3. LOGIKA LAMBAIAN (gerakan dinamis bolak-balik sumbu X)
# =====================================================================

class DetektorLambaian:
    """Deteksi lambaian dari gerakan bolak-balik kiri-kanan pergelangan tangan."""

    def __init__(self):
        self.riwayat = deque(maxlen=PANJANG_RIWAYAT)  # (waktu, x)

    def perbarui(self, x):
        self.riwayat.append((time.time(), x))

    def cek_lambaian(self):
        """True bila arah gerak berbalik cukup sering dalam jendela waktu."""
        sekarang = time.time()
        data = [(t, x) for (t, x) in self.riwayat if sekarang - t <= JENDELA_WAKTU]
        if len(data) < 3:
            return False

        pergantian = 0
        arah_sebelum = 0
        for i in range(1, len(data)):
            selisih = data[i][1] - data[i - 1][1]
            if abs(selisih) < MIN_GESER_X:
                continue
            arah = 1 if selisih > 0 else -1
            if arah_sebelum != 0 and arah != arah_sebelum:
                pergantian += 1
            arah_sebelum = arah
        return pergantian >= MIN_PERGANTIAN_ARAH

    def gerakan_terkini(self):
        """Seberapa jauh tangan bergerak belakangan ini (untuk cek diam/tidak)."""
        sekarang = time.time()
        xs = [x for (t, x) in self.riwayat if sekarang - t <= 0.4]
        if len(xs) < 2:
            return 0.0
        return max(xs) - min(xs)

    def reset(self):
        self.riwayat.clear()


# =====================================================================
# 4. MEMBACA POLA JARI (isyarat statis)
# =====================================================================

def jari_terbuka(lm):
    """
    Tentukan jari mana yang sedang terbuka/terentang.
    `lm` = daftar 21 landmark tangan (tiap titik punya .x dan .y, nilai 0..1).
    Asumsi tangan tegak (jari mengarah ke atas).

    Aturan sederhana:
      - 4 jari (telunjuk..kelingking) terbuka bila ujung jari LEBIH TINGGI
        (nilai y lebih kecil) daripada ruas tengahnya.
      - Jempol punya 2 cek: terentang ke samping, atau menunjuk ke atas.
    """
    return {
        "telunjuk":   lm[8].y  < lm[6].y,
        "tengah":     lm[12].y < lm[10].y,
        "manis":      lm[16].y < lm[14].y,
        "kelingking": lm[20].y < lm[18].y,
        # Jempol terentang ke samping (jarak horizontal ujung & pangkal jauh):
        "jempol_samping": abs(lm[4].x - lm[2].x) > 0.08,
        # Jempol mengarah ke atas (ujung jempol lebih tinggi dari ruas telunjuk):
        "jempol_atas": lm[4].y < lm[6].y,
    }


def klasifikasi(lm):
    """
    Kembalikan nama isyarat statis ("jempol", "stop", dst.) atau None.
    Urutan pengecekan penting: dari pola yang paling spesifik.
    """
    j = jari_terbuka(lm)
    empat = [j["telunjuk"], j["tengah"], j["manis"], j["kelingking"]]
    jumlah = sum(empat)  # Berapa dari 4 jari yang terbuka

    # ✋ Telapak terbuka: keempat jari terbuka (+ biasanya jempol terentang).
    if jumlah == 4:
        return "stop"

    # ✌️ Peace: hanya telunjuk & tengah yang terbuka.
    if j["telunjuk"] and j["tengah"] and not j["manis"] and not j["kelingking"]:
        return "peace"

    # ☝️ Menunjuk: hanya telunjuk yang terbuka.
    if j["telunjuk"] and jumlah == 1:
        return "menunjuk"

    # 👍 Jempol ke atas: keempat jari menutup, tapi jempol mengacung ke atas.
    if jumlah == 0 and j["jempol_atas"] and not j["jempol_samping"]:
        return "jempol"

    # ✊ Kepalan: semua jari menutup & jempol tidak mengacung.
    if jumlah == 0 and not j["jempol_atas"]:
        return "kepalan"

    return None  # Pola tidak dikenali


# =====================================================================
# 5. PERSIAPAN MODEL & MENGGAMBAR TANGAN
# =====================================================================

def siapkan_model():
    """Unduh file model tangan bila belum ada, lalu buat objek HandLandmarker."""
    if not os.path.exists(MODEL_FILE):
        print(f"[INFO] Mengunduh model tangan ({MODEL_FILE})... (sekali saja)")
        urllib.request.urlretrieve(MODEL_URL, MODEL_FILE)
        print("[INFO] Model selesai diunduh.")

    opsi = mp_vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_FILE),
        running_mode=mp_vision.RunningMode.VIDEO,  # Mode video untuk webcam
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_tracking_confidence=0.5,
    )
    return mp_vision.HandLandmarker.create_from_options(opsi)


def gambar_tangan(frame, lm):
    """Gambar kerangka tangan (garis + titik) secara manual di atas `frame`."""
    h, w = frame.shape[:2]
    titik_px = [(int(p.x * w), int(p.y * h)) for p in lm]

    # Garis penghubung antar-sendi.
    for a, b in KONEKSI_TANGAN:
        cv2.line(frame, titik_px[a], titik_px[b], (255, 255, 255), 2)
    # Titik di tiap sendi.
    for (px, py) in titik_px:
        cv2.circle(frame, (px, py), 4, (0, 0, 255), -1)


# =====================================================================
# 6. PROGRAM UTAMA
# =====================================================================

def main():
    # --- Siapkan suara & pra-buat beberapa kalimat tersering (biar instan) ---
    print("[INFO] Menyiapkan suara... (butuh internet di awal)")
    suara = Suara()
    for teks in ["Halo! Apa kabar?", "Bagus sekali! Kamu hebat.", "Siap! Aku mengerti."]:
        try:
            suara.prabuat(teks)
        except Exception as e:
            print(f"[PERINGATAN] Gagal pra-buat suara: {e}")

    # --- Siapkan model tangan (Tasks API) ---
    landmarker = siapkan_model()

    # --- Penyimpan kondisi ---
    detektor = DetektorLambaian()       # Untuk lambaian (dinamis)
    cooldown = {}                       # nama_isyarat -> waktu terakhir bersuara
    isyarat_terakhir = None             # Isyarat statis terakhir yang dilihat
    hitung_tahan = 0                    # Berapa frame isyarat itu bertahan
    nomor_frame = 0                     # Penanda waktu untuk MediaPipe (harus naik terus)

    def boleh_bersuara(nama):
        """True bila isyarat `nama` sudah lewat cooldown & suara tidak sibuk."""
        if suara.sibuk:
            return False
        return (time.time() - cooldown.get(nama, 0)) > JEDA_COOLDOWN

    def respon(nama):
        """Pilih kalimat acak untuk isyarat `nama`, ucapkan, & catat cooldown-nya."""
        kalimat = random.choice(RESPONS[nama])
        print(f"[ISYARAT] {nama} -> \"{kalimat}\"")
        suara.ucap(kalimat)
        cooldown[nama] = time.time()

    # --- Buka kamera ---
    kamera = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not kamera.isOpened():
        print("[ERROR] Tidak bisa membuka kamera. Cek CAMERA_INDEX / izin kamera.")
        return

    print("[INFO] Kamera aktif. Tunjukkan isyarat tangan! Tekan [Q]/[ESC] untuk keluar.")

    while True:
        ret, frame = kamera.read()
        if not ret:
            print("[ERROR] Gagal membaca frame kamera.")
            break

        frame = cv2.flip(frame, 1)                      # Efek cermin (lebih natural)
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Bungkus frame jadi objek mp.Image lalu deteksi (mode VIDEO butuh timestamp ms).
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        nomor_frame += 1
        hasil = landmarker.detect_for_video(mp_image, nomor_frame * 33)

        teks_layar = "Menunggu tangan..."
        warna = (200, 200, 200)

        if hasil.hand_landmarks:
            lm = hasil.hand_landmarks[0]   # Daftar 21 landmark tangan pertama
            gambar_tangan(frame, lm)

            # Perbarui riwayat posisi pergelangan tangan (landmark 0) untuk lambaian.
            detektor.perbarui(lm[0].x)

            # --- PRIORITAS 1: Lambaian (gerakan dinamis) ---
            if detektor.cek_lambaian() and boleh_bersuara("lambaian"):
                respon("lambaian")
                detektor.reset()
                teks_layar = LABEL["lambaian"]
                warna = (0, 165, 255)

            else:
                # --- PRIORITAS 2: Isyarat statis (hanya bila tangan relatif diam) ---
                sedang_diam = detektor.gerakan_terkini() < AMBANG_DIAM
                isyarat = klasifikasi(lm) if sedang_diam else None

                if isyarat:
                    teks_layar = LABEL[isyarat]
                    warna = (0, 255, 0)

                    # Pastikan isyarat ditahan beberapa frame (bukan tidak sengaja).
                    if isyarat == isyarat_terakhir:
                        hitung_tahan += 1
                    else:
                        isyarat_terakhir = isyarat
                        hitung_tahan = 1

                    # Cukup ditahan + lolos cooldown -> beri respons suara.
                    if hitung_tahan >= TAHAN_FRAME and boleh_bersuara(isyarat):
                        respon(isyarat)
                        hitung_tahan = 0
                else:
                    isyarat_terakhir = None
                    hitung_tahan = 0
                    teks_layar = "Tangan terdeteksi"
                    warna = (0, 255, 0)
        else:
            # Tidak ada tangan -> bersihkan agar tidak salah deteksi.
            detektor.reset()
            isyarat_terakhir = None
            hitung_tahan = 0

        # --- Tampilkan status di layar ---
        cv2.putText(frame, teks_layar, (10, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, warna, 2)
        cv2.putText(frame, "Q/ESC: keluar", (10, frame.shape[0] - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)

        cv2.imshow("Ngobrol Lewat Isyarat Tangan", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") or key == 27:
            print("[INFO] Menutup program...")
            break

    landmarker.close()
    kamera.release()
    cv2.destroyAllWindows()
    pygame.mixer.quit()


if __name__ == "__main__":
    main()
