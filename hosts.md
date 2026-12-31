# Hosts y perfiles

Todos los hosts comparten: NixOS 26.11, usuario único `enerby` (UID 1000, zsh), CLI/IA/zsh completos, SSH sólo por llave con bienvenida dinámica y aspects Dendritic. La diferencia está en los aspectos que importa cada host.

| Host | Perfil | DE | Red / VPN | Aspectos clave | HM específico |
|---|---|---|---|---|---|
| `enerbypc` | Daily PC personal: ocio, multimedia, navegador personal, gaming, compras, sin desarrollo pesado | COSMIC DE | LAN doméstica (sin Tailscale) | `base`, `filesystem-btrfs`, `power-hibernation`, `network-manager`, `desktop-cosmic`, `audio-pipewire`, `firefox`, `thunderbird`, `printing`, `openssh`, `gaming-steam`, `gaming-geforcenow`, `multimedia-obs`, `user-enerby` | `gui-apps`, `gaming-mangohud`, `gaming-apps`, `multimedia-apps` |
| `enerbydev` | Dev Lab / Daily Hybrid: I+D, diseño, programación, arquitectura e ingeniería IT | COSMIC DE | LAN / VPN Tailscale | `base`, `filesystem-btrfs`, `power-hibernation`, `network-manager`, `tailscale`, `desktop-cosmic`, `audio-pipewire`, `firefox`, `printing`, `openssh`, `dev-rust`, `dev-node`, `dev-dotnet`, `dev-java`, `dev-python`, `dev-c`, `dev-infra`, `dev-infra-packages`, `dev-databases`, `dev-architecture`, `user-enerby` | `gui-apps`, `dev-design-apps`, `dev-cli` |
| `enerbywork` | Workstation de producción / cliente: trabajo y productividad IT/ofimática y apps GUI de escritorio (Sublime Text, Obsidian), sin toolchains de desarrollo, gaming ni multimedia pesado; hardened, secretos aislados | COSMIC DE | LAN / VPN estricta (SSH sólo Tailscale, firewall default-deny, mDNS/Avahi desactivado) | `base`, `filesystem-btrfs`, `power-hibernation`, `network-manager`, `tailscale`, `desktop-cosmic`, `audio-pipewire`, `printing`, `openssh`, `work-browser`, `thunderbird`, `hardening-workstation`, `secrets-sops`, `user-enerby` | `gui-apps`, `work-apps` |
| `enerbyserver` | Servidor interno homelab: monitoreo, NAS, caché binaria, CI local; cero puertos a internet | Headless | LAN (`dendritic.lanInterface`, placeholder `lan0`) / Tailscale | `base`, `filesystem-btrfs`, `power-hibernation`, `tailscale`, `openssh`, `hardening-common`, `server-monitoring`, `server-nas`, `server-cache`, `server-ci`, `server-secrets`, `user-enerby` | Ninguno extra |
| `enerbyservice` | VPS / edge público: productos, APIs y sitios web; Dokploy + Traefik | Headless | IP pública: firewall 80/443 TCP + 443 UDP; SSH sólo por Tailscale | `base`, `tailscale`, `openssh`, `edge-dokploy`, `hardening-edge`, `secrets-sops`, `user-enerby` | Ninguno extra |

