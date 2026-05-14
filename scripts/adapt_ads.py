#!/usr/bin/env python3
"""Adapta los ads ya analizados de un competidor al perfil de TU negocio.

Para cada ad ganador (long-runner) o todos si hay pocos, genera un brief
escena-por-escena listo para producción, en español neutral mexicano,
adaptado al ICP, oferta, tono y restricciones declarados en my-business.md.

Uso:
    python3 scripts/adapt_ads.py <carpeta_competidor> [--all] [--top N]

Por defecto:
    - Si el competidor tiene <= 5 ads → adapta todos.
    - Si tiene más → adapta los TOP N por antigüedad (long-runners, default N=5).
    - --all fuerza adaptar todos.
    - --top N fuerza un N específico.

Output:
    <carpeta>/adapted_briefs/<ad_id>.md   ← brief por ad
    <carpeta>/adapted_briefs/index.md     ← índice con links
"""
import os, sys, json, argparse, urllib.request
from pathlib import Path
from datetime import datetime

KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3-flash-preview"
ENDPOINT = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={KEY}"

PROMPT_TEMPLATE = """Eres director creativo senior de paid ads en español neutral mexicano.
Tu trabajo: adaptar un anuncio exitoso de un COMPETIDOR a las características
de MI negocio. NO se trata de copiar — se trata de tropicalizar la estructura
ganadora a mi marca, mi ICP, mi oferta y mi tono.

Idioma: español neutral mexicano. Usa "tú", "puedes", "haz". NUNCA "vos/tenés/sos/podés/hacé".

## Perfil de MI negocio

{my_business}

## Anuncio del competidor a adaptar

Competidor: {competitor_name}
Ad ID: {ad_id}
Antigüedad: arrancó {start_date}, sigue activo (señal fuerte de que escaló)
Display format: {display_format}
CTA original del competidor: {cta}

Copy del feed (texto que va arriba del video):
"{feed_copy}"

Análisis estructurado del video:
{video_analysis}

## Tu tarea — Genera un BRIEF DE PRODUCCIÓN para mi versión

Devuélveme EXCLUSIVAMENTE un objeto JSON con este schema:

{{
  "concept_name": "nombre corto del concepto adaptado (ej: 'Shock visual + WhatsApp')",
  "why_this_works": "1-2 oraciones de por qué este formato del competidor funciona — qué tomamos prestado",
  "duration_seconds": 30,
  "hook_first_3s": {{
    "visual": "qué muestra mi ad en los primeros 3s (adaptado a mi producto/servicio)",
    "audio_or_text": "qué dice / qué texto aparece"
  }},
  "scenes": [
    {{
      "scene_number": 1,
      "timestamp": "0:00-0:03",
      "visual": "descripción detallada de qué se ve (con mi producto/servicio, mi ubicación, mi cliente típico)",
      "audio_dialogue": "voz en off o diálogo literal — usa 'tú', tono de mi marca",
      "on_screen_text": "texto que aparece en pantalla",
      "purpose": "hook / pain / solución / demo / oferta / social proof / CTA"
    }}
  ],
  "feed_copy": "el copy que va arriba del video al hacer scroll en el feed (3-5 líneas, adaptado a mi tono y oferta)",
  "cta_verbal": "qué dice la voz al final (adaptado a mi canal de conversión)",
  "cta_button": "texto del botón de Meta (Send WhatsApp / Learn More / Shop Now / etc., el que mejor matchee mi canal)",
  "production_notes": [
    "nota 1 para el editor / camarógrafo (ej: 'usar plano cerrado del mueble manchado')",
    "nota 2 (ej: 'logo de la marca solo al final, 1 segundo')",
    "..."
  ],
  "variants": {{
    "hook_alt_1": "variante alternativa del hook visual + audio (1-2 líneas)",
    "hook_alt_2": "otra variante alternativa",
    "cta_alt_1": "variante alternativa del CTA verbal",
    "cta_alt_2": "otra variante alternativa"
  }},
  "warnings": [
    "cualquier conflicto detectado con mis restricciones (ej: 'el ad original menciona precio, pero yo dije que no quería revelar precios — lo sustituí por X')",
    "..."
  ]
}}

Reglas clave:
- Respeta SIEMPRE las restricciones declaradas en mi perfil. Si el ad original viola alguna, adáptalo y avísame en warnings.
- Mi diferencial (USP) debe aparecer en al menos UNA escena (típicamente en la de demo o solución).
- Mi oferta actual debe aparecer en la escena de oferta y/o en el CTA verbal.
- El CTA verbal y el cta_button DEBEN reflejar MI canal de conversión, no el del competidor.
- Si mi ICP es muy distinto al del competidor (ej: él vende B2B y yo B2C), ajusta hooks/visuales en consecuencia y nótalo en warnings.
- Mantén el NÚMERO de escenas y la ESTRUCTURA NARRATIVA del original (es lo que está funcionando), solo cambia los elementos.
"""


