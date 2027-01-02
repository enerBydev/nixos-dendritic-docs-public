# Arquitectura Dendritic

## Principios aplicados

El patrón Dendritic (especificación: <https://github.com/mightyiam/dendritic>) usa el sistema de módulos de Nixpkgs como configuración de nivel superior:

- `flake.nix` es un manifiesto mínimo: inputs + `flake-parts.lib.mkFlake { inherit inputs; } (import-tree ./modules)`.
- Cada archivo bajo `modules/` (salvo rutas con `/_`) es un módulo de flake-parts importado automáticamente.
- Cada archivo de aspecto implementa una característica y exporta módulos de nivel inferior bajo `flake.modules.nixos.<aspecto>` y/o `flake.modules.homeManager.<aspecto>`.
- Los hosts se definen en `modules/hosts/<host>.nix` como `dendritic.hosts.<host> = hostModule` y componen aspectos por nombre importados desde `config.flake.modules.nixos.<aspecto>` y `config.flake.modules.homeManager.<aspecto>`.
- `options.dendritic.hosts` (tipo `attrsOf deferredModule`) modela los hosts; `modules/hosts.nix` los mapea a `flake.nixosConfigurations` con `mapAttrs`. No existe un registro paralelo `flake.modules.nixos.<host>`: `dendritic.hosts` es la única fuente de verdad de los hosts.
- No se usa `specialArgs`: los valores compartidos salen de `options.dendritic.*` (`userName`, `userDescription`, `sshAuthorizedKeys`, `lanInterface`) o de `let` bindings.
- Importar un aspecto = habilitar la característica; los aspectos no usan `mkEnableOption`.

## Capas

```text
flake.nix
  └─ flake-parts.lib.mkFlake (import-tree ./modules)
       ├─ options.nix       options.dendritic.{userName,userDescription,sshAuthorizedKeys,lanInterface,hosts}
       ├─ systems.nix       flakeParts.flakeModules.modules + systems = [x86_64-linux]
       ├─ hosts.nix         dendritic.hosts -> flake.nixosConfigurations
       ├─ hosts/<host>.nix  composición del host + hardware + bienvenida SSH
       ├─ aspects/*.nix     aspectos NixOS (flake.modules.nixos.*)
       ├─ aspects/home/*.nix aspectos Home Manager (flake.modules.homeManager.*)
       ├─ _hardware/*.nix   hardware por host (ignorado por import-tree)
       ├─ _lib/             helpers (mk-ssh-welcome.nix)
       └─ dev/              formatter, devShell
```

## Flujo de evaluación

```mermaid
flowchart TD
  F["flake.nix"] --> IT["flake-parts.lib.mkFlake (import-tree ./modules)"]
  IT --> O["modules/options.nix<br/>options.dendritic.{userName,userDescription,sshAuthorizedKeys,lanInterface,hosts}"]
  IT --> H["modules/hosts/<host>.nix<br/>dendritic.hosts.<host> = hostModule"]
  H --> HA["_hardware/<host>.nix"]
  H --> A["flake.modules.nixos.<aspecto>"]
  A --> U["user-enerby (NixOS + HM)"]
  H --> HM["homeManager: gui-apps, gaming-*, multimedia-apps, dev-*, work-apps (según host)"]
  H --> M["modules/hosts.nix<br/>mapAttrs config.dendritic.hosts"]
  O --> M
  M --> C["flake.nixosConfigurations.<host>"]
```

Los aspectos (NixOS y Home Manager) viven en `flake.modules.nixos.<aspecto>` y `flake.modules.homeManager.<aspecto>` y los hosts los importan por nombre; los hosts en sí sólo se registran en `dendritic.hosts.<host>` y se materializan en `flake.nixosConfigurations.<host>` mediante `modules/hosts.nix`.

## Convenciones de archivos

| Ruta | Propósito |
|---|---|
| `modules/aspects/base.nix` | Ajustes base comunes (flakes, unfree, locale/timezone por defecto, stateVersion) |
| `modules/aspects/desktop-cosmic.nix` | COSMIC DE + cosmic-greeter + teclado latam |
| `modules/aspects/network-manager.nix` | NetworkManager + grupo `networkmanager` |
| `modules/aspects/tailscale.nix` | Tailscale + `trustedInterfaces = [ "tailscale0" ]` |
| `modules/aspects/openssh.nix` | SSH sólo por llave, root no, `AllowUsers = enerby`, `openFirewall = false` |
| `modules/aspects/user-enerby.nix` | Usuario enerby (UID 1000), zsh con `enableGlobalCompInit = false` (compinit único vía Home Manager), Home Manager y aspectos HM comunes |
| `modules/aspects/home/*.nix` | Aspectos Home Manager: `user-base`, `zsh`, `cli-core`, `ai-agents`, `gui-apps`, etc. |
| `modules/aspects/gaming-*.nix`, `multimedia-*.nix` | Ocio/gaming/multimedia para `enerbypc`; `gaming-geforcenow.nix` usa `nix-flatpak` (app oficial `com.nvidia.geforcenow`) |
| `modules/aspects/filesystem-btrfs.nix` | Btrfs: `services.btrfs.autoScrub` mensual (instala `btrfs-progs`) |
| `modules/aspects/power-hibernation.nix` | Exige `boot.resumeDevice` en el hardware y documenta la hibernación (swap LUKS o swapfile Btrfs + `resume_offset`) |
| `modules/aspects/dev-*.nix` | Toolchains y servicios de desarrollo para `enerbydev` |
| `modules/aspects/home/dev-cli.nix` | CLI de desarrollo, `gh` y `worktrunk` (`wt`) con integración Claude Code |
| `modules/aspects/home/ai-agents.nix` | `opencode` y `programs.claude-code` (base para la integración de worktrunk) |
| `modules/aspects/hardening-common.nix` | Línea base de hardening de los 5 hosts: `fail2ban`, AppArmor + `apparmor-profiles`, `auditd`, sysctl endurecido y límites SSH (`MaxAuthTries`, `LoginGraceTime`, `ClientAlive*`); importa `openssh` y no toca el firewall |
| `modules/aspects/hardening-workstation.nix`, `hardening-edge.nix` | Composición de firewall/mDNS sobre `hardening-common`: `enerbywork` (default-deny y Avahi desactivado) y `enerbyservice` (80/443 TCP + 443 UDP) |
| `modules/aspects/work-*.nix` | Productividad, navegador y secretos de `enerbywork` |
| `modules/aspects/server-*.nix`, `secrets-sops.nix` | Monitoreo, NAS, caché, CI y secretos de `enerbyserver`; paneles internos (Forgejo/Grafana/Prometheus/Loki) sólo por Tailscale/loopback, LAN sólo SSH/Harmonia/NAS |
| `modules/aspects/edge-*.nix` | Dokploy, Traefik y bootstrap del VPS `enerbyservice` |

## Excepciones deliberadas

- **Hardware**: `import-tree` ignora `modules/_hardware/`; cada host importa su archivo por ruta. Las plantillas públicas son genéricas y no contienen UUIDs reales. Las plantillas de `enerbypc`, `enerbydev`, `enerbywork` y `enerbyserver` asumen Btrfs + swap LUKS + `boot.resumeDevice`; la de `enerbyservice` (VPS) usa ext4 sin hibernación por defecto.
- **Inputs**: `nixpkgs`, `flake-parts`, `import-tree`, `home-manager`, `treefmt-nix`, `sops-nix` y `nix-flatpak` (este último solo lo usa el aspecto `gaming-geforcenow` de `enerbypc`).
- **Secretos**: los archivos cifrados viven en `secrets/<host>/` con `.sops.yaml`; las claves privadas nunca están en el repo.
- **Hardening común**: `hardening-common` se importa en los 5 hosts (`enerbypc`, `enerbydev` y `enerbyserver` directamente; `enerbywork` vía `hardening-workstation` y `enerbyservice` vía `hardening-edge`) y sólo añade `fail2ban`, AppArmor + `apparmor-profiles`, `auditd`, sysctl y límites SSH. La exposición de red sigue separada por host (`firewall-ssh-lan`, `hardening-workstation`, `hardening-edge`, reglas LAN de `enerbyserver`, `tailscale`).
- **Exposición interna de `enerbyserver`**: la interfaz LAN (`dendritic.lanInterface`) sólo abre SSH (22), Harmonia (5000) y NAS/Samba/NFS; Forgejo (3000), Grafana (3001), Prometheus (9090) y Loki (3100) quedan sólo por `tailscale0` (trusted, cifrado WireGuard) o loopback, sin HTTP plano en LAN. El export NFS se restringe a `dendritic.lanSubnet`; TLS extremo a extremo/proxy interno queda como mejora futura.
