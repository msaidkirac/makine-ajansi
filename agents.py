"""
Makine Ajansı — Ajanlar
=======================
Üç yapay zekâ ajanı:
1) agent_global_intelligence -> Küresel İstihbarat
2) agent_technical_academy   -> Teknik Akademi + SVG Diyagram
3) agent_welding_engineering -> Kaynak Mühendisliği (10 Modül + 3 Günde Bir Soru-Cevap)
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from google import genai
from google.genai import types

import config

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
            raise RuntimeError("GEMINI_API_KEY tanımlı değil.")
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
            except Exception as err:  # noqa: BLE001
                last_err = err
                err_str = str(err)
                print(f"  ! [{model_name}] çağrı başarısız (deneme {attempt}/{config.MAX_RETRIES}): {err}")
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    break
                if attempt < config.MAX_RETRIES:
                    time.sleep(config.RETRY_BACKOFF_SECONDS * attempt)
        print(f"  -> [{model_name}] atlanıyor, sıradaki yedek modele geçiliyor...")

    raise RuntimeError(f"Tüm modeller başarısız oldu: {last_err}")


def _parse_json(text: str) -> dict[str, Any]:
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
    open_tag = re.match(r"<svg\b[^>]*>", svg, re.IGNORECASE)
    if open_tag:
        cleaned = re.sub(r"\s(width|height)\s*=\s*(\"[^\"]*\"|'[^']*')", "", open_tag.group(0))
        svg = cleaned + svg[open_tag.end():]
    if "viewBox" not in svg:
        svg = svg.replace("<svg", '<svg viewBox="0 0 800 500"', 1)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return svg.strip()


def _level_description(round_no: int, depth: int) -> str:
    if round_no == 1:
        base = "1. TUR (Temel → Orta seviye): saha teknisyeni, operatör ve genç mühendisler için"
    elif round_no == 2:
        base = "2. TUR (İleri seviye): deneyimli mühendisler için hesap, standart ve vaka analizi ağırlıklı"
    else:
        base = f"{round_no}. TUR (Uzman seviye): araştırma, optimizasyon ve tasarım kararları odaklı"
    return f"{base}. Bu konunun bu turdaki {depth}. işlenişi."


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
- Türkiye pazarına ve sahadaki pratik etkisine mutlaka değin.
"""


def agent_global_intelligence(topic: str, issue_date: str) -> dict[str, Any]:
    prompt = f"""Tarih: {issue_date}
Günün konusu: {topic}

Bu konu ekseninde bir "Küresel İstihbarat" bölümü yaz. Yapı:

### Günün Manşeti
### Üreticilerden Haberler
### Pazar & Trend Radarı
### Türkiye Penceresi
### Sahadan Not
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
        cfg.tools = None
        response = _generate(prompt, cfg)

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
- Formülleri `kod` biçiminde yaz (LaTeX kullanma).
- Markdown başlıkları en fazla ### seviyesinde olsun (# ve ## kullanma).
- Her zaman yalnızca istenen JSON'u döndür.
"""

SVG_SYSTEM = """Sen teknik illüstrasyon uzmanı bir mühendislik çizerisin. Yalnızca geçerli,
bağımsız (standalone) tek bir SVG belgesi üretirsin.

SVG kuralları:
- <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500"> ile başla.
- <script>, <foreignObject>, dış görsel/font bağlantısı, olay öznitelikleri KULLANMA.
- Arka plan: koyu lacivert (#0f1724) dolgu dikdörtgen. Çizgiler: #e8e1d3 (fildişi),
  vurgu: #f2a516 (iş makinesi sarısı), ikincil vurgu: #4fb3bf (petrol mavisi), uyarı: #e05a47.
- font-family="Helvetica, Arial, sans-serif"; etiketler okunaklı (12-16px), Türkçe.
- Yanıtın SADECE SVG kodu olsun; açıklama veya ``` bloğu ekleme.
"""


def _generate_svg(topic: str, title: str, diagram_brief: str) -> str:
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
    previous_titles = previous_titles or []
    avoid = "\n".join(f"- {t}" for t in previous_titles[-20:]) or "- (henüz yok)"

    prompt = f"""Günün konusu: {topic}
Seviye: {_level_description(round_no, depth)}

Bu konuda daha önce işlenen başlıklar (TEKRARLAMA):
{avoid}

Ders yapısı (Markdown):
### Neden Önemli?
### Temel Prensip
### Hesap & Formül Köşesi
### Sahada Uygulama
### Sık Yapılan Hatalar
### Kontrol Listesi
### Mini Sınav

Yalnızca şu JSON'u döndür:
{{
  "title": "Dergi kapağına uygun çarpıcı ders başlığı",
  "summary": "Tek cümlelik spot (en fazla 220 karakter)",
  "markdown": "Dersin tamamı, Markdown",
  "key_terms": ["5-8 adet anahtar terim"],
  "diagram_brief": "Teknik şema çizim talimatı",
  "diagram_caption": "Şemanın altına yazılacak açıklama"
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
    except Exception as err:  # noqa: BLE001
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


# ---------------------------------------------------------------------------
# AJAN 3 — Kaynak Mühendisliği (10 Modül + 3 Günde Bir Soru-Cevap)
# ---------------------------------------------------------------------------
WELDING_SYSTEM = """Sen ağır iş makineleri bakım atölyesi, altyapı şantiyeleri, doğalgaz
deplase hatları ve enerji nakil hattı çelik konstrüksiyonlarında uzmanlaşmış bir Uluslararası
Kaynak Mühendisisin (IWE).

