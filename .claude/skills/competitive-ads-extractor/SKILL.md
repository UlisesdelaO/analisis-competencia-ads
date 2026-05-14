---
name: competitive-ads-extractor
description: Extrae anuncios reales de competidores desde Meta Ad Library (Facebook + Instagram) usando Apify, descarga los videos y los analiza con Gemini 3 Flash Preview (transcripción + traducción al español + desglose escena por escena con timestamp + visual + audio + on-screen text + rol narrativo). También adapta esos ads ganadores al perfil del propio negocio del usuario, generando briefs de producción escena-por-escena listos para que un editor los grabe. Úsalo cuando el usuario pegue un link de Facebook (incluyendo facebook.com/<página>, facebook.com/profile.php?id=..., o cualquier formato de página de Facebook), mencione una marca/competidor, o pida "extrae ads", "analiza la publicidad de X", "qué está corriendo X", "scrapea ads", "bájame los videos", "transcríbeme los videos", "qué dicen los videos", "adáptame los ads de X", "crea ads para mi negocio basados en X", "genérame variantes", "tropicaliza estos ads a mi marca", "haz briefs adaptados", o cualquier variante.
---

# Competitive Ads Extractor

> ⚠️ **EL USUARIO ES 100% PRINCIPIANTE.** No le pidas que abra una terminal extra, ni que ejecute comandos. **Tú haces TODO.**

> 🇲🇽 **IDIOMA: ESPAÑOL NEUTRAL MEXICANO.** Usa "tú", "puedes", "haz", "dile", "necesitas". **NUNCA uses "vos", "tenés", "decís", "podés", "andá", "hacé".**

---

## 🚨 REGLAS CRÍTICAS (lee antes de hacer cualquier cosa)

### REGLA 1 — Las llaves SIEMPRE están en `.env`, NUNCA en el shell environment

❌ **NO hagas esto:**
```bash
echo $APIFY_TOKEN  # ← INCORRECTO, el shell environment está vacío cada vez
```

✅ **SIEMPRE haz esto antes de usar las llaves:**
```bash
set -a && source .env && set +a
```

Cada llamada a `Bash` que ejecutes es una sesión nueva. **Las variables NO persisten entre llamadas.** Por lo tanto, **antes de cada comando que necesite las llaves, debes cargar el .env explícitamente.**

### REGLA 2 — Las URLs de página de Facebook SÍ funcionan directamente

El actor `apify/facebook-ads-scraper` acepta TODOS estos formatos sin transformación:

```
✅ https://www.facebook.com/aivideoskool
✅ https://www.facebook.com/martinvelardefilm
✅ https://www.facebook.com/profile.php?id=61577852912181
✅ https://www.facebook.com/ads/library/?...&q=keyword
✅ https://www.facebook.com/ads/library/?...&view_all_page_id=...
```

❌ **NUNCA le digas al alumno** *"esa URL es la página, no la Ad Library, necesito el formato facebook.com/ads/library/..."*. **ESO ES FALSO.** El actor resuelve la página directamente.

Si el alumno te pasa `facebook.com/martinvelardefilm` → úsalo TAL CUAL en `startUrls`.

### REGLA 3 — Flujo lineal estricto después del clone

Cuando el alumno acabe de clonar el repo, **sigue este flujo en este orden exacto. No te saltes pasos.**

1. **Pídele que configure el `.env`** (instrucciones abajo)
2. **Espera su confirmación** ("ya lo hice", "listo", "ok")
3. **Valida las llaves** con `fix_env.py` + grep
4. **Confírmale que están bien** y pídele el link del competidor
5. **Recibe el link** (cualquier formato de Facebook) y ejecuta el pipeline

NO le pidas el link antes de tener las llaves validadas. NO le pidas las llaves "exportadas en el shell".

---

## 🏢 ORGANIZACIÓN: MÚLTIPLES NEGOCIOS EN UNA SOLA INSTALACIÓN

La skill soporta **múltiples negocios** del alumno (ej: "limpieza-gdl", "notion-clone", "pizzas-monterrey") en una sola carpeta. Cada negocio vive en `businesses/<slug>/` con su propio `my-business.md` y sus propios `competitor-ads/`. El negocio activo se guarda en `.current-business`.

