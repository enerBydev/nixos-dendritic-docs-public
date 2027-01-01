#!/usr/bin/env python3
"""Valida la documentación del repositorio sin dependencias externas.

Comprueba:
- enlaces relativos de Markdown (archivo destino existente y ancla GitHub si
  el enlace incluye `#fragmento`);
- `.github/CODEOWNERS` presente, no vacío y con la entrada `* @enerBydev`;
- guard de privacidad (por defecto): sin UUIDs reales 8-4-4-4-12 (salvo el UUID
  cero) ni rutas `/dev/dm-N`; se omite con `--private` para repositorios
  privados con datos reales de hardware.

Uso:
    python3 scripts/check-docs.py [--private] [raíz-del-repo]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote

UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
ZERO_UUID = "00000000-0000-0000-0000-000000000000"
DEV_MAPPER_RE = re.compile(r"/dev/dm-[0-9]+")
ATX_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
CODE_SPAN_RE = re.compile(r"(`+)(.*?)\1")


def strip_code_spans(line: str) -> str:
    """Sustituye los fragmentos de código inline por espacios."""
    return CODE_SPAN_RE.sub(lambda match: " " * len(match.group(0)), line)


def github_slug(text: str) -> str:
    """Ancla estilo GitHub: minúsculas, espacios->-, resto alfanumérico/-/_."""
    out: list[str] = []
    for char in text.strip().lower():
        if char.isalnum() or char in ("-", "_"):
            out.append(char)
        elif char.isspace():
            out.append("-")
    return "".join(out)


def extract_headings(path: Path) -> dict[str, str]:
    """Devuelve un mapa ancla -> encabezado original de un archivo Markdown."""
    anchors: dict[str, str] = {}
    seen: dict[str, int] = {}
    in_fence = False
    fence_char = ""
    fence_len = 0

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        fence_match = FENCE_RE.match(raw_line)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue
        if in_fence:
            continue

        heading_match = ATX_HEADING_RE.match(raw_line)
        if not heading_match:
            continue
        title = heading_match.group(2).strip()
        # Eliminar marcas de énfasis/código/enlaces para calcular el ancla.
        plain = re.sub(r"`([^`]*)`", r"\1", title)
        plain = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", plain)
        plain = re.sub(r"[*~]", "", plain)
        slug = github_slug(plain)
        if not slug:
            continue
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        anchor = slug if count == 0 else f"{slug}-{count}"
        anchors[anchor] = title
    return anchors


def extract_inline_links(line: str) -> list[str]:
    """Extrae destinos de enlaces/imágenes Markdown inline `[texto](destino)`."""
    destinations: list[str] = []
    index = 0
    length = len(line)
    while True:
        marker = line.find("](", index)
        if marker == -1:
            break
        pos = marker + 2
        while pos < length and line[pos].isspace():
            pos += 1
        if pos >= length:
            break
        if line[pos] == "<":
            end = line.find(">", pos + 1)
            if end == -1:
                index = marker + 2
                continue
            destinations.append(line[pos + 1 : end])
            index = end + 1
            continue
        start = pos
        depth = 0
        while pos < length:
            char = line[pos]
            if char == "\\" and pos + 1 < length:
                pos += 2
                continue
            if char == "(":
                depth += 1
            elif char == ")":
                if depth == 0:
                    break
                depth -= 1
            elif char.isspace() and depth == 0:
                break
            pos += 1
        destination = line[start:pos].strip()
        if destination:
            destinations.append(destination)
        index = max(pos, marker + 2)
    return destinations


def is_external(destination: str) -> bool:
    if not destination or destination == "#":
        return True
    if destination.startswith("#"):
        return False
    return bool(re.match(r"^(https?://|mailto:|tel:|data:)", destination, re.I))


def check_markdown_links(root: Path) -> tuple[list[str], int, int]:
    errors: list[str] = []
    markdown_files = sorted(
        path
        for path in root.rglob("*.md")
        if ".git" not in path.relative_to(root).parts
    )
    anchors_cache: dict[Path, dict[str, str]] = {}
    checked_links = 0

    for path in markdown_files:
        rel_path = path.relative_to(root)
        in_fence = False
        fence_char = ""
        fence_len = 0

        for line_no, raw_line in enumerate(
            path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
        ):
            fence_match = FENCE_RE.match(raw_line)
            if fence_match:
                marker = fence_match.group(1)
                if not in_fence:
                    in_fence = True
                    fence_char = marker[0]
                    fence_len = len(marker)
                elif marker[0] == fence_char and len(marker) >= fence_len:
                    in_fence = False
                continue
            if in_fence:
                continue

            for destination in extract_inline_links(strip_code_spans(raw_line)):
                if is_external(destination):
                    continue
                checked_links += 1
                path_part, _, fragment = destination.partition("#")
                path_part = unquote(path_part.split("?", 1)[0])
                fragment = unquote(fragment)

                if path_part:
                    target = (path.parent / path_part).resolve()
                    try:
                        target.relative_to(root.resolve())
                    except ValueError:
                        errors.append(
                            f"{rel_path}:{line_no}: enlace fuera del repositorio "
                            f"'{destination}'"
                        )
                        continue
                else:
                    target = path.resolve()

                if not target.is_file():
                    errors.append(
                        f"{rel_path}:{line_no}: enlace roto '{destination}' "
                        f"(no existe {target.relative_to(root.resolve())})"
                    )
                    continue

                if fragment and target.suffix.lower() == ".md":
                    if target not in anchors_cache:
                        anchors_cache[target] = extract_headings(target)
                    if fragment not in anchors_cache[target]:
                        errors.append(
                            f"{rel_path}:{line_no}: ancla no encontrada "
                            f"'#{fragment}' en {target.relative_to(root.resolve())}"
                        )

    return errors, len(markdown_files), checked_links


def check_codeowners(root: Path) -> list[str]:
    path = root / ".github" / "CODEOWNERS"
    if not path.is_file():
        return ["Falta .github/CODEOWNERS"]
    content = path.read_text(encoding="utf-8", errors="replace")
    if not content.strip():
        return [".github/CODEOWNERS está vacío"]
    if not any(
        re.match(r"^\*\s+@enerBydev\s*$", line) for line in content.splitlines()
    ):
        return [".github/CODEOWNERS no contiene la entrada raíz '* @enerBydev'"]
    return []


def check_privacy(root: Path) -> list[str]:
    errors: list[str] = []
    root_resolved = root.resolve()
    for path in sorted(root_resolved.rglob("*")):
        rel_parts = path.relative_to(root_resolved).parts
        if ".git" in rel_parts or not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line_no, line in enumerate(content.splitlines(), start=1):
            stripped = line.replace(ZERO_UUID, "")
            if UUID_RE.search(stripped):
                errors.append(
                    f"{path.relative_to(root_resolved)}:{line_no}: UUID real "
                    "detectado en documentación pública (usar placeholder)"
                )
            if DEV_MAPPER_RE.search(line):
                errors.append(
                    f"{path.relative_to(root_resolved)}:{line_no}: ruta local "
                    "'/dev/dm-N' detectada en documentación pública"
                )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--private",
        action="store_true",
        help="omite el guard de UUIDs/rutas /dev/dm-N (repositorio privado)",
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=str(Path(__file__).resolve().parent.parent),
        help="raíz del repositorio (por defecto, dos niveles sobre el script)",
    )
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: la raíz '{root}' no es un directorio", file=sys.stderr)
        return 1

    errors: list[str] = []
    link_errors, md_count, link_count = check_markdown_links(root)
    errors.extend(link_errors)
    errors.extend(check_codeowners(root))
    if not args.private:
        errors.extend(check_privacy(root))

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(
            f"Fallo de validación de documentación: {len(errors)} problema(s).",
            file=sys.stderr,
        )
        return 1

    privacy = "guard de privacidad OK" if not args.private else "guard de privacidad omitido (--private)"
    print(
        f"OK documentación: {md_count} archivos Markdown, {link_count} enlaces "
        f"relativos/anclas verificados, CODEOWNERS válido, {privacy}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