def render_md(adaptation: dict, ad_meta: dict, competitor: str) -> str:
    """Renderiza el JSON de adaptación como un brief markdown legible."""
    scenes = adaptation.get("scenes") or []
    scenes_md = ""
    for s in scenes:
        scenes_md += (
            f"\n### Escena {s.get('scene_number','?')} — {s.get('timestamp','')}  "
            f"_({s.get('purpose','?')})_\n\n"
            f"- **Visual:** {s.get('visual','')}\n"
            f"- **Voz / diálogo:** {s.get('audio_dialogue','') or '_(silencio)_'}\n"
            f"- **Texto en pantalla:** {s.get('on_screen_text','') or '_(ninguno)_'}\n"
        )

    notes = adaptation.get("production_notes") or []
    notes_md = "\n".join(f"- {n}" for n in notes) or "_(ninguna)_"
    warnings = adaptation.get("warnings") or []
    warn_md = "\n".join(f"- ⚠️ {w}" for w in warnings) or "_(sin conflictos detectados)_"
    variants = adaptation.get("variants") or {}

    hook = adaptation.get("hook_first_3s") or {}

    return f"""# Brief adaptado — {adaptation.get('concept_name','(sin nombre)')}

> 📺 **Basado en:** ad `{ad_meta.get('ad_id')}` de **{competitor}**
> 🗓️ **Antigüedad del original:** desde {ad_meta.get('start_date','?')} (long-runner)
> ⏱️ **Duración objetivo:** {adaptation.get('duration_seconds','?')} segundos
> 🎯 **CTA botón Meta:** {adaptation.get('cta_button','?')}

## Por qué funciona este formato

{adaptation.get('why_this_works','')}

## 🎬 Hook (primeros 3 segundos)

- **Visual:** {hook.get('visual','')}
- **Audio / texto:** {hook.get('audio_or_text','')}

## 📋 Guión escena por escena
{scenes_md}

## 📝 Copy del feed (encima del video)

> {adaptation.get('feed_copy','')}

## 🎤 CTA verbal (cierre del video)

> {adaptation.get('cta_verbal','')}

## 🎬 Notas para el equipo de producción

{notes_md}

## 🔄 Variantes para A/B test

**Hook alternativo 1:** {variants.get('hook_alt_1','—')}
**Hook alternativo 2:** {variants.get('hook_alt_2','—')}
**CTA alternativo 1:** {variants.get('cta_alt_1','—')}
**CTA alternativo 2:** {variants.get('cta_alt_2','—')}

## ⚠️ Conflictos con tus restricciones

{warn_md}

---
_Generado por la skill `competitive-ads-extractor` el {datetime.now().strftime('%Y-%m-%d %H:%M')}._
"""