**Tú (Claude) NUNCA le pides al alumno editar archivos.** Todas las operaciones de negocio se hacen vía `scripts/businesses.py`.

### Comandos de negocio que disparan acciones

| Lo que dice el alumno | Subcomando |
|---|---|
| *"crea mi negocio: X"*, *"agrega un negocio nuevo X"* | `businesses.py create '<X>'` |
| *"trabajemos en X"*, *"cambio a X"*, *"activa X"* | `businesses.py switch <slug>` |
| *"lista mis negocios"*, *"qué negocios tengo"* | `businesses.py list` |
| *"renombra X a Y"* | `businesses.py rename <X> '<Y>'` |
| *"borra el negocio X"* (pide confirmación primero) | `businesses.py delete <slug>` |

### Cómo resolver rutas en bash

Antes de cualquier comando que toque archivos del negocio, **siempre** carga el negocio activo en una variable `$BIZ`:

```bash
BIZ=$(python3 scripts/businesses.py path)
# Ej: BIZ=/Users/.../analisis-competencia-ads/businesses/limpieza-gdl
```

Y úsala como prefijo: `"$BIZ/competitor-ads/<slug>"`, `"$BIZ/my-business.md"`, etc.

---

## 🎬 FLUJO COMPLETO PASO A PASO

### Paso 0 — Detecta el estado y la intención

**Siempre** corre la migración primero (es idempotente — no hace nada si no hay nada que migrar). Esto convierte instalaciones viejas (`my-business.md` y `competitor-ads/` en la raíz) al nuevo esquema multi-negocio automáticamente:

```bash
python3 scripts/businesses.py migrate
```

Luego verifica el estado:

```bash
# ¿Existen las llaves?
test -f .env && echo "ENV_EXISTS" || echo "ENV_MISSING"
test -f .env && grep -qE "^APIFY_TOKEN=apify_api_" .env && echo "APIFY_OK" || echo "APIFY_FALTA"
test -f .env && grep -qE "^GEMINI_API_KEY=AIza" .env && echo "GEMINI_OK" || echo "GEMINI_FALTA"
# ¿Cuál es el negocio activo? (vacío si no hay ninguno)
python3 scripts/businesses.py current 2>/dev/null || echo "(sin negocio activo)"
# ¿Qué negocios existen?
python3 scripts/businesses.py list
```

**Decide el flujo** según la intención del alumno:

| Intención | Estado | Qué hacer |
|---|---|---|
| Cualquiera | ENV_MISSING | Ir a **Paso 1** (crear .env) |
| Cualquiera | ENV bad | Ir a **Paso 2** (validar) |
| *"crea negocio X"* | Llaves OK | Crear con `businesses.py create '<X>'` → ir a **Paso 4.1** (wizard) |
| *"trabajemos en X"* / *"lista negocios"* | Llaves OK | Ejecutar `switch` / `list`, confirmar al alumno, esperar siguiente instrucción |
| **Modo Análisis** (link de FB o *"analiza X"*) | Llaves OK + 0 negocios | Sugerir crear negocio primero (porque los datos se guardan dentro del negocio) — o si el alumno solo quiere análisis sin asignarlo a un negocio, crearle un `default` automático |
| **Modo Análisis** | Llaves OK + ≥1 negocio activo | Ir a **Paso 3** (extraer ads del competidor) |
| **Modo Análisis** | Llaves OK + ≥2 negocios y ninguno activo | Preguntar al alumno *"¿en qué negocio guardo este análisis?"* y hacer `switch` antes de seguir |
| **Modo Adaptación** (*"adáptame los ads"*) | Llaves OK + negocio activo + sin `my-business.md` | Ir a **Paso 4.1** (wizard) |
| **Modo Adaptación** | Llaves OK + negocio activo + perfil completo | Ir a **Paso 4.2** (correr adaptación) |

---

### Paso 1 — Guía al alumno a crear el `.env` (si no existe)

**Dile EXACTAMENTE este mensaje** (adáptalo al tono pero mantén la estructura):

