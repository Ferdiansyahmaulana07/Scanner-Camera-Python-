# -*- coding: utf-8 -*-
"""
=====================================================================
  DETEKSI LAMBAIAN TANGAN REAL-TIME + SUARA "HALO"
=====================================================================
Program ini:
  1. Membuka webcam secara real-time (OpenCV).
  2. Melacak titik-titik koordinat tangan (MediaPipe Hands).
  3. Menganalisis gerakan bolak-balik kiri-kanan (sumbu X) -> "Lambaian".
  4. Saat lambaian terdeteksi -> langsung mengucapkan "Halo" (gTTS).
  5. Memberi jeda (cooldown) ~2.5 detik agar suara tidak berisik.

Struktur dibuat modular agar mudah dipahami pemula:
  - KelasSuara       : urusan audio / TTS.
  - DetektorLambaian : logika matematika deteksi lambaian.
  - main()           : menyatukan kamera + deteksi + suara.

Kontrol keyboard (saat jendela kamera aktif):
  [Q] atau [ESC] -> Keluar
=====================================================================
"""

import io                  # Menampung audio "Halo" di memori
import time                # Mengukur waktu (untuk cooldown & kecepatan gerak)
import threading           # Memutar suara tanpa membekukan video
from collections import deque   # Antrian untuk menyimpan riwayat posisi tangan

import cv2                 # OpenCV: akses webcam & menggambar
import mediapipe as mp     # MediaPipe: pelacakan tangan (Hand Tracking)
from gtts import gTTS      # Text-to-Speech Bahasa Indonesia
import pygame             # Memutar audio MP3


# =====================================================================
# 1. PENGATURAN (boleh diubah-ubah sesuai selera)
# =====================================================================

CAMERA_INDEX = 0           # 0 = webcam default

# --- Parameter logika lambaian ---
JEDA_COOLDOWN = 2.5        # Detik. Jeda diam setelah mengucapkan "Halo".
MIN_PERGANTIAN_ARAH = 3    # Berapa kali tangan harus berbalik arah (kiri<->kanan).
JENDELA_WAKTU = 1.5        # Detik. Pergantian arah harus terjadi dalam rentang ini.
MIN_GESER_X = 0.03         # Ambang gerakan minimal (0-1) agar dihitung sbagai gerak.
PANJANG_RIWAYAT = 32       # Banyak posisi terakhir yang disimpan untuk dianalisis.


# =====================================================================
# 2. MODUL SUARA (Text-to-Speech)
# =====================================================================

class KelasSuara:
    """Mengurus pembuatan & pemutaran suara 'Halo'."""

    def __init__(self, teks="Halo"):
        # Siapkan modul audio pygame.
        pygame.mixer.init()

        # Buat audio "Halo" SATU KALI saja di awal, lalu simpan di memori.
        # Tujuannya: saat lambaian terdeteksi, suara bisa langsung diputar
        # tanpa menunggu unduhan dari internet (lebih instan).
        self._audio_buffer = self._buat_audio(teks)

    def _buat_audio(self, teks):
        """Hasilkan MP3 dari teks lalu kembalikan sebagai bytes (di memori)."""
        tts = gTTS(text=teks, lang="id", slow=False)
        buffer = io.BytesIO()
        tts.write_to_fp(buffer)
        return buffer.getvalue()   # Simpan sebagai bytes mentah

    def putar(self):
        """Putar suara 'Halo'. Dijalankan di thread agar video tetap lancar."""
        def _kerja():
            try:
                # Bungkus ulang bytes jadi stream baru setiap kali diputar.
                pygame.mixer.music.load(io.BytesIO(self._audio_buffer), "mp3")
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    time.sleep(0.05)
            except Exception as e:
                print(f"[SUARA ERROR] {e}")

        threading.Thread(target=_kerja, daemon=True).start()


# =====================================================================
# 3. MODUL LOGIKA DETEKSI LAMBAIAN
# =====================================================================

class DetektorLambaian:
    """
    Mendeteksi lambaian berdasarkan gerakan bolak-balik koordinat X tangan.

    Ide dasarnya:
      - Simpan riwayat posisi X (horizontal) tangan + waktunya.
      - Hitung berapa kali arah gerak berbalik (kiri -> kanan -> kiri ...).
      - Jika jumlah pergantian arah cukup banyak dalam waktu singkat,
        berarti tangan sedang melambai.
    """

    def __init__(self):
        # deque = antrian otomatis membuang data lama bila penuh.
        # Tiap elemen berisi pasangan (waktu, posisi_x).
        self.riwayat = deque(maxlen=PANJANG_RIWAYAT)
        self.arah_terakhir = 0     # -1 = ke kiri, +1 = ke kanan, 0 = belum ada

    def perbarui(self, x_sekarang):
        """Tambahkan posisi X baru ke riwayat. Panggil tiap frame."""
        self.riwayat.append((time.time(), x_sekarang))

    def cek_lambaian(self):
        """
        Kembalikan True jika pola lambaian terdeteksi.
        Logika: hitung pergantian arah pada data dalam JENDELA_WAKTU terakhir.
        """
        sekarang = time.time()

        # Ambil hanya data yang masih "baru" (dalam jendela waktu).
        data_baru = [(t, x) for (t, x) in self.riwayat
                     if sekarang - t <= JENDELA_WAKTU]
        if len(data_baru) < 3:
            return False  # Data terlalu sedikit untuk menyimpulkan apa pun.

        pergantian_arah = 0
        arah_sebelumnya = 0

        # Bandingkan tiap pasang titik berurutan untuk melihat arah gerak.
        for i in range(1, len(data_baru)):
            selisih_x = data_baru[i][1] - data_baru[i - 1][1]

            # Abaikan gerakan kecil (noise / tangan diam-bergetar).
            if abs(selisih_x) < MIN_GESER_X:
                continue

            # Tentukan arah saat ini: +1 (kanan) atau -1 (kiri).
            arah_kini = 1 if selisih_x > 0 else -1

            # Jika arah berubah dibanding sebelumnya -> satu pergantian arah.
            if arah_sebelumnya != 0 and arah_kini != arah_sebelumnya:
                pergantian_arah += 1
            arah_sebelumnya = arah_kini

        # Lambaian = arah berganti cukup sering dalam waktu singkat.
        return pergantian_arah >= MIN_PERGANTIAN_ARAH

    def reset(self):
        """Kosongkan riwayat (dipakai setelah lambaian terdeteksi)."""
        self.riwayat.clear()
        self.arah_terakhir = 0


