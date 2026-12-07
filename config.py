"""
Makine Ajansı — Yapılandırma
=============================
Günlük "Ağır İş Makineleri & Saha Mühendisliği" bülteninin merkezi ayarları.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    """Basit .env okuyucu (ek bağımlılık gerektirmez). Var olan ortam değişkenlerini ezmez."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Gemini API
# ---------------------------------------------------------------------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL_NAME = "gemini-3.8-flash"

# ---------------------------------------------------------------------------
# Yayın ayarları
# ---------------------------------------------------------------------------
PUBLICATION_NAME = "Makine Ajansı"
PUBLICATION_SUBTITLE = "Ağır İş Makineleri & Saha Mühendisliği Günlük Bülteni"
LANGUAGE = "tr"

DAYS_PER_ROUND = 100
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 8
USE_GOOGLE_SEARCH_GROUNDING = True

# ---------------------------------------------------------------------------
# Dosya yolları
# ---------------------------------------------------------------------------
SITE_DIR = BASE_DIR / "site"
DATA_DIR = SITE_DIR / "data"
ISSUES_FILE = DATA_DIR / "issues.json"
ISSUES_JS_FILE = DATA_DIR / "issues.js"

# ---------------------------------------------------------------------------
# Müfredat — 10 maddelik ana konu havuzu
# ---------------------------------------------------------------------------
CURRICULUM_TOPICS = [
    "Hidrolik Sistemler: Pompalar, Valfler, Silindirler ve Basınç Yönetimi",
    "Dizel Motorlar ve Emisyon Teknolojileri (Stage V / Tier 4, DPF, SCR, AdBlue)",
    "Ekskavatörler: Kazı Kinematiği, Bom-Arm-Kova Geometrisi ve Verimlilik",
    "Vinçler ve Kaldırma Mühendisliği: Yük Diyagramları, Stabilite ve Rigging",
    "Toprak İşleri: Dozer, Greyder, Silindir ve Kompaksiyon Bilimi",
    "Yürüyüş Takımları ve Güç Aktarımı: Palet, Lastik, Şanzıman ve Final Drive",
    "Kestirimci Bakım, Yağ Analizi, Telematik ve Arıza Teşhisi",
    "Saha Güvenliği, İSG Mevzuatı ve Risk Yönetimi",
    "Elektrifikasyon, Hibrit Makineler, Otonomi ve Makine Kontrol Sistemleri (GNSS)",
    "Saha Planlama, Filo Yönetimi, Hakediş ve Maliyet Mühendisliği",
]

# ---------------------------------------------------------------------------
# Kaynak Mühendisliği — 10 Modüllük Saha & Atölye Müfredatı
# ---------------------------------------------------------------------------
WELDING_MODULES = [
    "Modül 1: Aşınma Plakaları (Hardox 450/500 / Quard) ve Kova Bıçağı (Cutting Edge) Değişim Kaynağı",
    "Modül 2: Ekskavatör & Loader Kova Adaptörü ve Tırnak Yuvası Kaynak Prosedürü",
    "Modül 3: İş Makinesi Bom, Arm ve Ana Şase Yorulma Çatlağı Onarımı (Stop-Hole ve Takviye Levhaları)",
    "Modül 4: Arazöz Tankı ve Sürekli Sızdıran Su Tesisatı / İnce Sac Sızdırmazlık Kaynakları",
    "Modül 5: Sert Dolgu (Hardfacing) Uygulamaları: Dozer Bıçakları, Riper Uçları ve Tampon Paso",
    "Modül 6: Şantiyede Kaynak Sarf Malzemelerinin Saklanması, Bazik Elektrot Kurutma ve Hidrojen Çatlağı Kontrolü",
    "Modül 7: Açık Saha Koşullarında Örtülü Elektrot (SMAW) ve Özlü Tel (FCAW) Parametre Seçimi ve Rüzgar Koruması",
    "Modül 8: Dökme Çelik ve Yüksek Mukavemetli İnce Taneli Yapı Çeliklerinin (S690QL) Onarım Kaynağı",
    "Modül 9: Doğalgaz Deplasesi ve Basınçlı Boru Hattı Kaynakları (API 1104, Kök-Sıcak-Dolgu Pasolar ve NDT)",
    "Modül 10: Enerji Nakil Hattı Direkleri ve Pilon Ankraj Ayakları Yapısal Çelik Kaynakları (EN 1090 / AWS D1.1)",
]
