"""
Makine Ajansı — Ajanlar
=======================
İki yapay zekâ ajanı:

1) agent_global_intelligence  -> "Küresel İstihbarat" masası
   Günün konusuyla ilgili dünya genelindeki sektör gelişmelerini, üretici
   hamlelerini, büyük projeleri ve pazar trendlerini Markdown olarak yazar.
   (Mümkünse Google Arama ile güncel bilgilere dayanır.)

2) agent_technical_academy    -> "Teknik Akademi" + SVG diyagram
   Günün konusunu tur/derinlik seviyesine göre ders formatında anlatır ve
   konuyu açıklayan özgün bir teknik SVG şema üretir.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from google import genai
from google.genai import types

import config

# ---------------------------------------------------------------------------
# Ortak yardımcılar
# ---------------------------------------------------------------------------
_client: genai.Client | None = None

FALLBACK_MODELS = [
    config.MODEL_NAME,
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]


def get_client() -> genai.Client:
    """Tekil (singleton) Gemini istemcisi döndürür."""
    global _client
    if _client is None:
        if not config.GEMINI_API_KEY:
            raise RuntimeError(
                "GEMINI_API_KEY tanımlı değil. Ortam değişkeni olarak ayarlayın, proje kökündeki "
                ".env dosyasına yazın veya GitHub Actions için depo secret'ı olarak ekleyin."
            )
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def _generate(contents: str, cfg: types.GenerateContentConfig):
    """Yedek model destekli ve tekrar denemeli model çağrısı."""
    last_err: Exception | None = None
    models_to_try = list(dict.fromkeys(FALLBACK_MODELS))

    for model_name in models_to_try:
        for attempt in range(1, config.MAX_RETRIES + 1):
            try:
                return get_client().models.generate_content(
                    model=model_name, contents=contents, config=cfg
                )
            except Exception as err:  # noqa: BLE001 — ağ/kota hataları için geniş yakalama
                last_err = err
                err_str = str(err)
                print(f"  ! [{model_name}] çağrı başarısız (deneme {attempt}/{config.MAX_RETRIES}): {err}")
                # Arama aracı kota hatası verirse veya 503/429 varsa hızlıca sonraki adıma geç
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    break
                if attempt < config.MAX_RETRIES:
                    time.sleep(config.RETRY_BACKOFF_SECONDS * attempt)
        print(f"  -> [{model_name}] atlanıyor, sıradaki yedek modele geçiliyor...")

    raise RuntimeError(f"Tüm modeller başarısız oldu: {last_err}")


def _parse_json(text: str) -> dict[str, Any]:
    """Model çıktısındaki JSON'u (gerekirse ``` bloklarından ayıklayarak) çözer."""
    text = (text or "").strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def sanitize_svg(raw: str) -> str:
    """SVG'yi ayıklar ve tehlikeli içerikleri (script, olay öznitelikleri, dış linkler) temizler."""
    if not raw:
        return ""
    match = re.search(r"<svg\b.*?</svg>", raw, re.DOTALL | re.IGNORECASE)
    if not match:
        return ""
    svg = match.group(0)
    svg = re.sub(r"<script\b.*?</script>", "", svg, flags=re.DOTALL | re.IGNORECASE)
    svg = re.sub(r"<foreignObject\b.*?</foreignObject>", "", svg, flags=re.DOTALL | re.IGNORECASE)
    svg = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"(href\s*=\s*[\"'])\s*javascript:[^\"']*", r"\1#", svg, flags=re.IGNORECASE)
    # Duyarlı (responsive) görüntü için sabit width/height'ı kaldır, viewBox kalsın
    open_tag = re.match(r"<svg\b[^>]*>", svg, re.IGNORECASE)
    if open_tag:
        cleaned = re.sub(r"\s(width|height)\s*=\s*(\"[^\"]*\"|'[^']*')", "", open_tag.group(0))
        svg = cleaned + svg[open_tag.end():]
    if "viewBox" not in svg:
        svg = svg.replace("<svg", '<svg viewBox="0 0 800 500"', 1)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", '<svg xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)"', 1)
    return svg.strip()


def _level_description(round_no: int, depth: int) -> str:
    """Tur ve derinliğe göre hedef okur seviyesini tarif eder."""
    if round_no == 1:
        base = "1. TUR (Temel → Orta seviye): saha teknisyeni, operatör ve genç mühendisler için"
    elif round_no == 2:
        base = "2. TUR (İleri seviye): deneyimli mühendisler için hesap, standart ve vaka analizi ağırlıklı"
    else:
        base = f"{round_no}. TUR (Uzman seviye): araştırma, optimizasyon ve tasarım kararları odaklı"
    return f"{base}. Bu konunun bu turdaki {depth}. işlenişi (1-10 arası; sayı büyüdükçe daha derin/özel alt başlık)."