def _parse_json_robust(text: str) -> dict:
    """Gemini a veces devuelve JSON con markdown fences, comas extras o saltos
    de línea raros dentro de strings. Limpiamos y reintentamos."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    cleaned = text.strip()
    # quitar fences
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```", 2)[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    cleaned = cleaned.strip("` \n")
    # cortar al primer { ... último }
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _gemini_call(prompt: str, temperature: float = 0.3) -> dict:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": temperature},
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        resp = json.load(r)
    return resp["candidates"][0]["content"]["parts"][0]["text"]


def adapt_one(my_business: str, ad: dict, video_analysis: dict, competitor: str) -> dict:
    snapshot = ad.get("snapshot") or {}
    feed_copy = ((snapshot.get("body") or {}).get("text") or "").strip()
    prompt = PROMPT_TEMPLATE.format(
        my_business=my_business,
        competitor_name=competitor,
        ad_id=ad.get("adArchiveID"),
        start_date=(ad.get("startDateFormatted") or "")[:10],
        display_format=snapshot.get("displayFormat") or "?",
        cta=snapshot.get("ctaText") or "?",
        feed_copy=feed_copy,
        video_analysis=json.dumps(video_analysis, ensure_ascii=False, indent=2),
    )
    last_err = None
    for attempt in (1, 2):  # 2 intentos; segundo con temp más baja
        try:
            text = _gemini_call(prompt, temperature=0.3 if attempt == 1 else 0.1)
            return _parse_json_robust(text)
        except (json.JSONDecodeError, KeyError) as e:
            last_err = e
    raise RuntimeError(f"Gemini devolvió JSON inválido tras 2 intentos: {last_err}")


def _resolve_profile(explicit: str | None, competitor_folder: Path) -> Path | None:
    """Resuelve la ruta del perfil del negocio activo.

    Prioridad:
    1. --profile explícito.
    2. businesses/<activo>/my-business.md (a partir de .current-business).
    3. Si el competidor está dentro de businesses/<slug>/competitor-ads/, usa ese padre.
    4. my-business.md en la raíz (legacy).
    """
    if explicit:
        return Path(explicit)

    root = Path.cwd()
    active_file = root / ".current-business"
    if active_file.exists():
        slug = active_file.read_text(encoding="utf-8").strip()
        cand = root / "businesses" / slug / "my-business.md"
        if cand.exists():
            return cand

    # Inferir desde la carpeta del competidor: si está en businesses/<slug>/competitor-ads/...
    try:
        parts = competitor_folder.resolve().parts
        if "businesses" in parts:
            idx = parts.index("businesses")
            slug = parts[idx + 1]
            cand = Path(*parts[: idx + 2]) / "my-business.md"
            if cand.exists():
                return cand
    except Exception:
        pass

    legacy = root / "my-business.md"
    if legacy.exists():
        return legacy

    return None


def pick_ads(ads_raw: list, analyses: list, force_all: bool, top_n: int) -> list:
    """Decide qué ads adaptar. Devuelve lista de tuplas (ad, analysis)."""
    by_id = {a["ad_id"]: a.get("analysis") or {} for a in analyses}

    candidates = []
    for ad in ads_raw:
        aid = ad.get("adArchiveID")
        if aid in by_id and "error" not in by_id[aid]:
            candidates.append((ad, by_id[aid]))

    if force_all or len(candidates) <= 5:
        return candidates

    # Top N por antigüedad (más viejos = long-runners)
    candidates.sort(key=lambda x: (x[0].get("startDateFormatted") or "9999"))
    return candidates[:top_n]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", help="Carpeta del competidor (ej: competitor-ads/limpiatusalamx)")
    p.add_argument("--all", action="store_true", help="Forzar adaptar todos los ads")
    p.add_argument("--top", type=int, default=5, help="Top N long-runners a adaptar (default 5)")
    p.add_argument(
        "--profile",
        default=None,
        help="Ruta al perfil de tu negocio. Si se omite, resuelve businesses/<activo>/my-business.md",
    )
    args = p.parse_args()

    folder = Path(args.folder)
    profile_path = _resolve_profile(args.profile, folder)

    if not profile_path or not profile_path.exists():
        print(f"❌ No existe el perfil de negocio ({profile_path or 'no resuelto'}).")
        print("   Pídele a Claude que cree tu negocio con: 'crea mi negocio: <nombre>'")
        print("   o copia my-business.example.md a businesses/<slug>/my-business.md")
        sys.exit(1)

    my_business = profile_path.read_text(encoding="utf-8")
    ads_raw = json.load(open(folder / "ads_raw.json"))
    analyses = json.load(open(folder / "video_analyses.json"))

    competitor = next(
        ((a.get("snapshot") or {}).get("pageName") for a in ads_raw if (a.get("snapshot") or {}).get("pageName")),
        folder.name,
    )

    picked = pick_ads(ads_raw, analyses, args.all, args.top)
    print(f"Adaptando {len(picked)} ads de {competitor} a tu perfil...")

    out_dir = folder / "adapted_briefs"
    out_dir.mkdir(exist_ok=True)

    index_entries = []
    for i, (ad, analysis) in enumerate(picked, 1):
        aid = ad.get("adArchiveID")
        out_file = out_dir / f"{aid}.md"
        if out_file.exists():
            print(f"[{i}/{len(picked)}] cached {aid}")
            try:
                first_line = out_file.read_text(encoding="utf-8").splitlines()[0]
                concept = first_line.replace("# Brief adaptado — ", "").strip()
            except Exception:
                concept = aid
            index_entries.append((aid, concept, (ad.get("startDateFormatted") or "")[:10]))
            continue
        try:
            adaptation = adapt_one(my_business, ad, analysis, competitor)
            md = render_md(
                adaptation,
                {"ad_id": aid, "start_date": (ad.get("startDateFormatted") or "")[:10]},
                competitor,
            )
            out_file.write_text(md, encoding="utf-8")
            concept = adaptation.get("concept_name", aid)
            index_entries.append((aid, concept, (ad.get("startDateFormatted") or "")[:10]))
            print(f"[{i}/{len(picked)}] {aid} — {concept}")
        except Exception as e:
            print(f"[{i}/{len(picked)}] FAIL {aid}: {e}")

    # Index markdown
    index_md = f"# Briefs adaptados — basados en {competitor}\n\n"
    index_md += f"Generados a partir de `{profile_path}` y los ads analizados de **{competitor}**.\n\n"
    index_md += "| Ad ID | Concepto adaptado | Antigüedad del original |\n|---|---|---|\n"
    for aid, concept, start in index_entries:
        index_md += f"| [{aid}]({aid}.md) | {concept} | desde {start} |\n"
    (out_dir / "index.md").write_text(index_md, encoding="utf-8")

    print(f"\n✅ Briefs guardados en: {out_dir}/")
    print(f"   Índice: {out_dir}/index.md")


if __name__ == "__main__":
    main()