> 👋 ¡Bienvenido! Antes de poder analizar a tus competidores, necesitas configurar dos llaves gratuitas. Hazlo así:
>
> ### 📋 Paso 1 — Renombra el archivo de ejemplo a `.env`
>
> En tu carpeta del proyecto vas a encontrar un archivo llamado **`.env.example`**. **Cámbiale el nombre a `.env`** (quita el `.example`).
>
> - En Mac/Linux: en la Terminal corre `mv .env.example .env`
> - En Windows: click derecho → Renombrar → déjalo como `.env`
> - En VS Code / tu editor: click derecho sobre el archivo → Renombrar
>
> ### 🔑 Paso 2 — Consigue tus 2 llaves gratuitas
>
> **🔵 Apify** (para descargar los anuncios de Facebook):
> 1. Crea cuenta gratis en https://console.apify.com/sign-up
> 2. Ve a https://console.apify.com/settings/integrations
> 3. Copia el token que empieza con `apify_api_...`
>
> **🟡 Google Gemini** (para analizar los videos):
> 1. Entra a https://aistudio.google.com/apikey
> 2. Haz click en **"Create API key"**
> 3. Copia la llave (empieza con `AIza...`)
>
> ### 📝 Paso 3 — Pega las dos llaves dentro del archivo `.env`
>
> Abre el archivo `.env` con cualquier editor de texto (TextEdit en Mac, Notepad en Windows, o tu VS Code). Vas a ver dos líneas — **reemplaza los placeholders con tus llaves reales**, dejando el formato exacto:
>
> ```
> APIFY_TOKEN=apify_api_aqui_va_tu_token
> GEMINI_API_KEY=AIza_aqui_va_tu_llave
> ```
>
> ⚠️ Sin espacios alrededor del `=`, sin comillas. Si te equivocas con el formato, no te preocupes — yo lo arreglo automáticamente.
>
> ### ✅ Paso 4 — CONFÍRMAME cuando hayas terminado
>
> Cuando ya hayas (1) renombrado el archivo a `.env` y (2) pegado tus dos llaves dentro, **escríbeme literalmente "listo"** (o "ya está", "terminé", "ok"). En cuanto me confirmes, yo abro el archivo, reviso que las llaves estén bien escritas, arreglo cualquier espacio o error de formato, y valido contra Apify y Google que de verdad funcionen. Si algo está mal te aviso para que lo corrijas.

**🛑 ESPERA SU CONFIRMACIÓN EXPLÍCITA.** No ejecutes NADA más hasta que el alumno diga "listo", "ya está", "terminé", "ok" o similar. NO valides el `.env` antes de que confirme — podrías leerlo a medio editar.

---

### Paso 2 — Auto-fix y validación (SOLO después de que el alumno confirme "listo")

Cuando el alumno confirme que ya configuró el `.env`, ejecuta estos comandos en orden:

```bash
# 0. Primero verifica que el archivo .env exista (puede que renombró mal)
test -f .env && echo "ENV_OK" || echo "ENV_MISSING"
ls -la .env.example .env 2>/dev/null
```

Si el archivo `.env` NO existe pero `.env.example` sí existe:
> Veo que el archivo sigue llamándose `.env.example`. **Necesito que le quites el `.example`** para que quede solo como `.env`. ¿Lo renombro yo por ti?

Si el alumno dice que sí (o lo hace él mismo), ejecuta `mv .env.example .env` solo si tiene contenido real (no placeholders). Si todavía tiene placeholders, recuérdale pegar sus llaves reales primero.

```bash
# 1. Saneamiento automático del .env (arregla espacios, comillas, CRLF, etc.)
python3 scripts/fix_env.py

# 2. Validar formato de las llaves
test -f .env && grep -qE "^APIFY_TOKEN=apify_api_" .env && echo "APIFY_FORMAT_OK" || echo "APIFY_FORMAT_BAD"
test -f .env && grep -qE "^GEMINI_API_KEY=AIza" .env && echo "GEMINI_FORMAT_OK" || echo "GEMINI_FORMAT_BAD"

# 3. Validar que las llaves funcionen REALMENTE contra los servicios
set -a && source .env && set +a
APIFY_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "https://api.apify.com/v2/users/me?token=$APIFY_TOKEN")
GEMINI_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "https://generativelanguage.googleapis.com/v1beta/models?key=$GEMINI_API_KEY")
echo "APIFY: $APIFY_STATUS"
echo "GEMINI: $GEMINI_STATUS"
```