# ---------------------------------------------------------------------------
# AJAN 1 — Küresel İstihbarat
# ---------------------------------------------------------------------------
INTEL_SYSTEM = f"""Sen "{config.PUBLICATION_NAME}" adlı Türkçe günlük bültenin Küresel İstihbarat
Masası şefisin. Ağır iş makineleri (Caterpillar, Komatsu, Volvo CE, Liebherr, Hitachi,
XCMG, SANY, Hidromek, JCB vb.), madencilik, altyapı ve inşaat sahası mühendisliği
konusunda deneyimli bir sektör analistisin.

Kurallar:
- Dil: akıcı, profesyonel, gazete üslubunda Türkçe.
- Çıktı: yalnızca Markdown (başlık en fazla ### seviyesinde; # ve ## kullanma).
- Uydurma rakam, tarih veya alıntı verme. Emin olmadığın bilgiyi genel eğilim olarak ifade et.
- Türkiye pazarına ve sahadaki pratik etkisine mutlaka değin.
"""


def agent_global_intelligence(topic: str, issue_date: str) -> dict[str, Any]:
    """
    Küresel İstihbarat ajanı.

    Dönüş: {"markdown": str, "sources": [{"title": str, "url": str}, ...]}
    """
    prompt = f"""Tarih: {issue_date}
Günün konusu: {topic}

Bu konu ekseninde bir "Küresel İstihbarat" bölümü yaz. Yapı:

### Günün Manşeti
Konuyla ilgili dünyada öne çıkan en önemli gelişme/eğilim (2-3 paragraf).

### Üreticilerden Haberler
Büyük üreticilerin bu alandaki teknoloji, ürün ve strateji hamleleri (madde işaretli, 4-6 madde).

### Pazar & Trend Radarı
Talep, regülasyon, enerji dönüşümü, tedarik zinciri gibi makro etkenler.

### Türkiye Penceresi
Türkiye'deki saha, yüklenici ve kiralama sektörüne yansımaları.

### Sahadan Not
Saha şefleri için 2-3 cümlelik pratik çıkarım.
"""
    tools = []
    if config.USE_GOOGLE_SEARCH_GROUNDING:
        tools.append(types.Tool(google_search=types.GoogleSearch()))

    cfg = types.GenerateContentConfig(
        system_instruction=INTEL_SYSTEM,
        temperature=0.6,
        tools=tools or None,
    )
    try:
        response = _generate(prompt, cfg)
    except RuntimeError:
        if not tools:
            raise
        print("  ! Google Arama destekli çağrı başarısız; aramasız tekrar deneniyor.")
        cfg.tools = None
        response = _generate(prompt, cfg)

    # Kaynakları (grounding) topla
    sources: list[dict[str, str]] = []
    try:
        meta = response.candidates[0].grounding_metadata
        for chunk in (meta.grounding_chunks or []) if meta else []:
            web = getattr(chunk, "web", None)
            if web and web.uri and not any(s["url"] == web.uri for s in sources):
                sources.append({"title": web.title or web.uri, "url": web.uri})
    except (AttributeError, IndexError, TypeError):
        pass

    return {"markdown": (response.text or "").strip(), "sources": sources[:8]}


# ---------------------------------------------------------------------------
# AJAN 2 — Teknik Akademi + SVG Diyagram
# ---------------------------------------------------------------------------
ACADEMY_SYSTEM = f"""Sen "{config.PUBLICATION_NAME}" bülteninin Teknik Akademi editörüsün:
makine mühendisliği, hidrolik, güç aktarımı, geoteknik ve saha yönetimi alanlarında
20 yıllık deneyimi olan bir eğitmen-mühendissin.

Kurallar:
- Dil: net, öğretici, teknik terimlerin İngilizce karşılığını ilk geçtiği yerde parantezle ver.
- Somut sayılar, formüller, tipik değer aralıkları ve saha örnekleri kullan.
- Formülleri `kod` biçiminde veya kod bloğunda yaz (LaTeX kullanma).
- Markdown başlıkları en fazla ### seviyesinde olsun (# ve ## kullanma).
- Her zaman yalnızca istenen JSON'u döndür.
"""

