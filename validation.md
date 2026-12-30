# Validación y evidencias

Resultados de la validación local/CI de la configuración (2026-12-30 UTC):

| Comprobación | Resultado |
|---|---|
| `nix flake check --no-build` | **all checks passed!** |
| `nix fmt -- --ci` | 53 archivos Nix, 0 cambios |
| Evaluación de `enerbypc`, `enerbydev`, `enerbywork`, `enerbyserver`, `enerbyservice` | `drvPath` válido en los 5 |
| `./scripts/ci/check.sh` en `nix develop` | **VALIDACIÓN LOCAL COMPLETA: OK** (treefmt, flake check, 5 hosts, gitleaks, actionlint, yamllint, shellcheck) |
| `gitleaks` | 4 commits escaneados, sin fugas |
| Política de ramas y títulos | 10/10 casos de topología PASS + títulos convencionales |
| Build completo `enerbywork` | OK (`/nix/store/mff0g39mafv28q3gbmbx5nmyima1ngvq-nixos-system-enerbywork...`) |
| Build completo `enerbyserver` | OK (`/nix/store/ip5im09cwdh4sc8vkrjjw4wyd6x421wj-nixos-system-enerbyserver...`) |
| Build completo `enerbyservice` | OK (`/nix/store/kvr3620hy7b8vaxpd2xw6zs6gxqldidh-nixos-system-enerbyservice...`) |
| `scripts/use-local-hardware.sh` | Probado en clon limpio: hardware real local activo con `git status` limpio y plantilla pública intacta en git |
| Clon público sin submódulos | `nix flake check --no-build` OK y eval de 5 hosts OK |

No se construyó el cierre completo de `enerbypc` (4.3 GiB descarga / 16.9 GiB descomprimido) ni `enerbydev` (6.0 GiB / 20.3 GiB) por tamaño; ambos evalúan correctamente. No se hizo `switch` en vivo: la máquina actual permanece en la generación anterior.

Evidencia cruda y decisiones completas: repositorio privado `docs/internal` (`validation/`, `decisions/classify/`).
