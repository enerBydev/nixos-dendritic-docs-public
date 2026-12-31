# Validación y evidencias

Resultados de la validación local/CI de la configuración (2026-12-30 UTC):

| Comprobación | Resultado |
|---|---|
| `nix flake check --no-build` | **all checks passed!** |
| `nix fmt -- --ci` | 59 archivos procesados, 0 cambios |
| Evaluación de `enerbypc`, `enerbydev`, `enerbywork`, `enerbyserver`, `enerbyservice` | `drvPath` válido en los 5 |
| `./scripts/ci/check.sh` en `nix develop` | **VALIDACIÓN LOCAL COMPLETA: OK** (treefmt, flake check, 5 hosts, gitleaks, actionlint, yamllint, shellcheck) |
| `gitleaks` | commits escaneados, sin fugas |
| Política de ramas y títulos | 10/10 casos de topología PASS + títulos convencionales |
| GeForceNOW en `enerbypc` | `services.flatpak.enable = true`, remotos `flathub` + `GeForceNOW`, app `com.nvidia.geforcenow` (origen `GeForceNOW`), timer semanal; `nix-flatpak` lockeado (`0265678`) |
| worktrunk / `gh` / git en `enerbydev` | `programs.worktrunk.enable = true` (zsh + Claude Code: hooks, statusline, skill `wt-switch-create`), `programs.gh.enable = true`, `programs.claude-code.enable = true`; `worktrunk-0.83.0` construido y `wt --version` = `wt 0.83.0`; git HM con identidad declarada |
| Btrfs + swap + hibernación | `enerbydev`: `boot.resumeDevice` con mapper LUKS (`/dev/mapper/luks-<uuid-swap>` como placeholder), kernelParam `resume=...`, swap LUKS activa, `btrfs-scrub@` activo; plantillas Btrfs+swap+resume en pc/dev/work/server; `enerbyservice` ext4 sin hibernación |
| Build completo `enerbywork` | OK (`/nix/store/awgsbq549abr8m3rgkgd6a4dsvlpp9q5-nixos-system-enerbywork...`) |
| Build completo `enerbyserver` | OK (`/nix/store/9pz6va20f58plyimcfyiq6150h9wa67d-nixos-system-enerbyserver...`) |
| Build completo `enerbyservice` | OK (`/nix/store/y7jp4l41gx2mzy8zq1p51xciyp6dhrda-nixos-system-enerbyservice...`) |
| `scripts/use-local-hardware.sh` | Probado en clon limpio: hardware real local activo con `git status` limpio y plantilla pública intacta en git |
| Clon público sin submódulos | `nix flake check --no-build` OK y eval de 5 hosts OK |

No se construyó el cierre completo de `enerbypc` (dry-run actual: 2.7 GiB descarga / 10.9 GiB descomprimido) ni `enerbydev` (6.0 GiB / 20.3 GiB) por tamaño; ambos evalúan correctamente. No se hizo `switch` en vivo: la máquina actual permanece en la generación 5; `systemctl hibernate` y `flatpak run com.nvidia.geforcenow` quedan por probar tras el switch.

Evidencia cruda y decisiones completas: repositorio privado `docs/internal` (`validation/`, `decisions/classify/`).