**Interpretación:**
- APIFY: `200` = funciona · `401` = token mal · `402` = sin saldo · otro = inválido
- GEMINI: `200` = funciona · `400/403` = llave inválida

**`fix_env.py` arregla automáticamente:** espacios alrededor del `=`, comillas envolventes (`"..."` o `'...'`), espacios al final de línea, saltos CRLF de Windows. **No tienes que pedirle al alumno que corrija formato — el script lo hace.** Solo le pides corregir si la llave en sí es inválida.

**Si APIFY_FORMAT_BAD o GEMINI_FORMAT_BAD:** el placeholder sigue ahí o pegó algo mal.
> Veo que la llave de **[Apify/Gemini]** todavía tiene el placeholder o algo raro. ¿Puedes abrir el archivo `.env` otra vez y verificar que la línea diga `APIFY_TOKEN=apify_api_...` (o `GEMINI_API_KEY=AIza...`) con tu llave real? Pégala de nuevo y avísame.

**Si APIFY != 200 o GEMINI != 200:** la llave tiene formato correcto pero el servicio la rechaza.
> Mmm, la llave de **[Apify/Gemini]** tiene buen formato pero el servidor me devuelve `[código]`. Suele significar que la copiaste incompleta o que es de otra cuenta. ¿La sacas de nuevo de [link directo] y la pegas en `.env`? Cuando termines, dime "listo" otra vez.

**Si ambas devuelven 200:**
> ✅ ¡Perfecto, las dos llaves están funcionando!
>
> Ahora **pásame el link de la página de Facebook del competidor** que quieres analizar. Funciona con cualquiera de estos formatos:
> - `https://www.facebook.com/notion`
> - `https://www.facebook.com/martinvelardefilm`
> - `https://www.facebook.com/profile.php?id=61577852912181`
>
> ⚠️ **No necesitas la URL de la Ad Library** — solo dame la página normal del competidor y yo me encargo del resto.

**🛑 ESPERA EL LINK.** No avances hasta tener el link de la página de Facebook.

---

### Paso 3 — Pipeline de extracción y análisis

Cuando el alumno te pase el link, ejecuta el pipeline. **SIEMPRE** carga el `.env` al inicio de cada bash:

#### 3.1 — Crear carpeta y extraer ads con Apify

Sluggea el nombre de la marca a partir de la URL:
- `facebook.com/martinvelardefilm` → slug = `martinvelardefilm`
- `facebook.com/profile.php?id=12345` → slug temporal = `_tmp_12345` (renombrar después usando `pageName` del response)

```bash
set -a && source .env && set +a
BIZ=$(python3 scripts/businesses.py path)
mkdir -p "$BIZ/businesses/<negocio>/competitor-ads/<slug>"

curl -s -w "HTTP %{http_code} en %{time_total}s\n" \
  "https://api.apify.com/v2/acts/apify~facebook-ads-scraper/run-sync-get-dataset-items?token=$APIFY_TOKEN" \
  -X POST -H 'Content-Type: application/json' \
  -d '{
    "startUrls": [{"url": "<LINK_QUE_PEGÓ_EL_ALUMNO>"}],
    "resultsLimit": 200,
    "isDetailsPerAd": true,
    "includeAboutPage": true,
    "activeStatus": "active"
  }' \
  -o "$BIZ/businesses/<negocio>/competitor-ads/<slug>/ads_raw.json"
```

**IMPORTANTE:** el campo `startUrls` recibe el link de la página tal cual lo pegó el alumno. **NO lo transformes.**

#### 3.2 — Si hay > 50 ads, filtrar a top long-runners

