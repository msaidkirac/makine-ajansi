"""
Makine Ajansı — Yayın Motoru
============================
Her çalıştırıldığında:
  1. site/data/issues.json dosyasını okur, sıradaki sayı (gün) numarasını bulur.
  2. Müfredattan sıradaki konuyu seçer (10 konu döngüsel).
  3. Tur hesabı yapar: 1-100. gün = 1. tur, 101-200. gün = 2. tur (ileri seviye) ...
  4. Küresel İstihbarat ve Teknik Akademi ajanlarını çalıştırır.
  5. Yeni sayıyı issues.json'a (ve file:// desteği için issues.js'e) ekler.

Kullanım:
  python generator.py            # bugünün sayısını üret (bugün zaten çıktıysa atlar)
  python generator.py --force    # aynı gün içinde yine de yeni sayı üret
  python generator.py --status   # sıradaki sayının planını göster, üretme
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import config

# Windows konsolunda Türkçe karakterlerin düzgün görünmesi için
try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except (AttributeError, ValueError):
    pass

TR_MONTHS = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
]
TR_DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


# ---------------------------------------------------------------------------
# Veri katmanı
# ---------------------------------------------------------------------------
def load_issues() -> list[dict[str, Any]]:
    if not config.ISSUES_FILE.exists():
        return []
    try:
        data = json.loads(config.ISSUES_FILE.read_text(encoding="utf-8") or "[]")
        return data if isinstance(data, list) else []
    except json.JSONDecodeError as err:
        raise SystemExit(f"HATA: {config.ISSUES_FILE} bozuk JSON içeriyor: {err}")


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp_", suffix=path.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def save_issues(issues: list[dict[str, Any]]) -> None:
    payload = json.dumps(issues, ensure_ascii=False, indent=2)
    _atomic_write(config.ISSUES_FILE, payload)
    # index.html doğrudan çift tıklanarak (file://) açılırsa fetch çalışmaz;
    # bu yüzden aynı veriyi bir JS dosyası olarak da yazıyoruz.
    _atomic_write(config.ISSUES_JS_FILE, f"window.MAKINE_ISSUES = {payload};\n")


# ---------------------------------------------------------------------------
# Müfredat planlayıcı
# ---------------------------------------------------------------------------
def plan_next(issues: list[dict[str, Any]]) -> dict[str, Any]:
    """Sıradaki sayının gün, tur, konu ve derinlik bilgilerini hesaplar."""
    topics = config.CURRICULUM_TOPICS
    n_topics = len(topics)

    day = len(issues) + 1                                   # 1'den başlayan gün/sayı no
    round_no = (day - 1) // config.DAYS_PER_ROUND + 1       # 100. günden sonra 2. tur
    day_in_round = (day - 1) % config.DAYS_PER_ROUND + 1    # tur içindeki gün (1..100)
    topic_index = (day - 1) % n_topics                      # sıradaki konu
    depth = (day_in_round - 1) // n_topics + 1              # tur içinde kaçıncı işleniş (1..10)

    topic = topics[topic_index]
    previous_titles = [i.get("title", "") for i in issues if i.get("topic") == topic]

    return {
        "day": day,
        "round": round_no,
        "day_in_round": day_in_round,
        "topic_index": topic_index,
        "topic": topic,
        "depth": depth,
        "previous_titles": previous_titles,
    }


def turkish_date(dt: datetime) -> str:
    return f"{dt.day} {TR_MONTHS[dt.month - 1]} {dt.year}, {TR_DAYS[dt.weekday()]}"


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="Makine Ajansı günlük sayı üretici")
    parser.add_argument("--force", action="store_true", help="Bugün sayı çıkmış olsa da yenisini üret")
    parser.add_argument("--status", action="store_true", help="Sadece sıradaki planı göster")
    args = parser.parse_args()

    issues = load_issues()
    plan = plan_next(issues)
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")

    print("=" * 64)
    print(f" {config.PUBLICATION_NAME} — Sayı #{plan['day']}")
    print("=" * 64)
    print(f" Tarih      : {turkish_date(now)}")
    print(f" Tur        : {plan['round']}. tur (tur içi gün {plan['day_in_round']}/{config.DAYS_PER_ROUND})")
    print(f" Konu       : [{plan['topic_index'] + 1}/{len(config.CURRICULUM_TOPICS)}] {plan['topic']}")
    print(f" Derinlik   : {plan['depth']}. işleniş")
    print(f" Model      : {config.MODEL_NAME}")
    print("-" * 64)

    if args.status:
        return 0

    if not args.force and any(i.get("date") == today for i in issues):
        print(" Bugünün sayısı zaten yayımlanmış. Yine de üretmek için --force kullanın.")
        return 0

    # Ajanlar burada içe aktarılır ki --status, kütüphane/anahtar olmadan da çalışsın
    from agents import agent_global_intelligence, agent_technical_academy

    print(" [1/2] Küresel İstihbarat masası çalışıyor...")
    intel = agent_global_intelligence(plan["topic"], turkish_date(now))
    print(f"       ✓ {len(intel['markdown'])} karakter, {len(intel['sources'])} kaynak")

    print(" [2/2] Teknik Akademi + SVG şema hazırlanıyor...")
    academy = agent_technical_academy(
        plan["topic"], plan["round"], plan["depth"], plan["previous_titles"]
    )
    print(f"       ✓ \"{academy['title']}\" | şema: {'var' if academy['svg'] else 'yok'}")

    issue = {
        "id": plan["day"],
        "day": plan["day"],
        "round": plan["round"],
        "day_in_round": plan["day_in_round"],
        "depth": plan["depth"],
        "topic_index": plan["topic_index"],
        "topic": plan["topic"],
        "date": today,
        "date_display": turkish_date(now),
        "created_at": now.isoformat(timespec="seconds"),
        "model": config.MODEL_NAME,
        "title": academy["title"],
        "summary": academy["summary"],
        "key_terms": academy["key_terms"],
        "intelligence_md": intel["markdown"],
        "sources": intel["sources"],
        "academy_md": academy["markdown"],
        "svg": academy["svg"],
        "diagram_caption": academy["diagram_caption"],
    }

    issues.append(issue)
    save_issues(issues)

    print("-" * 64)
    print(f" ✓ Sayı #{issue['day']} yayımlandı → {config.ISSUES_FILE}")
    print(" Siteyi görüntülemek için:  python -m http.server 8000 --directory site")
    return 0


if __name__ == "__main__":
    sys.exit(main())