Kurallar:
- Akıcı, net, sahadaki usta ve makine mühendisinin doğrudan uygulayabileceği pratik Türkçe kullan.
- Elektrot/tel kodlarını (AWS E7018, E6010, E71T-1, Hardox/Quard dolgu telleri vb.), amper/voltaj
  değerlerini, ön ısıtma ve pasolar arası sıcaklıkları somut ver.
- Sarf malzemelerinin depolanması, fırınlanması (bakalit/termos kullanımı) ve nem kontrolünü mutlaka vurgula.
- Markdown başlıkları en fazla ### seviyesinde olsun (# ve ## kullanma).
- Formülleri `kod` biçiminde yaz (LaTeX kullanma).
"""


def agent_welding_engineering(day: int, module_title: str, is_qa_day: bool) -> dict[str, Any]:
    """
    Kaynak Mühendisliği ajanı:
    - Normal günlerde: 10 modüllük saha kaynak eğitimi + gerçek vaka + malzeme saklama/kullanım rehberi.
    - Her 3 günde bir (is_qa_day=True): Sahadan gerçek arıza/uygulama senaryolu Soru-Cevap (Atölye Testi).
    """
    if is_qa_day:
        prompt = f"""Bugün Makine Ajansı'nın {day}. günü ve Kaynak Mühendisliği bölümünde
"3 Günde Bir Saha Soru-Cevap Özel Eki" yayınlanıyor.
Odak Modül: {module_title}

Şantiyedeki gerçek uygulamalardan (ekskavatör/loader kova ve adaptör kaynakları, çatlayan şase onarımı,
sızdıran arazöz tankı/tesisatı, elektrot saklama hataları, doğalgaz deplasesi veya enerji nakil hattı
direk kaynakları) esinlenen 5 adet zorlayıcı, pratik mühendislik ve atölye sorusu hazırla.

Yapı (Markdown):
### Sahadan Kaynak Mühendisliği Soru-Cevap (Sayı #{day})
Kısa giriş (2 cümle).

### Sorular (Atölye & Saha Senaryoları)
1'den 5'e kadar numaralı, gerçek saha koşulları (malzeme cinsi, ortam sıcaklığı, nem, çatlak tipi vb.) içeren sorular.

### Detaylı Mühendislik Cevapları & Çözüm Reçeteleri
Her sorunun altına; doğru yöntem, kullanılacak elektrot/tel kodu, akım/ön ısıtma parametresi,
malzeme saklama kuralı ve yapılan hatanın metalürjik sebebini maddeler halinde açıkla.
"""
    else:
        prompt = f"""Bugün Makine Ajansı'nın {day}. günü.
Kaynak Mühendisliği Günün Modülü: {module_title}

Ağır iş makineleri bakım atölyesi ve altyapı şantiyesi mühendisleri için bu modülü
gerçek hayattan örneklerle ve uygulanabilir parametrelerle işle.

Yapı (Markdown):
### {module_title}
Modülün şantiyedeki yeri ve kritik önemi (2 paragraf).

### Gerçek Hayattan Saha Vakası
Şantiyede karşılaşılan somut bir arıza/imalat örneği (örneğin: kaya kazısında bıçağı/adaptörü kopan kova,
çatlayan yükleyici şasesi, sürekli su kaçıran arazöz tankı, rüzgarlı havada yapılan boru/direk kaynağı)
ve kök neden analizi.

### Adım Adım Yapılış Yöntemi & Kaynak Parametreleri
1. Hazırlık ve Kaynak Ağzı Açma (taşlama, oluk açma, temizlik)
2. Ön Isıtma ve Paso Planı (kök, dolgu, kapak pasoları, pasolar arası sıcaklık)
3. Sarf Malzemesi ve Akım Ayarı (elektrot/tel çapı, amper, kutuplama, ilerleme hızı)

### Malzeme Saklanışı ve Kullanım Disiplini
Elektrotların/tellerin ambarda saklanma şartları, kurutma fırını sıcaklık/süreleri, sahada
elektrot termosu kullanımı ve nem almış sarf malzemesinin yaratacağı hatalar.

### Sahada Yapılan Kritik Hatalar & Kontrol Listesi
- [ ] biçiminde 5 maddelik hızlı kontrol listesi.
"""

    cfg = types.GenerateContentConfig(
        system_instruction=WELDING_SYSTEM,
        temperature=0.65,
    )
    response = _generate(prompt, cfg)
    return {
        "module": module_title,
        "is_qa": is_qa_day,
        "markdown": (response.text or "").strip(),
    }
