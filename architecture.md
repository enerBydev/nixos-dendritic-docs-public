# Arquitectura Dendritic

## Principios aplicados

El patrón Dendritic (especificación: <https://github.com/mightyiam/dendritic>) usa el sistema de módulos de Nixpkgs como configuración de nivel superior:

- `flake.nix` es un manifiesto mínimo: inputs + `flake-parts.lib.mkFlake { inherit inputs; } (import-tree ./modules)`.
- Cada archivo bajo `modules/` (salvo rutas con `/_`) es un módulo de flake-parts importado automáticamente.
- Cada archivo de aspecto implementa una característica y exporta módulos de nivel inferior bajo `flake.modules.nixos.<aspecto>` y/o `flake.modules.homeManager.<aspecto>`.
- Los hosts componen aspectos por nombre en `modules/hosts/<host>.nix`.
- `options.dendritic.hosts` (tipo `attrsOf deferredModule`) modela los hosts; `modules/hosts.nix` los mapea a `flake.nixosConfigurations`.
- No se usa `specialArgs`: los valores compartidos salen de `options.dendritic.*` (`userName`, `userDescription`, `sshAuthorizedKeys`) o de `let` bindings.
- Importar un aspecto = habilitar la característica; los aspectos no usan `mkEnableOption`.

## Capas

```text
flake.nix
  └─ flake-parts.lib.mkFlake (import-tree ./modules)
       ├─ options.nix       options.dendritic.{userName,userDescription,sshAuthorizedKeys,hosts}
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
  F["flake.nix"] --> IT["import-tree ./modules"]
  IT --> H["hosts/<host>.nix"]
  H --> HA["_hardware/<host>.nix"]
  H --> A["aspects/*.nix"]
  A --> U["user-enerby (NixOS + HM)"]
  U --> HM["Home Manager: user-base, zsh, cli-core, ai-agents"]
  H --> HM2["gui-apps, gaming-*, multimedia-apps, dev-*, work-apps (según host)"]
  H --> N["flake.modules.nixos.<host>"]
  N --> C["flake.nixosConfigurations.<host>"]
```

## Convenciones de archivos

| Ruta | Propósito |
|---|---|
| `modules/aspects/base.nix` | Ajustes base comunes (flakes, unfree, locale/timezone por defecto, stateVersion) |
| `modules/aspects/desktop-cosmic.nix` | COSMIC DE + cosmic-greeter + teclado latam |
| `modules/aspects/network-manager.nix` | NetworkManager + grupo `networkmanager` |
| `modules/aspects/tailscale.nix` | Tailscale + `trustedInterfaces = [ "tailscale0" ]` |
| `modules/aspects/openssh.nix` | SSH sólo por llave, root no, `AllowUsers = enerby`, `openFirewall = false` |
| `modules/aspects/user-enerby.nix` | Usuario enerby (UID 1000), zsh, Home Manager y aspectos HM comunes |
| `modules/aspects/home/*.nix` | Aspectos Home Manager: `user-base`, `zsh`, `cli-core`, `ai-agents`, `gui-apps`, etc. |
| `modules/aspects/gaming-*.nix`, `multimedia-*.nix` | Ocio/gaming/multimedia para `enerbypc`; `gaming-geforcenow.nix` usa `nix-flatpak` (app oficial `com.nvidia.geforcenow`) |
| `modules/aspects/filesystem-btrfs.nix` | Btrfs: `services.btrfs.autoScrub` mensual (instala `btrfs-progs`) |
| `modules/aspects/power-hibernation.nix` | Exige `boot.resumeDevice` en el hardware y documenta la hibernación (swap LUKS o swapfile Btrfs + `resume_offset`) |
| `modules/aspects/dev-*.nix` | Toolchains y servicios de desarrollo para `enerbydev` |
| `modules/aspects/home/dev-cli.nix` | CLI de desarrollo, `gh` y `worktrunk` (`wt`) con integración Claude Code |
| `modules/aspects/home/ai-agents.nix` | `opencode` y `programs.claude-code` (base para la integración de worktrunk) |
| `modules/aspects/work-*.nix`, `hardening-*.nix` | Productividad, navegador, secretos y hardening de `enerbywork` |
| `modules/aspects/server-*.nix`, `secrets-sops.nix` | Monitoreo, NAS, caché, CI y secretos de `enerbyserver` |
| `modules/aspects/edge-*.nix`, `hardening-edge.nix` | Dokploy, Traefik y hardening del VPS |

## Excepciones deliberadas

- **Hardware**: `import-tree` ignora `modules/_hardware/`; cada host importa su archivo por ruta. Las plantillas públicas son genéricas y no contienen UUIDs reales. Las plantillas de `enerbypc`, `enerbydev`, `enerbywork` y `enerbyserver` asumen Btrfs + swap LUKS + `boot.resumeDevice`; la de `enerbyservice` (VPS) usa ext4 sin hibernación por defecto.
- **Inputs**: `nixpkgs`, `flake-parts`, `import-tree`, `home-manager`, `treefmt-nix`, `sops-nix` y `nix-flatpak` (este último solo lo usa el aspecto `gaming-geforcenow` de `enerbypc`).
- **Secretos**: los archivos cifrados viven en `secrets/<host>/` con `.sops.yaml`; las claves privadas nunca están en el repo.
