# Documentación pública — NixOS Dendritic

Documentación de uso y configuración del repositorio [`enerBydev/nixos-dendritic`](https://github.com/enerBydev/nixos-dendritic). Este repositorio es un **submódulo público** (`docs/public`); la documentación interna vive en el submódulo privado `docs/internal` y no es necesaria para usar o evaluar la configuración.

## Índice

- [Arquitectura Dendritic](architecture.md)
- [Hosts y perfiles](hosts.md)
- [Herramientas CLI, agentes IA y bienvenida SSH](tools.md)
- [Secretos con sops-nix](secrets.md)
- [CI/CD, ramas y releases](ci-cd.md)
- [Bootstrap, operación y runbooks](operations.md)
- [Almacenamiento Btrfs, swap y hibernación](storage-hibernation.md)
- [Validación y evidencias](validation.md)

## Inicio rápido

```bash
git clone https://github.com/enerBydev/nixos-dendritic.git
cd nixos-dendritic
nix develop
./scripts/ci/check.sh
```

Evaluar un host:

```bash
nix eval --raw .#nixosConfigurations.enerbydev.config.system.build.toplevel.drvPath
```

Construir sin activar:

```bash
sudo nixos-rebuild build --flake .#enerbydev
```

> **Hardware**: `modules/_hardware/*.nix` contiene plantillas públicas sin UUIDs reales. En cada máquina se fusiona con la salida de `nixos-generate-config --root /mnt` (o `--show-hardware-config`), conservando `boot.initrd.luks.devices`, `swapDevices` y `boot.resumeDevice`. Para instalar un host nuevo desde ISO/minimal se usa `nixos-install --flake /mnt/etc/nixos#<host>` tras montar, clonar y fusionar el hardware con `scripts/use-local-hardware.sh`; `nixos-rebuild switch` queda reservado a hosts ya instalados (ver el [runbook de provisión](operations.md#1-provisionar-un-host-nuevo-y-hardware-local) y la [fusión LUKS/swap](operations.md#fusionar-luks-swap-y-bootresumedevice-al-provisionar)). El repositorio público no debe contener claves privadas ni secretos; los secretos van cifrados con `sops` en `secrets/<host>/`.

## Submódulos de documentación

El clon por defecto (`git clone https://github.com/enerBydev/nixos-dendritic.git`) no inicializa submódulos. Para obtener esta documentación pública:

```bash
cd nixos-dendritic
git submodule update --init docs/public
```

`docs/internal` es un submódulo privado por SSH (`git@github.com:enerBydev/nixos-dendritic-docs-internal.git`): inicialízalo con `git submodule update --init docs/internal` solo si tienes acceso y llave SSH. No uses `git clone --recurse-submodules` como opción por defecto: falla al intentar clonar `docs/internal` sin acceso; resérvalo para entornos con acceso a ambos repositorios.

El CI público (`ci.yml`) inicializa solo este submódulo público por HTTPS (`git submodule update --init --depth 1 docs/public`) para los checks que leen la documentación; `docs/internal` (privado por SSH) no se clona.

## CI y protección de la documentación

`docs/public` tiene CI propio `Docs CI` (`.github/workflows/ci.yml`, job `docs-validate`) que ejecuta `python3 scripts/check-docs.py` para validar enlaces relativos y anclas, `.github/CODEOWNERS` y la ausencia de UUIDs reales o rutas `/dev/dm-N` en la documentación pública. La rama `main` está protegida por el ruleset `proteccion-docs-main` (PR obligatorio, merge commit y check strict `docs-validate`); la configuración se aplica y verifica con `scripts/github/configure-docs-protection.sh` en el repo principal. El submódulo privado `docs/internal` usa el mismo CI con `--private` (permite datos reales de hardware); su branch protection está limitada por el plan gratuito de GitHub (la API devuelve HTTP 403) y se complementa con repositorio privado, `CODEOWNERS` y revisión en el repo principal. Detalle en [CI/CD, ramas y releases](ci-cd.md#ci-y-protección-de-los-repositorios-de-documentación).

## Estado

- NixOS 26.11, `flake-parts`, `import-tree`, Home Manager embebido, `treefmt-nix`, `sops-nix`, `nix-flatpak`.
- Cinco hosts: `enerbypc` (incluye GeForceNOW Flatpak), `enerbydev` (incluye `gh`, `worktrunk` y Btrfs+hibernación), `enerbywork`, `enerbyserver`, `enerbyservice`.
- Almacenamiento previsto: Btrfs + swap + hibernación en los puestos y servidor interno; VPS edge con ext4 sin hibernación por defecto (ver [storage-hibernation.md](storage-hibernation.md)).
- Un usuario interactivo: `enerby`.
- CI local reproducible en `scripts/ci/check.sh` (mismos pasos que `ci.yml`) y CI remoto verificado en GitHub Actions el 2026-12-31 UTC (ver [Validación y evidencias](validation.md#github-actions-remoto-2026-12-31-utc)); workflows en `.github/workflows/` (`ci.yml`, `pr-policy.yml`, `host-build.yml`, `release-please.yml`, `sync-main-to-dev.yml` y `update-flake-lock.yml`).
- Esta documentación pública tiene CI propio `Docs CI` (`docs-validate`) y la rama `main` protegida por el ruleset `proteccion-docs-main` (ver [CI y protección de la documentación](#ci-y-protección-de-la-documentación)).