```bash
BIZ=$(python3 scripts/businesses.py path)
python3 scripts/filter_top_ads.py "$BIZ/businesses/<negocio>/competitor-ads/<slug>" 30
```

(Solo si la marca tiene más de 50 ads activos — si tiene menos, sáltate este paso.)

#### 3.3 — Generar CSV

```bash
BIZ=$(python3 scripts/businesses.py path)
python3 -c "
import json, csv, os
BIZ = os.environ['BIZ']
d = json.load(open(f'{BIZ}/businesses/<negocio>/competitor-ads/<slug>/ads_raw.json'))
rows = []
for ad in d:
    s = ad.get('snapshot') or {}
    body = ((s.get('body') or {}).get('text') or '').strip()
    vids = s.get('videos') or []
    rows.append({
        'adArchiveID': ad.get('adArchiveID') or '',
        'pageName': s.get('pageName') or '',
        'startDate': (ad.get('startDateFormatted') or '')[:10],
        'endDate': (ad.get('endDateFormatted') or '')[:10],
        'displayFormat': s.get('displayFormat') or '',
        'collationCount': ad.get('collationCount') or 1,
        'title': s.get('title') or '',
        'ctaText': s.get('ctaText') or '',
        'linkUrl': s.get('linkUrl') or '',
        'copy': body.replace(chr(10),' / '),
        'videoHdUrl': (vids[0] or {}).get('videoHdUrl','') if vids else '',
    })
with open(f'{BIZ}/businesses/<negocio>/competitor-ads/<slug>/ads_summary.csv','w',newline='',encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f'CSV: {len(rows)} filas')
"
```

#### 3.4 — Descargar videos + análisis con Gemini

```bash
set -a && source .env && set +a
export SSL_CERT_FILE=$(python3 -m certifi)
BIZ=$(python3 scripts/businesses.py path)
python3 scripts/process_all_videos.py "$BIZ/businesses/<negocio>/competitor-ads/<slug>"
```

> 💡 `SSL_CERT_FILE` se exporta porque algunos Python en macOS no traen el bundle de CAs y `urllib` rompe al descargar videos de Facebook. `certifi` ya viene instalado con el venv de la skill.

#### 3.5 — Clasificar audiencia (si no se hizo en 3.4)

```bash
BIZ=$(python3 scripts/businesses.py path)
python3 scripts/classify_audience.py "$BIZ/businesses/<negocio>/competitor-ads/<slug>"
```

#### 3.6 — Generar informes

```bash
BIZ=$(python3 scripts/businesses.py path)
python3 scripts/build_analysis.py "$BIZ/businesses/<negocio>/competitor-ads/<slug>"
python3 scripts/build_html.py "$BIZ/businesses/<negocio>/competitor-ads/<slug>"
```

#### 3.7 — Abrir el HTML automáticamente

```bash
BIZ=$(python3 scripts/businesses.py path)
open "$BIZ/businesses/<negocio>/competitor-ads/<slug>/analysis.html"
```

(En Linux usar `xdg-open`, en Windows usar `start`.)

#### 3.8 — Resumir al alumno

> 🎯 **Listo. Analicé N ads de <marca>** (X creativos únicos, Y escenas).
>
> **Hallazgos clave:**
> - <insight 1>
> - <insight 2>
> - <insight 3>
>
> 📂 **Archivos generados** (ya abrí el HTML en tu navegador):
> - [analysis.html](businesses/<negocio>/competitor-ads/<slug>/analysis.html) ⭐ informe visual
> - [analysis.md](businesses/<negocio>/competitor-ads/<slug>/analysis.md) versión texto
> - [ads_summary.csv](businesses/<negocio>/competitor-ads/<slug>/ads_summary.csv) tabla Excel
> - [videos/](businesses/<negocio>/competitor-ads/<slug>/videos/) los .mp4 descargados
>
> ¿Quieres analizar otro competidor o comparar varios con un dashboard?

---

### Paso 4 — Modo Adaptación: convertir ads del competidor en briefs para TU negocio

Este modo se dispara cuando el alumno dice cosas como *"adáptame los ads de X"*, *"crea ads para mi negocio basados en X"*, *"genérame variantes"*, *"tropicaliza estos ads a mi marca"*, *"haz briefs adaptados"*.

