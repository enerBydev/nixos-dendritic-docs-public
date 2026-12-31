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

> **Hardware**: `modules/_hardware/*.nix` contiene plantillas públicas sin UUIDs reales. En cada máquina se fusiona con la salida de `nixos-generate-config --show-hardware-config`, conservando `boot.initrd.luks.devices`, `swapDevices` y `boot.resumeDevice` (ver el [runbook de provisión](operations.md#fusionar-luks-swap-y-bootresumedevice-al-provisionar)). El repositorio público no debe contener claves privadas ni secretos; los secretos van cifrados con `sops` en `secrets/<host>/`.

## Estado

- NixOS 26.11, `flake-parts`, `import-tree`, Home Manager embebido, `treefmt-nix`, `sops-nix`, `nix-flatpak`.
- Cinco hosts: `enerbypc` (incluye GeForceNOW Flatpak), `enerbydev` (incluye `gh`, `worktrunk` y Btrfs+hibernación), `enerbywork`, `enerbyserver`, `enerbyservice`.
- Almacenamiento previsto: Btrfs + swap + hibernación en los puestos y servidor interno; VPS edge con ext4 sin hibernación por defecto (ver [storage-hibernation.md](storage-hibernation.md)).
- Un usuario interactivo: `enerby`.
- CI local reproducible en `scripts/ci/check.sh` (mismos pasos que `ci.yml`) y CI remoto verificado en GitHub Actions el 2026-12-31 UTC (ver [Validación y evidencias](validation.md#github-actions-remoto-2026-12-31-utc)); workflows en `.github/workflows/`.
