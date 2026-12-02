"""
Makine Ajansı — Yapılandırma
=============================
Günlük "Ağır İş Makineleri & Saha Mühendisliği" bülteninin merkezi ayarları.

API anahtarı yalnızca GEMINI_API_KEY ortam değişkeninden okunur:
  - GitHub Actions: depo ayarlarındaki GEMINI_API_KEY secret'ı
  - Yerel çalışma: ortam değişkeni veya proje kökündeki .env dosyası
    (örnek satır: GEMINI_API_KEY=anahtariniz) — .env git'e eklenmez.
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
MODEL_NAME = "gemini-3.8-flash"  # gemini-3.8-flash yeni kullanıcılara kapatıldı (404)

# ---------------------------------------------------------------------------
# Yayın ayarları
# ---------------------------------------------------------------------------
PUBLICATION_NAME = "Makine Ajansı"
PUBLICATION_SUBTITLE = "Ağır İş Makineleri & Saha Mühendisliği Günlük Bülteni"
LANGUAGE = "tr"

# Bir "tur" kaç gün sürer? 100. günden sonra 2. tura (ileri seviye) geçilir.
DAYS_PER_ROUND = 100

# Model çağrılarında tekrar deneme ayarları
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 8

# Küresel İstihbarat ajanında Google Arama ile güncel bilgi kullanılsın mı?
USE_GOOGLE_SEARCH_GROUNDING = True

# ---------------------------------------------------------------------------
# Dosya yolları
# ---------------------------------------------------------------------------
SITE_DIR = BASE_DIR / "site"
DATA_DIR = SITE_DIR / "data"
ISSUES_FILE = DATA_DIR / "issues.json"
# file:// ile açıldığında fetch çalışmadığı için aynı verinin JS kopyası
ISSUES_JS_FILE = DATA_DIR / "issues.js"

# ---------------------------------------------------------------------------
# Müfredat — 10 maddelik konu havuzu
# Her gün sıradaki konu seçilir; 10 günde bir havuz başa sarar.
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