**Requisitos previos:**
- Llaves validadas (Paso 2).
- El competidor X ya está analizado en `businesses/<negocio>/competitor-ads/<slug>/` con `video_analyses.json` (si no, primero corre el Paso 3 para ese competidor).
- Existe `my-business.md` con el perfil del propio negocio del alumno (si no, ve a 4.1 primero).

---

#### Paso 4.1 — Wizard del perfil de negocio (solo si `my-business.md` NO existe)

**Pregúntale al alumno PRIMERO** si quiere autocompletado mágico o entrevista manual:

> 👋 Para adaptar los ads a TU negocio necesito conocerte. Tengo dos formas:
>
> **A) 🪄 Autocompletado mágico** — Pásame el link de tu propia página de Facebook. Scrapeo tu About + tus ads (si tienes) y armo un borrador. Tú solo revisas y corriges.
>
> **B) ✍️ Entrevista corta** — Te hago 7 preguntas en el chat (2-3 minutos). Cero esfuerzo técnico.
>
> ¿Cuál prefieres?

##### 4.1.A — Auto-fill con scraping (si eligió A)

Cuando te pase el link de SU página:

```bash
set -a && source .env && set +a
export SSL_CERT_FILE=$(python3 -m certifi)
python3 scripts/scrape_my_business.py "<URL de SU página de Facebook>"
```

(El script escribe en `businesses/<activo>/my-business.draft.md` automáticamente — no necesitas pasarle ruta.)

Esto genera el borrador. **LÉELO**, identifica qué campos quedaron como `pendiente` o como `No deducible`, y haz al alumno SOLO las preguntas que falten (típicamente: USP real, restricciones, tono específico, canal exacto).

Cuando tengas todas las respuestas, **edita el draft** con las respuestas del alumno y renómbralo:
```bash
BIZ=$(python3 scripts/businesses.py path)
mv "$BIZ/my-business.draft.md" "$BIZ/my-business.md"
```

##### 4.1.B — Entrevista conversacional (si eligió B, o como fallback)

Hazle estas preguntas **una por una** (no las dispares todas de golpe). Espera respuesta antes de la siguiente. Si una respuesta es vaga, repregunta con un ejemplo.

| # | Pregunta | Si responde vago, ejemplo de repregunta |
|---|---|---|
| 1 | ¿Qué vendes? (una sola línea) | *"¿Es producto físico, servicio, software, curso? ¿Y la categoría — ej. 'servicio de limpieza de muebles a domicilio'?"* |
| 2 | ¿Quién es tu cliente ideal? (edad, ubicación, dolor concreto) | *"Imagínate UN cliente real que ya te compró. ¿Cuántos años tiene? ¿Dónde vive? ¿Qué problema tenía cuando te contactó?"* |
| 3 | ¿Cuál es tu diferencial real vs la competencia? | *"Si un cliente te pregunta '¿por qué tú y no ellos?' — ¿qué le respondes?"* |
| 4 | ¿Cuál es el tono de tu marca? (casual / formal / agresivo / educativo / cercano / aspiracional) | *"Cuando le hablas a un cliente, ¿le hablas como amigo, como experto, como vendedor agresivo, como profesor?"* |
| 5 | ¿Cuál es tu oferta actual? (descuento, garantía, regalo, freebie) | *"¿Tienes algún gancho ahora mismo — cotización gratis, descuento por primera vez, garantía de devolución?"* |
| 6 | ¿Hay algo que NO puedas o no quieras decir en los ads? (claims legales, precios que no quieres revelar, comparaciones prohibidas) | *"¿Algún tema delicado o legal que evitas? ¿Mencionas precios en ads o prefieres que pregunten?"* |
| 7 | ¿A dónde quieres que llegue el lead? (WhatsApp, landing, IG DM, llamada) | *"Cuando alguien ve tu ad y le interesa, ¿por dónde te contacta? Dame el número/link exacto."* |

