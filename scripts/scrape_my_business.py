#!/usr/bin/env python3
"""Auto-rellena un borrador de my-business.md a partir de la URL de Facebook del
propio usuario (su página de marca), usando Apify + Gemini.

Uso:
    python3 scripts/scrape_my_business.py "<URL de Facebook>" [--out <ruta>]

Si no se pasa --out, escribe en businesses/<activo>/my-business.draft.md
(o my-business.draft.md en la raíz como fallback).

Variables de entorno requeridas:
    APIFY_TOKEN
    GEMINI_API_KEY
"""
import os, sys, json, argparse, urllib.request
from pathlib import Path

APIFY_TOKEN = os.environ["APIFY_TOKEN"]
GEMINI_KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3-flash-preview"
GEMINI_ENDPOINT = (
    f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={GEMINI_KEY}"
)
APIFY_ENDPOINT = (
    f"https://api.apify.com/v2/acts/apify~facebook-ads-scraper/run-sync-get-dataset-items?token={APIFY_TOKEN}"
)

PROMPT = """Eres un estratega de marketing. Te paso datos crudos de la página de Facebook
de un negocio (su propia marca, NO un competidor) y muestras de sus anuncios activos.

Tu tarea: rellenar un perfil de negocio en español neutral mexicano (usa 'tú', NUNCA
'vos/tenés/sos'). Devuélveme EXCLUSIVAMENTE un objeto JSON con este schema:

{
  "que_vendes": "1-2 líneas describiendo el producto/servicio principal",
  "a_quien": "perfil del cliente ideal: edad / geo / dolor; máximo 2 líneas",
  "diferencial": "USP en 1 línea (si no es deducible, pon 'No deducible — pídelo al usuario')",
  "tono": "1 línea describiendo el tono (casual/formal/educativo/cercano/etc.)",
  "oferta_actual": "promo/descuento/garantía detectada en sus ads, o null si no hay",
  "restricciones": null,
  "canal_conversion": "WhatsApp / sitio web / Instagram DM / llamada — deducido del CTA y linkUrl de sus ads",
  "contexto_extra": "años en el mercado, premios, número de clientes, ubicación, etc. — todo lo deducible"
}

REGLA: cada campo que NO sea claramente deducible de los datos, pon literalmente
"No deducible — pídelo al usuario". NO inventes nada. Mejor vacío que falso.

Datos del negocio:
"""


def scrape_page(url: str) -> dict:
    """Llama al actor de Apify para obtener About + ads activos de la página."""
    payload = {
        "startUrls": [{"url": url}],
        "resultsLimit": 50,
        "isDetailsPerAd": True,
        "includeAboutPage": True,
        "activeStatus": "active",
    }
    req = urllib.request.Request(
        APIFY_ENDPOINT,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def synthesize(raw_data: dict) -> dict:
    payload = {
        "contents": [{"parts": [{"text": PROMPT + json.dumps(raw_data, ensure_ascii=False)[:60000]}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    req = urllib.request.Request(
        GEMINI_ENDPOINT,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        resp = json.load(r)
    return json.loads(resp["candidates"][0]["content"]["parts"][0]["text"])


def to_markdown(profile: dict) -> str:
    def v(k):
        x = profile.get(k)
        return x if x else "_(pendiente — completa tú)_"

    return f"""# Mi Negocio — Perfil para adaptar ads

> ⚠️ Este es un BORRADOR autogenerado scrapeando tu página de Facebook.
> Revísalo, corrige lo que esté mal, completa lo que diga "pendiente" y guárdalo
> como `my-business.md` (sin el `.draft`) para que la skill lo use.

---

## 1. ¿Qué vendes?

{v('que_vendes')}

## 2. ¿A quién?

{v('a_quien')}

## 3. Diferencial vs competencia (USP)

{v('diferencial')}

## 4. Tono de marca

{v('tono')}

## 5. Oferta actual

{v('oferta_actual')}

## 6. Restricciones (lo que NO puedes decir)

_(pendiente — completa tú: claims legales, palabras prohibidas, precios que no quieres revelar)_

## 7. Canal de conversión

{v('canal_conversion')}

## 8. Contexto extra

{v('contexto_extra')}
"""


def _resolve_out() -> Path:
    active_file = Path(".current-business")
    if active_file.exists():
        slug = active_file.read_text(encoding="utf-8").strip()
        biz_dir = Path("businesses") / slug
        if biz_dir.exists():
            return biz_dir / "my-business.draft.md"
    return Path("my-business.draft.md")


def main(url: str, out_path: Path):
    print(f"Scrapeando {url} ...")
    raw = scrape_page(url)
    # Reducimos el payload a lo útil (info de página + primeros 10 ads)
    if raw and isinstance(raw, list) and "pageInfo" in raw[0]:
        page_info = raw[0].get("pageInfo") or {}
        ads = raw[0].get("results") or []
        compact = {"page": page_info.get("page"), "ads_sample": ads[:10]}
    else:
        # Formato ad-by-ad: tomamos snapshots
        compact = {
            "ads_sample": [
                {
                    "title": (a.get("snapshot") or {}).get("title"),
                    "body": ((a.get("snapshot") or {}).get("body") or {}).get("text"),
                    "ctaText": (a.get("snapshot") or {}).get("ctaText"),
                    "linkUrl": (a.get("snapshot") or {}).get("linkUrl"),
                    "pageName": (a.get("snapshot") or {}).get("pageName"),
                }
                for a in raw[:10]
            ]
        }

    print("Sintetizando perfil con Gemini ...")
    profile = synthesize(compact)
    md = to_markdown(profile)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    print(f"\n✅ Borrador guardado en: {out_path}")
    final_name = out_path.name.replace(".draft", "")
    print(f"Revisa el archivo, completa lo que falte y renómbralo a {final_name}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("url", help="URL de la página de Facebook del negocio")
    p.add_argument("--out", help="Ruta de salida (default: businesses/<activo>/my-business.draft.md)")
    a = p.parse_args()
    out = Path(a.out) if a.out else _resolve_out()
    main(a.url, out)
