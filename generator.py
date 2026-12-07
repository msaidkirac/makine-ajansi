"""
Makine Ajansı — Yayın Motoru
============================
Her çalıştırıldığında:
1. Küresel İstihbarat ve Teknik Akademi bölümlerini üretir.
2. Kaynak Mühendisliği masasını (10 modül döngüsü + her 3 günde bir Soru-Cevap) üretir.
3. site/data/issues.json ve site/data/issues.js dosyalarını günceller.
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

try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except (AttributeError, ValueError):
    pass

TR_MONTHS = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
]
TR_DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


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
    _atomic_write(config.ISSUES_JS_FILE, f"window.MAKINE_ISSUES = {payload};\n")


def plan_next(issues: list[dict[str, Any]]) -> dict[str, Any]:
    topics = config.CURRICULUM_TOPICS
    n_topics = len(topics)

    day = len(issues) + 1
    round_no = (day - 1) // config.DAYS_PER_ROUND + 1
    day_in_round = (day - 1) % config.DAYS_PER_ROUND + 1
    topic_index = (day - 1) % n_topics
    depth = (day_in_round - 1) // n_topics + 1

    topic = topics[topic_index]
    previous_titles = [i.get("title", "") for i in issues if i.get("topic") == topic]

    welding_modules = config.WELDING_MODULES
    welding_index = (day - 1) % len(welding_modules)
    welding_module = welding_modules[welding_index]
    # Her 3 günde bir Soru-Cevap modu (Sayı 3, 6, 9, 12...)
    welding_is_qa = (day % 3 == 0)

    return {
        "day": day,
        "round": round_no,
        "day_in_round": day_in_round,
        "topic_index": topic_index,
        "topic": topic,
        "depth": depth,
        "previous_titles": previous_titles,
        "welding_index": welding_index,
        "welding_module": welding_module,
        "welding_is_qa": welding_is_qa,
    }


def turkish_date(dt: datetime) -> str:
    return f"{dt.day} {TR_MONTHS[dt.month - 1]} {dt.year}, {TR_DAYS[dt.weekday()]}"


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
    print(f" Konu       : [{plan['topic_index'] + 1}/{len(config.CURRICULUM_TOPICS)}] {plan['topic']}")
    print(f" Kaynak Müh.: {plan['welding_module']} ({'SORU-CEVAP' if plan['welding_is_qa'] else 'MODÜL'})")
    print("-" * 64)

    if args.status:
        return 0

    if not args.force and any(i.get("date") == today for i in issues):
        print(" Bugünün sayısı zaten yayımlanmış. Yine de üretmek için --force kullanın.")
        return 0

    from agents import (
        agent_global_intelligence,
        agent_technical_academy,
        agent_welding_engineering,
    )

    print(" [1/3] Küresel İstihbarat masası çalışıyor...")
    intel = agent_global_intelligence(plan["topic"], turkish_date(now))
    print(f"       ✓ {len(intel['markdown'])} karakter")

    print(" [2/3] Teknik Akademi + SVG şema hazırlanıyor...")
    academy = agent_technical_academy(
        plan["topic"], plan["round"], plan["depth"], plan["previous_titles"]
    )
    print(f"       ✓ \"{academy['title']}\"")

    print(" [3/3] Kaynak Mühendisliği masası hazırlanıyor...")
    welding = agent_welding_engineering(
        plan["day"], plan["welding_module"], plan["welding_is_qa"]
    )
    print(f"       ✓ {len(welding['markdown'])} karakter ({'Soru-Cevap' if welding['is_qa'] else 'Modül'})")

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
        "welding_module": welding["module"],
        "welding_is_qa": welding["is_qa"],
        "welding_md": welding["markdown"],
    }

    issues.append(issue)
    save_issues(issues)

    print("-" * 64)
    print(f" ✓ Sayı #{issue['day']} yayımlandı → {config.ISSUES_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