**Firewall, Tailscale y mDNS/Avahi**: en `enerbywork` el firewall es default-deny y no abre ningún puerto TCP/UDP en LAN/WAN; Avahi/mDNS está desactivado (`services.avahi.enable = false`, `openFirewall = false`) y SSH sólo entra por `tailscale0`. En `enerbyservice` el firewall público sólo abre 80/443 TCP + 443 UDP (Traefik/Dokploy) y el SSH se administra por `tailscale0` (sin 22 público). En `enerbypc` y `enerbydev` (perfil doméstico/dev) COSMIC habilita Avahi y se mantiene `services.avahi.openFirewall = true` (UDP/5353 en LAN) para el descubrimiento mDNS de dispositivos. **Tailscale/UDP 41641**: el aspecto `tailscale` deja `services.tailscale.openFirewall = lib.mkDefault false` (sin UDP 41641; DERP/relay o agujereado saliente); sólo `enerbydev` lo activa (`openFirewall = true`) para conexiones directas entrantes. `openFirewall = true` abre únicamente UDP 41641, no puertos de servicios; work/server/service permanecen cerrados en 41641 y usan DERP cuando no hay ruta directa. Validar con `tailscale status`, `sudo tailscale netcheck` y `scripts/ci/check-tailscale-policy.sh` (ver [operations.md](operations.md#2-red-y-tailscale)).

## Detalle por host

### `enerbypc`

- **Gaming**: `programs.steam.enable` (unfree; activa `hardware.graphics.enable/enable32Bit`, `hardware.steam-hardware`, udev y `uinput`), `programs.steam.extest.enable` (Steam Input en Wayland), `programs.steam.protontricks.enable`, `programs.gamemode.enable`, `programs.gamescope { enable = true; capSysNice = true; }`, MangoHud vía Home Manager.
- **GeForceNOW**: cliente oficial de NVIDIA como Flatpak declarativo con `nix-flatpak` (`inputs.nix-flatpak`): remoto `GeForceNOW` (`https://international.download.nvidia.com/GFNLinux/flatpak/geforcenow.flatpakrepo`) y app `com.nvidia.geforcenow`; `services.flatpak.enable = true`, actualización automática semanal (`update.auto.enable = true`). No existe paquete nixpkgs del cliente nativo.
- **GPU/VA-API**: la plantilla `modules/_hardware/enerbypc.nix` no asume GPU ni driver (por defecto `modesetting`/`fbdev` + Mesa de `hardware.graphics.enable`); al provisionar se detecta con `lspci -k | grep -A3 -E 'VGA|3D'` y se activa el bloque NVIDIA/AMD/Intel documentado en [operations.md](operations.md#8-gpu-y-va-api-en-enerbypc), verificando con `nvidia-smi`/`vainfo`/`vulkaninfo`/`glxinfo`.
- **Almacenamiento**: Btrfs + swap en partición LUKS con `boot.resumeDevice` para hibernación y `services.btrfs.autoScrub` mensual; ver [storage-hibernation.md](storage-hibernation.md).
- **Multimedia**: `programs.obs-studio.enable`, PipeWire con ALSA 32-bit, `vlc`, `mpv`, `ffmpeg`, `yt-dlp`, `qbittorrent`, `gimp`, `krita`, `inkscape`, `blender`, `audacity`, `handbrake`, `pavucontrol`, `easyeffects`, `libreoffice`, `telegram-desktop`, `spotify`, `discord`.
- **Personal**: Firefox, Thunderbird, COSMIC, impresión CUPS.
- **No incluye**: toolchains de desarrollo, Docker/Podman/libvirt, Tailscale, secretos sops, GNOME/GDM.
- SSH: puerto 22 abierto en LAN doméstica, sólo por llave.
- **mDNS/Avahi**: COSMIC habilita Avahi; se mantiene `services.avahi.openFirewall = true` (UDP/5353 abierto en la LAN doméstica) para descubrimiento mDNS de dispositivos.

### `enerbydev`

- **Rust**: `rustc`, `cargo`, `clippy`, `rustfmt`, `rust-analyzer`, `cargo-nextest`, `cargo-watch`, `sccache`, `mold`, `lld`.
- **JS/TS/Nuxt/Vue**: `nodejs_24`, `pnpm`, `corepack`, `bun`, `typescript`, `tsx`, `vue-language-server`, `vscode-langservers-extracted`, `prettier`, `eslint`, `biome`. Nuxt se instala por proyecto con pnpm/npm.
- **.NET / ASP.NET**: `dotnet-sdk_10` (incluye runtime ASP.NET Core), `csharp-ls`.
- **Java**: `jdk` (OpenJDK 21), `maven`, `gradle`, `kotlin`, `jdt-language-server`, `java-language-server`.
- **Python**: `python3` (3.14), `uv`, `poetry`, `pipx`, `ruff`, `pyright`, `mypy`, `black`, `virtualenv`, `jupyter`.
- **C/C++**: `gcc`, `clang`, `clang-tools`, `cmake`, `ninja`, `pkg-config`, `gnumake`, `gdb`.
- **Contenedores/VM**: Docker + `docker-compose` + `distrobox` + `libvirt`/`qemu`/`virt-viewer`/`virt-manager`; usuario en grupos `docker` y `libvirtd`.
- **Datos/API**: `postgresql`, `sqlite`, `redis`, `dbeaver-bin`, `bruno`.
- **Arquitectura/diseño**: `plantuml`, `mermaid-cli`, `pandoc`, `typst`, `graphviz`, `d2`, `gimp`, `krita`, `inkscape`, `blender`, `drawio`.
- **CLI extra**: `jq`, `yq`, `ripgrep`, `fd`, `bat`, `eza`, `tealdeer`, `lazygit`, `just`, `nil`, `nixd`, `nixfmt`, `statix`, `deadnix`, `httpie`.
- **Git/GitHub**: `git` configurado vía Home Manager (`user.name = "Rene Mendoza"`, `user.email = "admin@enerby.dev"`, `init.defaultBranch = "main"`), `gh` vía `programs.gh.enable` (con credential helper de Git y `git_protocol = "ssh"`), y **worktrunk (`wt`)** vía `programs.worktrunk` 0.83.0 con integración zsh y Claude Code (hooks de worktree, seguimiento de actividad, statusline y skill `/wt-switch-create`).
- **Almacenamiento**: Btrfs + swap LUKS + hibernación (`boot.resumeDevice` configurado en `_hardware/enerbydev.nix` local; plantilla pública equivalente).
- Red: Tailscale + SSH 22 en LAN. `services.tailscale.openFirewall = true` en el hostModule: abre sólo UDP 41641 para conexiones directas entrantes (no puertos de servicios).
- **mDNS/Avahi**: COSMIC habilita Avahi con `services.avahi.openFirewall = true` (UDP/5353 abierto en LAN) para descubrimiento mDNS de dispositivos; `tailscale0` es interfaz trusted.

### `enerbywork`

- **Productividad y apps GUI**: Firefox ESR con políticas (telemetría/pocket/password manager desactivados), Thunderbird, LibreOffice, KeePassXC, COSMIC, audio, impresión, SSH; además `gui-apps` aporta Sublime Text 4 (`sublime4`) y Obsidian (`obsidian`), ambos unfree.
- **Perfil y apps GUI (decisión F-13, issue #25)**: `enerbywork` importa `gui-apps` (`sublime4`, `obsidian` unfree) y `work-apps` (`libreoffice`, `keepassxc`). La característica “ligera” del perfil se refiere a la ausencia de toolchains de desarrollo, gaming, Docker/libvirt y multimedia pesado, no a la ausencia de GUI de escritorio; el requisito del propietario/`AGENTS.md` exige CLI/IA/zsh en los 5 hosts y Sublime Text/Obsidian en los 3 hosts con COSMIC DE, y `enerbywork` es COSMIC DE. Decisión mantenida. Coste asumido: las apps unfree amplían el closure y la superficie/actualizaciones de una workstation de producción. Si el propietario quisiera un perfil estricto sólo-ofimática, podría retirarse `gui-apps` de los imports HM de `enerbywork` (sin tocar `work-apps`) y reevaluar; no se hace ahora.
- **Sin toolchains de desarrollo, gaming, Docker/libvirt ni multimedia pesado** (decisión `classify`: `work_toolchains = sin_toolchains`, 0.97). El desarrollo se hace en `enerbydev`.
- **Hardening**: firewall default-deny y sin puertos TCP/UDP abiertos en LAN/WAN (SSH sólo por `tailscale0`), mDNS/Avahi desactivado (`services.avahi.enable = false`, `openFirewall = false`), Tailscale con `openFirewall = false` (sin UDP 41641; conexiones por DERP/relay o agujereado saliente), SSH por llave, `fail2ban`, AppArmor + `apparmor-profiles`, `auditd`, sysctl hardened.
- **Secretos aislados**: `sops-nix` configurado con clave age propia de `enerbywork` (`/var/lib/sops-nix/key.txt`), todavía sin `defaultSopsFile` ni secretos declarados. `secrets/work/` es la ruta prevista en `.sops.yaml` (aún sin archivos); se añadirán con `sops` cuando se necesiten.
- **Almacenamiento**: Btrfs + swap LUKS + hibernación (`filesystem-btrfs`, `power-hibernation`); plantilla pública en `modules/_hardware/enerbywork.nix`.

### `enerbyserver`

- **Monitoreo**: Prometheus (`:9090`, retención 15d, sólo Tailscale/loopback), node_exporter local (`127.0.0.1:9100`), Grafana (`:3001`, datasources Prometheus/Loki, plugins declarativos de Grafana 13, sólo Tailscale/loopback), Loki (`:3100`, retención 168h, sólo Tailscale/loopback) y Grafana Alloy enviando journal → Loki (`127.0.0.1:3100`). Secretos de Grafana vía `$__file{}` desde sops-nix.
- **NAS**: Samba (`/srv/nas`, share `nas`, SMB2+ mínimo, sin invitados) + NFS (`/srv/nas` exportado a `dendritic.lanSubnet`, default placeholder `192.168.1.0/24`, `all_squash`, anonuid 1000, anongid 100) + `restic`/`borgbackup` instalados.
- **Caché binaria**: Harmonia (`:5000`) firmada con `enerbyserver-cache-1` (clave privada en sops); clave pública: `enerbyserver-cache-1:1HDsHk8Y90C3vDP4YAkyjM1G4XnRlFPiVXkC9TY798Y=`; GC semanal >30d y `ensureFree = 10G`.
- **CI local**: Forgejo (`:3000`, SQLite, LFS, dumps diarios, registro deshabilitado; sólo Tailscale/loopback, no LAN) + `forgejo-runner` Docker-only por defecto (label `docker:docker://node:24-bookworm`; `runtimes.host = false` y sin label `host:host` por ser root-equivalente) con token en sops; el runner contacta `http://127.0.0.1:3000`.
- **Hardening**: `hardening-common` (fail2ban, AppArmor + `apparmor-profiles`, auditd, sysctl hardened y endurecimiento SSH); SSH por llave, sólo en LAN (`dendritic.lanInterface`) y `tailscale0`.
- **Red**: sin puertos a internet; firewall sólo en `tailscale0` (trusted) y en la interfaz configurada por `dendritic.lanInterface` (default placeholder `lan0`; al provisionar fijar la NIC real, p. ej. `enp1s0`, en `modules/hosts/enerbyserver.nix`; el host emite un warning mientras siga `lan0`). La opción no crea ni renombra la interfaz. **Modelo de confianza LAN/Tailscale**: la LAN sólo abre SSH (22), Harmonia (5000) y NAS/Samba/NFS; Forgejo (3000), Grafana (3001), Prometheus (9090) y Loki (3100) quedan sólo por `tailscale0` (trusted, HTTP cifrado por WireGuard) y loopback, sin HTTP plano en LAN; el export NFS se restringe a `dendritic.lanSubnet`. TLS extremo a extremo/proxy interno queda como mejora futura. Tailscale con `openFirewall = false`: sin UDP 41641 global; conexiones por DERP/relay o agujereado saliente. `dendritic.lanSubnet` (default placeholder `192.168.1.0/24`, con warning mientras siga el placeholder) define la subred del export NFS. `networking.useDHCP = true`. Timezone UTC.
- **Almacenamiento**: Btrfs + swap LUKS + `boot.resumeDevice` (hibernación opcional; quitar `power-hibernation` y swap si no se desea) con scrub mensual.
- **Headless**: sin COSMIC ni apps GUI.

### `enerbyservice`

- **Dokploy v0.31.13**: `systemd.services.dokploy-bootstrap` ejecuta el instalador oficial pineado por hash (`sha256-LhVwn32AmOdfMqUp+S3gQ1HwQisyNVYOXMejI6wUeq0=`) de forma idempotente si el servicio Swarm `dokploy` no existe. NixOS declara Docker, red, SSH, Tailscale y firewall; Dokploy y Traefik (contenedor en 80/443) se gestionan desde Dokploy.
- **Firewall**: `allowedTCPPorts = [80 443]`, `allowedUDPPorts = [443]` y `tailscale0` trusted (aportado por `modules/aspects/tailscale.nix`, sin duplicar en `hardening-edge`). Tailscale mantiene `openFirewall = false`: el único UDP abierto es 443 (HTTP/3), no se añade 41641 (los túneles usan DERP/relay o agujereado saliente). El puerto 22 no se abre al público: SSH sólo por Tailscale (`ssh enerby@<tailscale-ip>`). Regla raw de iptables/ip6tables restringe el puerto 3000 del panel a `tailscale0`/loopback porque Docker puede saltarse el firewall de NixOS.
- **Hardening**: `fail2ban` sigue activo, AppArmor + profiles, `auditd`, sysctl hardened, SSH por llave (`PasswordAuthentication = false`, `PermitRootLogin = no`, `AllowUsers = enerby`).
- **Secretos**: `sops-nix` (`secrets-sops`) configurado con clave age propia de `enerbyservice` (`/var/lib/sops-nix/key.txt`), todavía sin `defaultSopsFile` ni secretos declarados (mismo estado que `enerbywork`). `secrets/service/` es la ruta prevista en `.sops.yaml` (aún vacía); se añadirán con `sops` cuando se necesiten.
- **Almacenamiento**: plantilla VPS con ext4 y sin swap/hibernación por defecto (los proveedores VPS no suelen soportar S4 y un edge público no debe hibernar); se puede adaptar `_hardware/enerbyservice.nix` si el proveedor lo permite.
- **Headless**: sin COSMIC ni apps GUI.
