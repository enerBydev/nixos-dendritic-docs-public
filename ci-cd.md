# CI/CD, ramas y releases

## Topología de ramas

```text
feature/*, fix/*, docs/*, ci/*, test/*, chore/*, experiment/* ──PR──▶ dev
dev ──PR──▶ qa/staging (QA temporal) ──PR──▶ main (estable)
hotfix/* ──PR──▶ main ──back-merge──▶ dev
release-please--branches--main* ──PR──▶ main (bot de versionado)
```

- **`main`**: estable, protegida; solo merge commits desde `qa/staging`, `hotfix/*` o PR de release-please.
- **`dev`**: integración; recibe squash merges de ramas cortas.
- **`qa/staging`**: temporal; solo acepta PRs desde `dev`; se elimina tras promover a `main`. Está protegida igual que `main`/`dev` salvo `allow_deletions=true`, que permite borrarla sin desactivar la protección.
- Reglas verificadas por `scripts/ci/check-branch-policy.sh` y `.github/workflows/pr-policy.yml`.
- `main`, `dev` y `qa/staging`: sin force-push, PR obligatorio, conversaciones resueltas, checks strict `nix-validate` y `pr-policy`, `enforce_admins=true`; `main` y `dev` sin borrado, `qa/staging` con `allow_deletions=true` para poder eliminarla tras promover a `main`. Configuración reproducible y verificada con `scripts/github/configure-branch-protection.sh` (requiere `gh auth login`): es idempotente, aplica settings, labels y protecciones, y falla si la API no refleja lo configurado. Con `enforce_admins=true` los pushes directos a estas ramas quedan bloqueados también para el propietario/admin; todo cambio debe entrar por PR. El script deja `delete_branch_on_merge=false` para no borrar `dev` al mergear `dev -> qa/staging`; GitHub no permite restringir por API el método de merge por rama, así que la regla "squash a dev / merge commit a main" se revisa en cada PR. `required_approving_review_count` es 0 para un repo unipersonal; subirlo cuando haya más revisores.
- Cada repo de documentación (`docs-public` y `docs-internal`) tiene su propio `CODEOWNERS` y debe tener también protección de rama propia (pendiente, issue #39 a fecha 2026-12-31); el `CODEOWNERS` del repo principal solo gobierna el puntero del submódulo.

## Workflows

| Workflow | Disparador | Función |
|---|---|---|
| `ci.yml` | push/PR a `dev`, `main`, `qa/staging`; manual | Instala Nix (DeterminateSystems/nix-installer-action v23), ejecuta `nix develop --command ./scripts/ci/check.sh`: treefmt, `nix flake check --no-build`, eval de los 5 hosts, check de configuración de release-please, gitleaks, actionlint, yamllint, shellcheck |
| `pr-policy.yml` | PR a `dev`, `main`, `qa/staging` | Valida topología de ramas y título Conventional Commits |
| `host-build.yml` | manual (`workflow_dispatch` con input `host`) | Construye el toplevel NixOS del host elegido en Ubuntu con Nix (`enerbypc`, `enerbydev`, `enerbywork`, `enerbyserver` o `enerbyservice`) |
| `release-please.yml` | `workflow_run` de CI exitoso en `main` | Ejecuta release-please v5.0.3 y propone PR de release/tag `vX.Y.Z` |
| `sync-main-to-dev.yml` | `release: published` (no prerelease), `push` a `main` (hotfix/merges) y `workflow_dispatch` con `release_tag` opcional | Ejecuta `scripts/github/sync-main-to-dev.sh`: crea/reutiliza `sync/main-to-dev-<tag|sha12>` y PR de back-merge a `dev`; si el objetivo ya es ancestro de `dev`, termina con éxito sin PR ni rama; ante conflictos falla sin empujar rama vacía, publica job summary y abre/comenta un issue `ci`; limpia ramas `sync/*` ya fusionadas sin PR abierto |

`dependabot.yml` actualiza semanalmente las GitHub Actions hacia `dev`.

**Back-merge `main → dev` y hotfix (`sync-main-to-dev.yml`):** además de `release: published` (solo releases no prerelease), cualquier `push` a `main` —por ejemplo el merge commit de una rama `hotfix/*`— dispara el back-merge automático usando `github.event.after` (`MAIN_SHA`). El `workflow_dispatch` admite `release_tag` opcional: si se informa, valida el formato `vX.Y.Z` y que el tag pertenezca a `origin/main` y usa `sync/main-to-dev-<tag>`; si se omite o está vacío, sincroniza el `main` actual (`sync/main-to-dev-<sha12>`). La lógica vive en `scripts/github/sync-main-to-dev.sh` (probada localmente con repos bare y un `gh` simulado):

- Si el objetivo ya es ancestro de `origin/dev`, imprime `dev ya contiene <ref>; no se necesita back-merge` y termina con éxito sin crear rama ni PR.
- Si la rama `sync/main-to-dev-*` ya existe con un PR abierto, imprime su URL y no duplica; si existe sin PR, solo la reutiliza si es descendiente de `origin/dev` y tiene commits propios.
- Ante conflictos: aborta el merge, **no** hace reset ni empuja una rama vacía ni abre PR, escribe el detalle (ref, SHAs, archivos conflictivos y comandos de resolución) en el job summary, emite `::error::`, abre o comenta un issue con label `ci` (`[sync] Conflicto al integrar main en dev (...)`) y falla el job para revisión manual.
- Limpieza idempotente: borra ramas remotas `sync/main-to-dev-*` cuyo tip ya es ancestro de `origin/dev` y no tienen PR abierto; conserva las que tienen PR abierto o commits no fusionados.

**Estado de despliegue:** esta versión del workflow y el script está en `dev` (remediación #32); `main` conserva el workflow antiguo hasta la promoción `dev → main`. El step `Checkout` usa `ref: ${{ github.event_name == 'workflow_dispatch' && github.ref || 'main' }}` para que `workflow_dispatch` ejecute el código de la rama despachada (el script hace fetch explícito de `origin/main` y `origin/dev` con refspecs `+refs/heads/...`), mientras `push` a `main` y `release: published` siguen usando `main`. Así se verificó en remoto el workflow nuevo desde `issue/32/dev`: runs [53078271675](https://github.com/enerBydev/nixos-dendritic/actions/runs/53078271675) (`release_tag=v0.1.0`) y [53078394482](https://github.com/enerBydev/nixos-dendritic/actions/runs/53078394482) (sin tag) terminaron **success** con salida no-op (`dev ya contiene ...; no se necesita back-merge`), sin PR/rama/issue nuevos; el run previo `53075450700` falló porque el checkout era `main` y aún no contenía el script (antecedente corregido). La verificación remota en `main` de `push` a `main`/hotfix y `release: published` tras la promoción sigue pendiente. Detalle en [validation.md](validation.md#remediación-issue-32--f-06--back-merge-maindev-y-hotfix-2027-01-01-utc).

**Estado verificado (2026-12-31 UTC):** el CI remoto está operativo y ejecutado en `enerBydev/nixos-dendritic`. Sobre `dev` `943d50e`: push [53053878327](https://github.com/enerBydev/nixos-dendritic/actions/runs/53053878327) (`ci.yml`/`nix-validate`, success), PR #124 con CI [53053566502](https://github.com/enerBydev/nixos-dendritic/actions/runs/53053566502) y PR Policy [53053566491](https://github.com/enerBydev/nixos-dendritic/actions/runs/53053566491) (ambos success y checks obligatorios), `workflow_dispatch` de CI [53047628160](https://github.com/enerBydev/nixos-dendritic/actions/runs/53047628160) (success) y `Host Build (manual)` [53054322951](https://github.com/enerBydev/nixos-dendritic/actions/runs/53054322951) sobre `enerbyservice` (success). El contrato de versionado (`version.txt` y su check CI) se resolvió en #30 y el secret `RELEASE_PLEASE_TOKEN` ya está configurado en #29. En #31 (2027-01-01 UTC) se publicó manualmente el GitHub Release `v0.1.0` sobre el tag existente `f7b79ac` (el tag ya existía; no lo creó `release-please`), se consolidó `CHANGELOG.md` y el evento `release: published` disparó `sync-main-to-dev.yml` en el run [53070192671](https://github.com/enerBydev/nixos-dendritic/actions/runs/53070192671) (`event=release`, **success**; log `dev ya contiene v0.1.0; no se necesita back-merge`, sin PR ni rama `sync/*` y con `dev` sin cambios en `35aac5a`). #32 corrige el manejo de conflictos y añade el back-merge automático de hotfix en `dev`, verificado localmente (45/45 comprobaciones) y en remoto por `workflow_dispatch` desde `issue/32/dev`: runs [53078271675](https://github.com/enerBydev/nixos-dendritic/actions/runs/53078271675) (`release_tag=v0.1.0`) y [53078394482](https://github.com/enerBydev/nixos-dendritic/actions/runs/53078394482) (sin tag) **success** no-op; el run previo `53075450700` falló con exit 127 antes de ajustar el checkout de `workflow_dispatch` a la rama despachada. Siguen pendientes la ejecución real de `release-please.yml` en futuras releases, el back-merge real/hotfix y la validación remota del workflow nuevo en `main` tras la promoción `dev → main`. Evidencia completa en [validation.md](validation.md#github-actions-remoto-2026-12-31-utc), [validation.md](validation.md#remediación-issue-31--f-05--release-v010-y-changelog-2027-01-01-utc) y [validation.md](validation.md#remediación-issue-32--f-06--back-merge-maindev-y-hotfix-2027-01-01-utc).

## Versionado

- `release-please-config.json` (`release-type: simple`, `include-v-in-tag`, changelog `CHANGELOG.md`).
- `version.txt` en la raíz (`0.1.0`) es la fuente de versión que actualiza release-please con la estrategia `simple`; debe coincidir con `.release-please-manifest.json` y con un encabezado `## [<versión>]` de `CHANGELOG.md`.
- `.release-please-manifest.json`: versión actual `0.1.0`.
- `scripts/ci/check-release-config.sh` (integrado en `scripts/ci/check.sh` como sección 6, antes de gitleaks) valida que la configuración es JSON con `release-type: simple`, `packages."."`, `changelog-path` coherente (`CHANGELOG.md`) si existe, que `version.txt` existe con SemVer válido, coincide exactamente con el manifiesto y tiene encabezado en `CHANGELOG.md`; admite una ruta de repo opcional para pruebas negativas en copia temporal. Lee los JSON con `nix eval` (sin depender de jq del host) y no ejecuta release-please ni crea tags/releases.
- Convención: mientras sea `0.x` (`bump-minor-pre-major: true`), `feat` y `BREAKING CHANGE` incrementan minor y `fix` incrementa patch; a partir de `1.0`, `BREAKING CHANGE` incrementa major.
- Tags `vX.Y.Z`; releases en GitHub con notas generadas por `release-please` en el flujo futuro.
- **Release `v0.1.0` (2027-01-01 UTC):** GitHub Release publicado (ID `506017738`, `https://github.com/enerBydev/nixos-dendritic/releases/tag/v0.1.0`, `draft=false`, `prerelease=false`, `published_at=2027-01-01T01:36:34Z`) sobre el tag existente `v0.1.0` → `f7b79ac` (mismo commit que `main` y `qa/staging`; el tag no se movió ni se recreó). Se publicó **manualmente** con `gh release create v0.1.0 --verify-tag --title "v0.1.0" --notes-file ...` porque el tag ya existía y `release-please` no había creado release; las notas consolidan la sección `[0.1.0] - 2026-12-30` de `CHANGELOG.md`. En `dev`, `CHANGELOG.md` se alineó moviendo el contenido de `[Unreleased]` (Added + Documentation) dentro de `[0.1.0]` sin duplicar bullets y eliminando el encabezado `[Unreleased]` vacío; `version.txt`, `.release-please-manifest.json`, `release-please-config.json` y los tags no cambiaron. Evidencia en [validation.md](validation.md#remediación-issue-31--f-05--release-v010-y-changelog-2027-01-01-utc).

## Configuración remota

Los repositorios `enerBydev/nixos-dendritic` (público), `enerBydev/nixos-dendritic-docs-public` (público) y `enerBydev/nixos-dendritic-docs-internal` (privado) existen en GitHub y están configurados como `origin` y submódulos. En `enerBydev/nixos-dendritic`, las protecciones de `main`, `dev` y `qa/staging`, los labels y los settings están aplicados y verificados con `gh api` (2026-12-31 UTC); los repositorios de documentación aún no tienen protección de rama propia (issue #39). Pasos de referencia para recrear o completar la configuración:

1. Crear `enerBydev/nixos-dendritic` (público, vacío), `enerBydev/nixos-dendritic-docs-public` (público) y `enerBydev/nixos-dendritic-docs-internal` (privado).
2. En el repo principal:
   ```bash
   git remote add origin git@github.com:enerBydev/nixos-dendritic.git
   git push -u origin main dev qa/staging --tags
   ```
3. Aplicar y verificar protección, labels y settings del repo principal (idempotente):
   ```bash
   ./scripts/github/configure-branch-protection.sh enerBydev/nixos-dendritic
   ```
   El script crea/actualiza los labels `bug`, `triage`, `enhancement`, `host-change`, `dependencies`, `ci`, `documentation`, `security` y `release` sin borrar los existentes (auditoría/status), fija `allow_squash_merge=true`, `allow_merge_commit=true`, `allow_rebase_merge=false`, `allow_update_branch=true`, `delete_branch_on_merge=false`, `has_issues=true`, `has_projects=false`, `has_wiki=false`, y protege `main`, `dev` y `qa/staging`. Al terminar verifica settings, labels y protección de las tres ramas y termina con error si algo no coincide. **Advertencia:** con `enforce_admins=true` los pushes directos a `main`, `dev` y `qa/staging` quedan bloqueados también para el propietario/admin; los cambios deben entrar por PR con `nix-validate` y `pr-policy` verdes.
4. Activar GitHub Actions, Issues y Security Advisories. Configurar `RELEASE_PLEASE_TOKEN` como secret obligatorio del repositorio para que el PR de release dispare CI/PR Policy y el evento `release: published` dispare el back-merge (los eventos generados con `GITHUB_TOKEN` no inician workflows). `release-please.yml` y `sync-main-to-dev.yml` usan únicamente `secrets.RELEASE_PLEASE_TOKEN` y ejecutan un preflight que falla rápido con un mensaje claro si el secret falta; ya no hay fallback silencioso a `GITHUB_TOKEN`.
   - **Estado verificado (2026-12-31):** `RELEASE_PLEASE_TOKEN` está configurado en `enerBydev/nixos-dendritic` y aparece en `gh secret list` (solo nombre y fecha; el valor no se documenta ni se imprime). Se configuró con el token de usuario de `gh` autenticado en el entorno (scopes `repo`/`workflow`); por mínimo privilegio y rotación se recomienda sustituirlo por un PAT fine-grained con `contents: write` y `pull-requests: write` limitado a este repositorio, o por un token efímero de GitHub App con esos mismos permisos. Procedimiento sin exponer el valor en `argv`:
     ```bash
     gh auth token | gh secret set RELEASE_PLEASE_TOKEN --repo enerBydev/nixos-dendritic
     gh secret list --repo enerBydev/nixos-dendritic  # solo nombre/fecha, nunca el valor
     ```
     Al rotar o sustituir el token, repetir `gh secret set` con el nuevo valor y comprobar los workflows de release/back-merge. El contrato de versionado (`version.txt` y su check CI) se resolvió en #30 y en #31 se publicó el GitHub Release `v0.1.0` (manualmente sobre el tag existente) y se verificó el disparo de `sync-main-to-dev.yml` por `release: published` (run `53070192671`, `success`, salida temprana porque `dev` ya contiene el tag; sin PR). #32 reescribe el back-merge en `scripts/github/sync-main-to-dev.sh`, cubre hotfix por `push` a `main` y conflictos con issue `ci` + job summary; para ello el PAT/App necesita también `issues: write`. El `workflow_dispatch` remoto del workflow nuevo ya está verificado desde `issue/32/dev` (runs `53078271675` y `53078394482`, success no-op); la ejecución real de `release-please.yml` en una release futura y la validación de `push` a `main`/hotfix y `release: published` en `main` siguen pendientes hasta la promoción `dev → main`; la configuración del secret no implica que release-please/back-merge estén probados end-to-end en remoto para release/push.
5. Verificación manual opcional con `gh api` (el script ya la realiza):
   ```bash
   gh api repos/enerBydev/nixos-dendritic/branches/main/protection
   gh api repos/enerBydev/nixos-dendritic/branches/dev/protection
   gh api repos/enerBydev/nixos-dendritic/branches/qa/staging/protection
   gh api repos/enerBydev/nixos-dendritic/branches --paginate \
     --jq '.[]|select(.name=="main" or .name=="dev" or .name=="qa/staging")|{name,protected}'
   gh api repos/enerBydev/nixos-dendritic \
     --jq '{allow_squash_merge,allow_merge_commit,allow_rebase_merge,allow_update_branch,delete_branch_on_merge,has_issues,has_projects,has_wiki}'
   ```
   Resultado esperado: `protected: true` en las tres ramas; `enforce_admins.enabled=true`, checks strict `["nix-validate","pr-policy"]`, `required_approving_review_count=0`, `allow_force_pushes.enabled=false`, `required_conversation_resolution.enabled=true`; `allow_deletions.enabled=false` en `main`/`dev` y `true` en `qa/staging`. `qa/staging` se elimina tras promover a `main` con `git push origin --delete qa/staging` (permitido por `allow_deletions=true`); para la siguiente QA se recrea desde `dev` (`git switch -c qa/staging dev` y `git push -u origin qa/staging`) y se reejecuta el script para garantizar su protección y verificación.

## Validación local

```bash
nix develop
./scripts/ci/check.sh
```

`scripts/ci/check.sh` replica los mismos pasos que el job `nix-validate` de `ci.yml`: formato, flake check, evaluación de los 5 hosts, check de configuración de release-please (`version.txt`/manifiesto/`CHANGELOG.md`), gitleaks, actionlint, yamllint, shellcheck, checks de privacidad y, si se definen `BASE_REF`/`HEAD_REF`/`PR_TITLE`, la política de PR. El CI remoto está verificado en GitHub Actions (2026-12-31 UTC; ver [validation.md](validation.md#github-actions-remoto-2026-12-31-utc)); los workflows públicos no clonan `docs/internal`.

## Submódulos de documentación

- `docs/public` → `https://github.com/enerBydev/nixos-dendritic-docs-public.git` (público).
- `docs/internal` → `git@github.com:enerBydev/nixos-dendritic-docs-internal.git` (privado).

El CI público no clona submódulos (`submodules: false` por defecto), por lo que funciona sin acceso a `docs/internal`. Para trabajar con documentación:

```bash
git clone --recurse-submodules git@github.com:enerBydev/nixos-dendritic.git
# o, si ya está clonado:
git submodule update --init docs/public
# docs/internal requiere acceso al repo privado:
git submodule update --init docs/internal
```

Editar documentación en `docs/public` o `docs/internal` es un commit en su propio repo (submódulo); luego se actualiza el puntero en el repo principal con un PR a `dev`.