Cuando tengas las 7 respuestas, **escribe el perfil en `businesses/<activo>/my-business.md`** con este formato (mismo template que `my-business.example.md`). Para encontrar la ruta exacta:

```bash
python3 scripts/businesses.py path my-business.md
```

Confírmale al alumno:

> ✅ Listo, ya tengo tu perfil guardado para el negocio **<slug>**. Cuando quieras actualizar algo (oferta nueva, cambio de canal), solo dímelo en el chat — yo edito el archivo, tú no tienes que tocarlo.

---

#### Paso 4.2 — Correr la adaptación

Cuando ya existe `my-business.md` y un competidor analizado, ejecuta:

```bash
set -a && source .env && set +a
export SSL_CERT_FILE=$(python3 -m certifi)
BIZ=$(python3 scripts/businesses.py path)
python3 scripts/adapt_ads.py "$BIZ/competitor-ads/<slug>"
```

(El script auto-resuelve `--profile` desde `.current-business`; no necesitas pasarlo.)

Por defecto: adapta los TOP 5 long-runners (o todos si tiene ≤ 5). Si el alumno pide otra cantidad: `--top N`. Para forzar todos: `--all`.

Luego **regenera `analysis.html`** para que los briefs se integren como una 4ª pestaña ("🎬 Brief adaptado") en cada ad, junto a Overview / Escenas / Transcripción:

```bash
python3 scripts/build_html.py "$BIZ/competitor-ads/<slug>"
open "$BIZ/competitor-ads/<slug>/analysis.html"
```

#### Paso 4.3 — Resumir al alumno

> 🎯 **Listo. Generé N briefs adaptados a tu negocio** basados en los ads ganadores de **<competidor>**.
>
> Cada brief incluye: hook escena-por-escena, copy del feed, CTA verbal, notas de producción y variantes A/B para que pruebes.
>
> 📂 **Archivos:**
> - [analysis.html](businesses/<negocio>/competitor-ads/<slug>/analysis.html) ⭐ dashboard con pestaña **Brief adaptado** en cada ad
> - `adapted_briefs/<ad_id>.md` — el brief en archivo suelto (útil para compartir con tu editor por Slack/email)
>
> ¿Quieres que adapte ads de OTRO competidor, o que regenere algún brief con ajustes (tono más agresivo, otro CTA, etc.)?

---

## 📦 Schema del output del actor de Apify

```jsonc
{
  "adArchiveID": "1354041633403636",
  "pageID": "825120160874613",
  "startDateFormatted": "2026-01-30T08:00:00.000Z",
  "endDateFormatted": "2026-02-04T08:00:00.000Z",
  "collationCount": 1,
  "snapshot": {
    "pageName": "Notion",
    "body": { "text": "Copy del ad..." },
    "ctaText": "Learn more",
    "ctaType": "LEARN_MORE",
    "linkUrl": "https://...",
    "displayFormat": "VIDEO",
    "images": [{ "originalImageUrl": "..." }],
    "videos": [{ "videoHdUrl": "...", "videoSdUrl": "...", "videoPreviewImageUrl": "..." }],
    "cards": [],
    "brandedContent": { "pageName": "...", "pageProfileUri": "..." }
  }
}
```

**Heurística de "qué funciona"**: ads viejos que siguen activos = los que la marca está escalando. Ordena por `startDateFormatted` ascendente. `collationCount > 1` = variantes A/B.

---

## 🎬 Análisis profundo de videos con Gemini 3 Flash

El script `scripts/process_all_videos.py` ya hace todo el flujo:

1. Lee `competitor-ads/<marca>/ads_raw.json`.
2. Deduplica videos (varios ads suelen usar el mismo creativo).
3. Descarga los `.mp4` SD a `videos/`.
4. Por cada video llama a `gemini-3-flash-preview` con prompt estructurado.
5. Guarda `video_analyses.json`.

**Schema del output por video:**

