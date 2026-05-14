#!/usr/bin/env python3
"""Gestor de múltiples negocios en una sola instalación.

Cada negocio vive en `businesses/<slug>/` con su propio `my-business.md` y
`competitor-ads/`. El negocio activo se guarda en `.current-business`.

Subcomandos:
    migrate                       Mueve datos legacy de la raíz a businesses/default/
    list                          Lista todos los negocios y marca el activo
    current                       Imprime el slug del negocio activo
    path [subpath]                Imprime la ruta absoluta del negocio activo
    create <nombre>               Crea un negocio nuevo y lo marca como activo
    switch <slug>                 Cambia el negocio activo
    rename <viejo> <nuevo>        Renombra un negocio
    delete <slug>                 Elimina un negocio (pide confirmación)

Slug auto-generado: minúsculas + guiones, sin acentos ni símbolos.
"""
import sys, json, re, shutil, unicodedata
from pathlib import Path

ROOT = Path.cwd()
BUSINESSES_DIR = ROOT / "businesses"
ACTIVE_FILE = ROOT / ".current-business"
LEGACY_PROFILE = ROOT / "my-business.md"
LEGACY_ADS = ROOT / "competitor-ads"


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "negocio"


def list_businesses() -> list:
    if not BUSINESSES_DIR.exists():
        return []
    return sorted([p.name for p in BUSINESSES_DIR.iterdir() if p.is_dir()])


def get_active() -> str | None:
    if ACTIVE_FILE.exists():
        slug = ACTIVE_FILE.read_text(encoding="utf-8").strip()
        if slug and (BUSINESSES_DIR / slug).exists():
            return slug
    # fallback: si hay UN solo negocio, ése es el activo implícito
    biz = list_businesses()
    if len(biz) == 1:
        ACTIVE_FILE.write_text(biz[0], encoding="utf-8")
        return biz[0]
    return None


def set_active(slug: str) -> None:
    ACTIVE_FILE.write_text(slug, encoding="utf-8")


def ensure_business_skeleton(slug: str) -> Path:
    folder = BUSINESSES_DIR / slug
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "competitor-ads").mkdir(exist_ok=True)
    return folder


def migrate() -> dict:
    """Mueve datos legacy de la raíz a businesses/default/. Idempotente."""
    moved = {"profile": False, "competitor_ads": False, "created_default": False}
    BUSINESSES_DIR.mkdir(exist_ok=True)

    has_legacy = LEGACY_PROFILE.exists() or (LEGACY_ADS.exists() and any(LEGACY_ADS.iterdir()))
    if not has_legacy:
        # Nada que migrar. Si tampoco hay negocios, no creamos default vacío.
        return moved

    default = BUSINESSES_DIR / "default"
    if not default.exists():
        default.mkdir()
        moved["created_default"] = True

    if LEGACY_PROFILE.exists():
        target = default / "my-business.md"
        if target.exists():
            # Si ya hay un perfil en default, no sobreescribimos — backup el viejo
            backup = default / "my-business.legacy.md"
            shutil.move(str(LEGACY_PROFILE), str(backup))
        else:
            shutil.move(str(LEGACY_PROFILE), str(target))
        moved["profile"] = True

    if LEGACY_ADS.exists():
        target = default / "competitor-ads"
        target.mkdir(exist_ok=True)
        for child in list(LEGACY_ADS.iterdir()):
            dest = target / child.name
            if dest.exists():
                continue
            shutil.move(str(child), str(dest))
        # Si el viejo competitor-ads quedó vacío, lo borramos
        try:
            LEGACY_ADS.rmdir()
        except OSError:
            pass
        moved["competitor_ads"] = True

    # Marcar default como activo si no había uno
    if not ACTIVE_FILE.exists():
        set_active("default")

    return moved


def create(name: str) -> str:
    slug = slugify(name)
    if (BUSINESSES_DIR / slug).exists():
        raise SystemExit(f"❌ Ya existe un negocio con slug '{slug}'. Usa otro nombre o 'switch {slug}'.")
    BUSINESSES_DIR.mkdir(exist_ok=True)
    ensure_business_skeleton(slug)
    set_active(slug)
    return slug


def switch(slug: str) -> None:
    if not (BUSINESSES_DIR / slug).exists():
        # Intenta resolver por slug parcial
        matches = [b for b in list_businesses() if slug in b]
        if len(matches) == 1:
            slug = matches[0]
        else:
            raise SystemExit(
                f"❌ No existe el negocio '{slug}'. Negocios disponibles: {', '.join(list_businesses()) or '(ninguno)'}"
            )
    set_active(slug)


def rename(old: str, new: str) -> str:
    new_slug = slugify(new)
    src = BUSINESSES_DIR / old
    dst = BUSINESSES_DIR / new_slug
    if not src.exists():
        raise SystemExit(f"❌ No existe el negocio '{old}'.")
    if dst.exists():
        raise SystemExit(f"❌ Ya existe un negocio con slug '{new_slug}'.")
    src.rename(dst)
    if get_active() == old:
        set_active(new_slug)
    return new_slug


def delete(slug: str) -> None:
    folder = BUSINESSES_DIR / slug
    if not folder.exists():
        raise SystemExit(f"❌ No existe '{slug}'.")
    shutil.rmtree(folder)
    if get_active() == slug:
        ACTIVE_FILE.unlink(missing_ok=True)


def cmd_list():
    active = get_active()
    biz = list_businesses()
    if not biz:
        print("(ningún negocio creado todavía)")
        return
    for b in biz:
        marker = "👉" if b == active else "  "
        profile = BUSINESSES_DIR / b / "my-business.md"
        ads_dir = BUSINESSES_DIR / b / "competitor-ads"
        n_competitors = len([p for p in ads_dir.iterdir() if p.is_dir()]) if ads_dir.exists() else 0
        has_profile = "✅" if profile.exists() else "⚠️ sin perfil"
        print(f"{marker} {b}  ·  {has_profile}  ·  {n_competitors} competidor(es)")


def cmd_path(subpath: str = ""):
    slug = get_active()
    if not slug:
        raise SystemExit("❌ No hay negocio activo. Crea uno con: businesses.py create '<nombre>'")
    folder = BUSINESSES_DIR / slug
    if subpath:
        folder = folder / subpath
    print(folder)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    args = sys.argv[2:]

    if cmd == "migrate":
        result = migrate()
        print(json.dumps(result, indent=2))
    elif cmd == "list":
        cmd_list()
    elif cmd == "current":
        slug = get_active()
        if slug:
            print(slug)
        else:
            sys.exit("(sin negocio activo)")
    elif cmd == "path":
        cmd_path(args[0] if args else "")
    elif cmd == "create":
        if not args:
            sys.exit("Uso: businesses.py create '<nombre del negocio>'")
        slug = create(" ".join(args))
        print(f"✅ Creado y activado: {slug}")
    elif cmd == "switch":
        if not args:
            sys.exit("Uso: businesses.py switch <slug>")
        switch(args[0])
        print(f"✅ Negocio activo: {get_active()}")
    elif cmd == "rename":
        if len(args) < 2:
            sys.exit("Uso: businesses.py rename <slug-viejo> '<nombre nuevo>'")
        new_slug = rename(args[0], " ".join(args[1:]))
        print(f"✅ Renombrado a: {new_slug}")
    elif cmd == "delete":
        if not args:
            sys.exit("Uso: businesses.py delete <slug>")
        delete(args[0])
        print(f"✅ Eliminado: {args[0]}")
    else:
        sys.exit(f"❌ Subcomando desconocido: {cmd}")


if __name__ == "__main__":
    main()