# =====================================================================
# 4. PROGRAM UTAMA
# =====================================================================

def main():
    # --- Siapkan modul suara (sekaligus pra-unduh audio "Halo") ---
    print("[INFO] Menyiapkan suara 'Halo'... (butuh internet sekali di awal)")
    suara = KelasSuara("Halo")

    # --- Siapkan MediaPipe Hands ---
    mp_hands = mp.solutions.hands
    mp_gambar = mp.solutions.drawing_utils  # Untuk menggambar titik tangan
    hands = mp_hands.Hands(
        max_num_hands=1,               # Cukup lacak 1 tangan
        min_detection_confidence=0.7,  # Ambang keyakinan deteksi
        min_tracking_confidence=0.5,   # Ambang keyakinan pelacakan
    )

    # --- Siapkan detektor lambaian & penanda waktu cooldown ---
    detektor = DetektorLambaian()
    waktu_terakhir_halo = 0  # Kapan terakhir mengucapkan "Halo"

    # --- Buka kamera ---
    kamera = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not kamera.isOpened():
        print("[ERROR] Tidak bisa membuka kamera. Cek CAMERA_INDEX / izin kamera.")
        return

    print("[INFO] Kamera aktif. Lambaikan tangan ke kamera! Tekan [Q]/[ESC] untuk keluar.")

    while True:
        ret, frame = kamera.read()
        if not ret:
            print("[ERROR] Gagal membaca frame kamera.")
            break

        # Cerminkan (flip) gambar agar terasa seperti bercermin (lebih natural).
        frame = cv2.flip(frame, 1)

        # MediaPipe butuh format RGB, sedangkan OpenCV memakai BGR.
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Proses frame untuk mencari tangan.
        hasil = hands.process(frame_rgb)

        status_teks = "Menunggu tangan..."
        warna = (200, 200, 200)

        if hasil.multi_hand_landmarks:
            # Ambil tangan pertama yang terdeteksi.
            tangan = hasil.multi_hand_landmarks[0]

            # Gambar kerangka tangan di layar (titik + garis sambungan).
            mp_gambar.draw_landmarks(frame, tangan, mp_hands.HAND_CONNECTIONS)

            # Landmark index 0 = pergelangan tangan (wrist).
            # Koordinatnya dinormalisasi 0..1 terhadap lebar/tinggi frame.
            x_pergelangan = tangan.landmark[mp_hands.HandLandmark.WRIST].x

            # Masukkan posisi X terbaru ke detektor.
            detektor.perbarui(x_pergelangan)

            status_teks = "Tangan terdeteksi"
            warna = (0, 255, 0)

            # --- Cek apakah sedang melambai ---
            sekarang = time.time()
            sudah_lewat_cooldown = (sekarang - waktu_terakhir_halo) > JEDA_COOLDOWN

            if detektor.cek_lambaian() and sudah_lewat_cooldown:
                print("[DETEKSI] Lambaian tangan! -> Mengucapkan 'Halo'")
                suara.putar()                  # Putar suara "Halo"
                waktu_terakhir_halo = sekarang  # Mulai hitung cooldown
                detektor.reset()                # Kosongkan riwayat agar bersih

                status_teks = "HALO! 👋"
                warna = (0, 165, 255)
        else:
            # Tidak ada tangan -> bersihkan riwayat agar tidak salah deteksi.
            detektor.reset()

        # --- Tampilkan status & sisa cooldown di layar ---
        cv2.putText(frame, status_teks, (10, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, warna, 2)

        sisa_cd = JEDA_COOLDOWN - (time.time() - waktu_terakhir_halo)
        if sisa_cd > 0:
            cv2.putText(frame, f"Cooldown: {sisa_cd:.1f}s", (10, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        cv2.imshow("Deteksi Lambaian Tangan (Tekan Q untuk keluar)", frame)

        # Keluar bila menekan Q atau ESC.
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") or key == 27:
            print("[INFO] Menutup program...")
            break

    # Bersihkan semua sumber daya.
    hands.close()
    kamera.release()
    cv2.destroyAllWindows()
    pygame.mixer.quit()


if __name__ == "__main__":
    main()