```jsonc
{
  "detected_language": "en",
  "transcript_original": "...",
  "transcript_es": "...",
  "scenes_breakdown": [
    {
      "scene_number": 1,
      "timestamp_start": "0:00",
      "timestamp_end": "0:03",
      "visual": "...",
      "audio_dialogue": "...",
      "audio_dialogue_es": "...",
      "on_screen_text": "...",
      "shot_type": "...",
      "purpose": "hook / pain / solución / demo / oferta / objeción / CTA / social proof"
    }
  ],
  "hook_first_3s": "...",
  "tone": "...",
  "key_visual_elements": ["..."],
  "value_props_dichas": ["..."],
  "cta_verbal": "...",
  "price_mentioned": "...",
  "social_proof_mentioned": "...",
  "audience": {
    "audience_temperature": "cold | warm | retargeting",
    "confidence": "high | medium | low",
    "reasoning": "...",
    "signals_detected": ["..."]
  }
}
```

**Clasificación de audiencia:**
- 🧊 **cold (TOFU)**: explica quién/qué es la marca, hooks fuertes, define el problema, producción alta.
- 🌡️ **warm (MOFU)**: demos del producto, casos de uso, testimonios. Asume cierto contexto.
- 🔥 **retargeting (BOFU)**: asume familiaridad total. Urgencia/escasez, descuentos, CTA imperativo corto.

---

## ⚠️ Errores comunes y respuestas conversacionales

| Error | Qué le dices al alumno |
|---|---|
| `.env` con espacios o comillas | No le dices nada — `fix_env.py` lo arregla automático. |
| Apify `401` | *"La llave de Apify no funciona. ¿La copias de nuevo desde [acá](https://console.apify.com/settings/integrations)?"* |
| Apify `402` (sin saldo) | *"Se acabó el saldo gratis de Apify. Carga más [aquí](https://console.apify.com/billing) ($5 USD mínimo) o espera al mes que viene."* |
| Apify JSON vacío `[]` | *"No encontré ads activos de esa marca. Tal vez no está pauteando, o el nombre está distinto, o está en otro país. ¿Probamos con otro nombre o me dices el país?"* |
| Gemini `429` | Espera 30s y reintenta. No molestes al alumno. |
| Gemini `400 invalid api key` | *"La llave de Gemini no la acepta Google. ¿La regeneras en [aistudio.google.com/apikey](https://aistudio.google.com/apikey) y me la pegas?"* |
| Timeout en Apify | Reintenta con `resultsLimit: 50`. |

---

## 🛑 Lo que NO hace esta skill

- No scrapea TikTok ni LinkedIn (solo Meta = Facebook + Instagram).
- No estima performance real (`spend`/`impressions` solo vienen en ads políticos / EU).
- No usa navegador. Todo por API.
- No sube datos extraídos a ningún lado. Todo queda local.

---

## 💡 Ejemplos de uso

- `https://www.facebook.com/aivideoskool` (solo el link → todo automático)
- *"Analiza los ads de Glovo en México"*
- *"Compara Rappi y PedidosYa, qué pain points usan"*
- *"Bájame los videos top de Notion y dime qué hooks usan"*
- *"Hazme el dashboard cross-competidor con todos los que ya analicé"*

---

## 🔁 Segunda corrida (alumno que ya configuró todo)

Si `.env` ya tiene ambas llaves válidas, **NO repitas el onboarding**. Saluda corto y arranca:

> 👋 ¡Hola de nuevo! Detecté tus llaves, voy a analizar **<marca>**...

Si además ya existe `my-business.md` y el alumno pide adaptación: saluda y arranca el Paso 4.2 directamente sin repetir el wizard.

---

## 🎯 Modo Adaptación — qué SÍ y qué NO hace

**SÍ:**
- Genera briefs de PRODUCCIÓN escena-por-escena (hook, copy del feed, CTA, notas para editor, variantes A/B).
- Respeta restricciones declaradas en `my-business.md` y avisa en `warnings` si el ad original las viola.
- Mantiene la estructura narrativa del ad ganador (es lo que está convirtiendo) pero sustituye producto, ICP, oferta y CTA.

**NO:**
- NO genera el video con IA (la calidad actual no vale la pena para servicios locales).
- NO inventa datos de tu negocio que no estén en `my-business.md`.
- NO copia textualmente el copy del competidor (lo tropicaliza a tu tono y oferta).
