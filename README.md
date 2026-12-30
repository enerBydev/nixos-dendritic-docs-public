# Documentación pública — NixOS Dendritic

Documentación de uso y configuración del repositorio [`enerBydev/nixos-dendritic`](https://github.com/enerBydev/nixos-dendritic). Este repositorio es un **submódulo público** (`docs/public`); la documentación interna vive en el submódulo privado `docs/internal` y no es necesaria para usar o evaluar la configuración.

## Índice

- [Arquitectura Dendritic](architecture.md)
- [Hosts y perfiles](hosts.md)
- [Herramientas CLI, agentes IA y bienvenida SSH](tools.md)
- [Secretos con sops-nix](secrets.md)
- [CI/CD, ramas y releases](ci-cd.md)
- [Bootstrap, operación y runbooks](operations.md)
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

> **Hardware**: `modules/_hardware/*.nix` contiene plantillas públicas sin UUIDs reales. En cada máquina se reemplaza por la salida de `nixos-generate-config --show-hardware-config` (ver [operations.md](operations.md)). El repositorio público no debe contener claves privadas ni secretos; los secretos van cifrados con `sops` en `secrets/<host>/`.

## Estado

- NixOS 26.11, `flake-parts`, `import-tree`, Home Manager embebido, `treefmt-nix`, `sops-nix`.
- Cinco hosts: `enerbypc`, `enerbydev`, `enerbywork`, `enerbyserver`, `enerbyservice`.
- Un usuario interactivo: `enerby`.
- CI local reproducible en `scripts/ci/check.sh`; workflows en `.github/workflows/`.
