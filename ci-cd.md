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
- **`qa/staging`**: temporal; solo acepta PRs desde `dev`; se elimina tras promover a `main`.
- Reglas verificadas por `scripts/ci/check-branch-policy.sh` y `.github/workflows/pr-policy.yml`.
- `main` y `dev`: sin force-push, sin borrado, PR obligatorio, conversaciones resueltas, checks `nix-validate` y `pr-policy`, enforce_admins. Configuración reproducible con `scripts/github/configure-branch-protection.sh` (requiere `gh auth login`). El script deja `delete_branch_on_merge=false` para no borrar `dev` al mergear `dev -> qa/staging`; GitHub no permite restringir por API el método de merge por rama, así que la regla "squash a dev / merge commit a main" se revisa en cada PR. `required_approving_review_count` es 0 para un repo unipersonal; subirlo cuando haya más revisores.
- Cada repo de documentación (`docs-public` y `docs-internal`) debe tener su propio `CODEOWNERS` y protección de rama; el `CODEOWNERS` del repo principal solo gobierna el puntero del submódulo.

## Workflows

| Workflow | Disparador | Función |
|---|---|---|
| `ci.yml` | push/PR a `dev`, `main`, `qa/staging`; manual | Instala Nix (DeterminateSystems/nix-installer-action v23), ejecuta `nix develop --command ./scripts/ci/check.sh`: treefmt, `nix flake check --no-build`, eval de los 5 hosts, gitleaks, actionlint, yamllint, shellcheck |
| `pr-policy.yml` | PR a `dev`, `main`, `qa/staging` | Valida topología de ramas y título Conventional Commits |
| `release-please.yml` | `workflow_run` de CI exitoso en `main` | Ejecuta release-please v5.0.3 y propone PR de release/tag `vX.Y.Z` |
| `sync-main-to-dev.yml` | release publicado o manual | Crea `sync/main-to-dev-<tag>` y PR de back-merge a `dev` |

`dependabot.yml` actualiza semanalmente las GitHub Actions hacia `dev`.

## Versionado

- `release-please-config.json` (`release-type: simple`, `include-v-in-tag`, changelog `CHANGELOG.md`).
- `.release-please-manifest.json`: versión actual `0.1.0`.
- Convención: mientras sea `0.x` (`bump-minor-pre-major: true`), `feat` y `BREAKING CHANGE` incrementan minor y `fix` incrementa patch; a partir de `1.0`, `BREAKING CHANGE` incrementa major.
- Tags `vX.Y.Z`; releases en GitHub con notas generadas.

## Configuración remota

Los repositorios `enerBydev/nixos-dendritic` (público), `enerBydev/nixos-dendritic-docs-public` (público) y `enerBydev/nixos-dendritic-docs-internal` (privado) ya existen en GitHub y están configurados como `origin` y submódulos. Pasos de referencia para recrear o completar la configuración:

1. Crear `enerBydev/nixos-dendritic` (público, vacío), `enerBydev/nixos-dendritic-docs-public` (público) y `enerBydev/nixos-dendritic-docs-internal` (privado).
2. En el repo principal:
   ```bash
   git remote add origin git@github.com:enerBydev/nixos-dendritic.git
   git push -u origin main dev qa/staging --tags
   ```
3. Configurar protección y labels (si aún no se ha aplicado):
   ```bash
   ./scripts/github/configure-branch-protection.sh enerBydev/nixos-dendritic
   ```
4. Activar GitHub Actions, Issues y Security Advisories. Configurar `RELEASE_PLEASE_TOKEN` (PAT con `contents: write`, `pull-requests: write`) como secret obligatorio para que el PR de release dispare CI y el evento `release: published` dispare el back-merge (los eventos generados con `GITHUB_TOKEN` no inician workflows).
5. En Settings → Branches, verificar las reglas creadas por el script.

## Validación local

```bash
nix develop
./scripts/ci/check.sh
```

El script ejecuta exactamente lo mismo que el CI: formato, flake check, evaluación de los 5 hosts, gitleaks, actionlint, yamllint, shellcheck y, si se definen `BASE_REF`/`HEAD_REF`/`PR_TITLE`, la política de PR.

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