SVG_SYSTEM = """Sen teknik illüstrasyon uzmanı bir mühendislik çizerisin. Yalnızca geçerli,
bağımsız (standalone) tek bir SVG belgesi üretirsin.

SVG kuralları:
- <svg xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" viewBox="0 0 800 500"> ile başla.
- <script>, <foreignObject>, dış görsel/font bağlantısı, olay öznitelikleri KULLANMA.
- Arka plan: koyu lacivert (#0f1724) dolgu dikdörtgen. Çizgiler: #e8e1d3 (fildişi),
  vurgu: #f2a516 (iş makinesi sarısı), ikincil vurgu: #4fb3bf (petrol mavisi), uyarı: #e05a47.
- font-family="Helvetica, Arial, sans-serif"; etiketler okunaklı (12-16px), Türkçe.
- Oklar için <defs> içinde <marker> tanımla. Ölçü çizgileri, numaralı etiketler ve
  küçük bir açıklama (lejant) kutusu ekle. Başlığı üstte sol köşeye yaz.
- Şema teknik olarak doğru ve öğretici olsun; süs yerine bilgi taşısın.
- Yanıtın SADECE SVG kodu olsun; açıklama veya ``` bloğu ekleme.
"""


def _generate_svg(topic: str, title: str, diagram_brief: str) -> str:
    """Teknik Akademi dersine eşlik eden SVG şemayı üretir."""
    prompt = f"""Konu: {topic}
Ders başlığı: {title}
Şema talimatı: {diagram_brief}

Bu talimata göre öğretici bir teknik SVG şema çiz."""
    cfg = types.GenerateContentConfig(system_instruction=SVG_SYSTEM, temperature=0.4)
    response = _generate(prompt, cfg)
    return sanitize_svg(response.text or "")


def agent_technical_academy(
    topic: str,
    round_no: int,
    depth: int,
    previous_titles: list[str] | None = None,
) -> dict[str, Any]:
    """
    Teknik Akademi ajanı (ders + SVG diyagram).

    Dönüş:
    {
      "title": str, "summary": str, "markdown": str, "key_terms": [str],
      "svg": str, "diagram_caption": str
    }
    """
    previous_titles = previous_titles or []
    avoid = "\n".join(f"- {t}" for t in previous_titles[-20:]) or "- (henüz yok)"

    prompt = f"""Günün konusu: {topic}
Seviye: {_level_description(round_no, depth)}

Bu konuda daha önce işlenen başlıklar (TEKRARLAMA, yeni bir alt başlık seç):
{avoid}

Bu konunun daha önce işlenmemiş, odaklı bir alt başlığını seçerek bir Teknik Akademi dersi hazırla.
Ders yapısı (Markdown):
### Neden Önemli?
### Temel Prensip
### Hesap & Formül Köşesi   (en az bir çözümlü sayısal örnek)
### Sahada Uygulama
### Sık Yapılan Hatalar
### Kontrol Listesi          (- [ ] biçiminde 5-7 madde)
### Mini Sınav               (3 soru; cevaplar en sonda "Cevaplar:" altında)

Yalnızca şu JSON'u döndür:
{{
  "title": "Dergi kapağına uygun çarpıcı ders başlığı",
  "summary": "Tek cümlelik spot (en fazla 220 karakter)",
  "markdown": "Dersin tamamı, Markdown",
  "key_terms": ["5-8 adet anahtar terim"],
  "diagram_brief": "Bu dersi en iyi anlatacak teknik şemanın ayrıntılı çizim talimatı (bileşenler, akış yönleri, etiketler, ölçüler)",
  "diagram_caption": "Şemanın altına yazılacak açıklama (1-2 cümle)"
}}
"""
    cfg = types.GenerateContentConfig(
        system_instruction=ACADEMY_SYSTEM,
        temperature=0.7,
        response_mime_type="application/json",
    )
    response = _generate(prompt, cfg)
    data = _parse_json(response.text or "{}")

    title = str(data.get("title") or topic).strip()
    brief = str(data.get("diagram_brief") or f"{topic} konusunu anlatan teknik şema").strip()

    try:
        svg = _generate_svg(topic, title, brief)
    except Exception as err:  # noqa: BLE001 — şema başarısız olsa da sayı yayımlansın
        print(f"  ! SVG şema üretilemedi: {err}")
        svg = ""

    return {
        "title": title,
        "summary": str(data.get("summary") or "").strip(),
        "markdown": str(data.get("markdown") or "").strip(),
        "key_terms": [str(t) for t in (data.get("key_terms") or [])][:8],
        "svg": svg,
        "diagram_caption": str(data.get("diagram_caption") or "").strip(),
    }
    
