# Validación y evidencias

La validación combina el CI remoto de GitHub Actions y su réplica local con `nix develop --command ./scripts/ci/check.sh` (el job `nix-validate` de `ci.yml` ejecuta exactamente ese comando). El CI remoto quedó **verificado el 2026-12-31 UTC** sobre `dev` en `943d50e`; `check.sh` local replica los mismos pasos.

## GitHub Actions remoto (2026-12-31 UTC)

Estado validado: rama `dev` en `943d50ed82a082aeb4ba6831459aa75b8b6a40ac` tras el squash merge del PR #124; `main` permanece en `f7b79aca2b0f0b433121d8dc69131948325ef800` (sin run de CI propio a esa fecha; release y back-merge quedan fuera de esta verificación). El CI público no inicializa submódulos (`docs/public` ni `docs/internal`): en particular `docs/internal` es privado y no se clona en Actions, y los runs validan el checkout público sin depender de esa documentación.

| Run | Workflow / job | Evento | Rama / SHA | Conclusión | Contexto |
|---|---|---|---|---|---|
| [53053566491](https://github.com/enerBydev/nixos-dendritic/actions/runs/53053566491) | PR Policy / `pr-policy` | `pull_request` | `fix/issue-27-branch-protection` / `0685d56` | **success** | PR #124; check obligatorio |
| [53053566502](https://github.com/enerBydev/nixos-dendritic/actions/runs/53053566502) | CI / `nix-validate` | `pull_request` | `fix/issue-27-branch-protection` / `0685d56` | **success** | PR #124; check obligatorio |
| [53053878327](https://github.com/enerBydev/nixos-dendritic/actions/runs/53053878327) | CI / `nix-validate` | `push` | `dev` / `943d50e` | **success** | Push del squash merge de PR #124; log remoto `VALIDACIÓN LOCAL COMPLETA: OK` |
| [53047628160](https://github.com/enerBydev/nixos-dendritic/actions/runs/53047628160) | CI / `nix-validate` | `workflow_dispatch` | `dev` / `10d8195` | **success** | Primer dispatch manual tras reactivar los eventos de Actions |
| [53052643913](https://github.com/enerBydev/nixos-dendritic/actions/runs/53052643913) | CI / `nix-validate` | `workflow_dispatch` | `fix/issue-27-branch-protection` / `dcd5254` | **success** | Dispatch manual previo al PR |
| [53054322951](https://github.com/enerBydev/nixos-dendritic/actions/runs/53054322951) | Host Build (manual) / `build-enerbyservice` | `workflow_dispatch` (`host=enerbyservice`) | `dev` / `943d50e` | **success** | Primer run de `host-build.yml`; construye `nixos-system-enerbyservice` |

Detalles verificados:

- El PR #124 se mergeó con squash el 2026-12-31T23:14:07Z en `dev` `943d50e`; GitHub reporta los checks `nix-validate` y `pr-policy` en `SUCCESS`, y la protección de `main`, `dev` y `qa/staging` exige ambos checks en modo strict.
- El run de push [53053878327](https://github.com/enerBydev/nixos-dendritic/actions/runs/53053878327) ejecutó el checkout público sin submódulos y terminó con `VALIDACIÓN LOCAL COMPLETA: OK` (treefmt, flake check, evaluación de los 5 hosts, gitleaks con `52 commits scanned` / `no leaks found`, actionlint, yamllint, shellcheck y checks de privacidad).
- El run de `Host Build (manual)` [53054322951](https://github.com/enerBydev/nixos-dendritic/actions/runs/53054322951) se lanzó con `gh workflow run host-build.yml --ref dev -f host=enerbyservice` y construyó `/nix/store/jjdwmfdsj9jsp15mly7z3sm90aq8819q-nixos-system-enerbyservice-26.11.20261228.c0e0185` en ~1m14s. `host-build.yml` sigue siendo manual y sólo se ejecutó remotamente para `enerbyservice`.
- `release-please.yml` y `sync-main-to-dev.yml` no se han verificado de extremo a extremo en esta ronda: el contrato de versionado (`version.txt` y su check CI) se resolvió en #30, el secret `RELEASE_PLEASE_TOKEN` ya está configurado y los workflows fallan rápido si falta (#29), pero la cadena de release/tag y back-merge sigue pendiente. #31 se aborda más abajo (release `v0.1.0` y trigger de sync verificados) y #32 corrige el back-merge en `dev` con verificación local y un intento remoto fallido por el estado previo de `main` (promoción pendiente).

## Ronda inicial de validación local (2026-12-30 UTC, histórica)

La tabla siguiente conserva la evidencia de la ronda inicial del 2026-12-30 (entonces 59 archivos en treefmt y 9 commits escaneados por gitleaks). A 2026-12-31 el árbol tiene 63 archivos en treefmt y el historial remoto de `dev` suma 52 commits escaneados en CI; los recuentos de esta tabla corresponden a la ronda histórica.

| Comprobación | Resultado |
|---|---|
| `nix flake check --no-build` | **all checks passed!** |
| `nix fmt -- --ci` | 59 archivos procesados, 0 cambios (ronda 2026-12-30; 63 archivos a 2026-12-31) |
| Evaluación de `enerbypc`, `enerbydev`, `enerbywork`, `enerbyserver`, `enerbyservice` | `drvPath` válido en los 5 |
| `./scripts/ci/check.sh` en `nix develop` | **VALIDACIÓN LOCAL COMPLETA: OK** (treefmt, flake check, 5 hosts, gitleaks, actionlint, yamllint, shellcheck) |
| `gitleaks` | commits escaneados, sin fugas (9 en la ronda 2026-12-30; 52 en el run remoto de 2026-12-31 sobre `dev`) |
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

## Réplica local actual (2026-12-31 UTC)

- `nix fmt -- --ci`: 63 archivos procesados, 0 cambios.
- `nix flake check --no-build`: `all checks passed!` (warning esperado `unknown flake output 'modules'`).
- Evaluación de los 5 hosts: `drvPath` válido e idéntico a `dev` `943d50e` (sólo cambia documentación).
- `nix develop --command ./scripts/ci/check.sh`: **VALIDACIÓN LOCAL COMPLETA: OK** (mismos pasos que el job `nix-validate` de `ci.yml`).

Evidencia cruda y decisiones completas: repositorio privado `docs/internal` (`validation/`, `decisions/classify/`); los runs remotos y sus URLs son públicos en GitHub Actions.

## Remediación Issue #30 / F-04 (2027-01-01 UTC)

- `release-please-config.json` usa `release-type: simple`, estrategia que exige `version.txt` (`createIfMissing: false`). Se añadió `version.txt` en la raíz con `0.1.0` y salto de línea final, coherente con `.release-please-manifest.json` (`{".": "0.1.0"}`) y con el encabezado `## [0.1.0] - 2026-12-30` de `CHANGELOG.md`; no se modificaron configuración, manifiesto ni CHANGELOG.
- Nuevo check `scripts/ci/check-release-config.sh`, integrado en `scripts/ci/check.sh` como sección 6 (antes de gitleaks; numeración 1..21): valida JSON de configuración/manifiesto, `release-type == "simple"`, `packages."."`, `changelog-path` coherente (`CHANGELOG.md`) si existe, `version.txt` presente con SemVer válido, coincidencia exacta con el manifiesto y encabezado `## [<versión>]` en `CHANGELOG.md`. Lee los JSON con `nix eval` (sin jq del host) y acepta una ruta de repo opcional para pruebas negativas en copia temporal.
- Resultado real en copia temporal: positivo `OK release-please: release-type=simple, version.txt=0.1.0, manifiesto=0.1.0, changelog=CHANGELOG.md` (rc=0); negativos sin `version.txt` (`ERROR: release-type 'simple' exige 'version.txt' en la raíz (no existe).`), versión no coincidente, SemVer inválido y CHANGELOG sin encabezado fallan con rc=1. También se comprobó que omitir `changelog-path` no falla y que `release-type: node` falla.
- No se ejecutó release-please ni se creó tag/release (issue #31); el back-merge sigue pendiente (issue #32). Evidencia cruda en `docs/internal/validation/issue-30-version-file.txt`; el detalle de este cambio no altera la evaluación Nix (drvPaths 5/5 idénticos a `dev` `b27d357`).

## Remediación Issue #31 / F-05 — Release v0.1.0 y CHANGELOG (2027-01-01 UTC)

- `CHANGELOG.md` en `dev` consolidado: el contenido de `## [Unreleased]` (4 bullets `### Added` + 1 bullet `### Documentation`) se integró en `## [0.1.0] - 2026-12-30` combinando secciones sin duplicar (10 bullets en `### Added`, 1 en `### Documentation`), se eliminó el encabezado `[Unreleased]` vacío y se conservó el enlace `[0.1.0]: https://github.com/enerBydev/nixos-dendritic/releases/tag/v0.1.0`. No se modificaron `version.txt` (`0.1.0`), `.release-please-manifest.json`, `release-please-config.json` ni tags.
- `./scripts/ci/check-release-config.sh` pasa con el CHANGELOG consolidado: `OK release-please: release-type=simple, version.txt=0.1.0, manifiesto=0.1.0, changelog=CHANGELOG.md`.
- GitHub Release real `v0.1.0` publicado el 2027-01-01T01:36:34Z (`gh release create v0.1.0 --verify-tag --title "v0.1.0" --notes-file ...`) sobre el tag existente `v0.1.0` → `f7b79ac` (mismo commit que `main` y `qa/staging`; no se movió/borró el tag ni se reescribieron ramas). `gh release view` confirma `tagName=v0.1.0`, `name=v0.1.0`, `isDraft=false`, `isPrerelease=false`, `publishedAt=2027-01-01T01:36:34Z`, URL `https://github.com/enerBydev/nixos-dendritic/releases/tag/v0.1.0`, y `gh api repos/enerBydev/nixos-dendritic/releases` muestra el release ID `506017738` con el cuerpo consolidado (Added + Documentation). La publicación fue **manual** porque el tag ya existía y no había release; `release-please` no creó este release.
- Disparo automático de `sync-main-to-dev.yml` verificado: el evento `release: published` lanzó el run [53070192671](https://github.com/enerBydev/nixos-dendritic/actions/runs/53070192671) (`event=release`, `head_branch=v0.1.0`, `head_sha=f7b79ac`, job `Proponer back-merge main -> dev`, **success**). El log muestra `dev ya contiene v0.1.0; no se necesita back-merge` y el paso `Abrir PR de back-merge` quedó `skipped`; no se creó rama `sync/*` ni PR nuevo, y `dev` permanece en `35aac5a` (`main`/`qa/staging`/tag en `f7b79ac`).
- `nix fmt -- --ci`, `nix flake check --no-build` y `nix develop --command ./scripts/ci/check.sh` en `issue/31/dev` en verde; `drvPath` de los 5 hosts idénticos a `dev` `35aac5a` (solo cambian CHANGELOG y documentación).
- Siguen pendientes: la ejecución end-to-end de `release-please.yml` en futuras releases/promoción `dev → main`, el back-merge real/hotfix en `main` y limpieza de ramas `sync/*` (issue #32 resuelto en `dev` con pruebas locales; ver sección siguiente) y la protección de ramas de los submódulos (issue #39). Evidencia cruda en el repo privado `docs/internal`: `validation/issue-31-release-v0.1.0.txt`.

## Remediación Issue #32 / F-06 — back-merge main→dev y hotfix (2027-01-01 UTC)

- La lógica de back-merge se extrajo a `scripts/github/sync-main-to-dev.sh` (`set -euo pipefail`, `bash -n` y `shellcheck` limpios) y `.github/workflows/sync-main-to-dev.yml` la invoca en un único paso tras el preflight de `RELEASE_PLEASE_TOKEN`. Triggers: `release: published` (solo no prerelease), `push` a `main` (hotfix/merges, `MAIN_SHA=github.event.after`) y `workflow_dispatch` con `release_tag` opcional (vacío sincroniza `origin/main`). Permisos: `contents: write`, `pull-requests: write`, `issues: write`; `concurrency: sync-main-to-dev` sin cancelación.
- Comportamiento del script: valida que el tag `vX.Y.Z` exista y pertenezca a `origin/main`; usa `sync/main-to-dev-<tag>` o `sync/main-to-dev-<sha12>`; si el objetivo ya es ancestro de `origin/dev` termina con éxito sin rama ni PR; si la rama remota ya existe con PR abierto imprime su URL sin duplicar; ante conflictos aborta el merge sin resetear ni empujar rama vacía ni abrir PR, captura archivos conflictivos, escribe el job summary, emite `::error::` y crea/comenta un issue con label `ci`; limpia ramas `sync/main-to-dev-*` cuyo tip es ancestro de `origin/dev` y sin PR abierto, conservando las que tienen PR abierto o commits no fusionados.
- Pruebas locales reales en `/tmp/opencode/issue-32-test` (repos bare + clones + `gh` falso en PATH que registra llamadas y simula PR/issues): **45/45 PASS**. Casos: (1) no-op `v0.1.0` → exit 0, mensaje exacto, sin rama ni PR; (2) hotfix feliz con `MAIN_SHA` → rama `sync/main-to-dev-<sha12>`, merge commit de `dev` + hotfix, push, PR creado con título/body y limpieza de rama `sync/*` antigua fusionada; (3) conflicto → exit 1, sin rama remota ni PR, `::error::`, job summary con archivos/rama/SHA/comandos, issue `ci` creado; reintento con issue existente → comentario sin duplicar issue; (4) limpieza → borra rama fusionada sin PR, conserva rama con PR abierto y rama no fusionada, idempotente en segunda ejecución; (5) rama `sync/main-to-dev-v0-2-0` existente con PR abierto → exit 0, imprime URL existente, sin PR nuevo ni push; (6) tag inválido `v0.1` → exit 1 sin invocar `gh`.
- Intento remoto: `gh workflow run sync-main-to-dev.yml --repo enerBydev/nixos-dendritic --ref issue/32/dev -f release_tag=v0.1.0` fue aceptado y ejecutado como run [53075450700](https://github.com/enerBydev/nixos-dendritic/actions/runs/53075450700) (`event=workflow_dispatch`, `headBranch=issue/32/dev`, `headSha=f34c572`, **failure**). El workflow nuevo de la rama se ejecutó (pasos `Comprobar RELEASE_PLEASE_TOKEN` y `Checkout main` en `success`, `RELEASE_TAG=v0.1.0`), pero el paso `Sincronizar main hacia dev` falló con `./scripts/github/sync-main-to-dev.sh: No such file or directory` (exit 127) porque `actions/checkout` hace checkout de `main` (`f7b79ac`) y `main` aún no contiene el script; no se creó rama `sync/*`, PR ni issue, y `dev`/`main`/tag siguen intactos (`dev` en `03c2e5a`, `main`/tag en `f7b79ac`). Es el estado esperado antes de la promoción `dev → main`; la verificación remota en `main` (release real, push de hotfix y dispatch sin tag) queda pendiente de esa promoción y del despliegue del script/workflow en `main`. No se probó el dispatch sin `release_tag` en remoto.
- Verificación local en `issue/32/dev`: `bash -n`, `shellcheck scripts/github/sync-main-to-dev.sh`, `actionlint -no-color .github/workflows/*.yml` y `yamllint -c .yamllint.yml .github/workflows` OK; `nix fmt -- --ci` (63 archivos, 0 cambios); `nix flake check --no-build` (`all checks passed!`); `nix develop --command ./scripts/ci/check.sh` (`VALIDACIÓN LOCAL COMPLETA: OK`); `drvPath` de los 5 hosts idéntico a `dev` `03c2e5a` (solo cambian workflow, script y documentación).
- Evidencia cruda en `docs/internal/validation/issue-32-sync-workflow.txt`.
