# Hosts y perfiles

Todos los hosts comparten: NixOS 26.11, usuario único `enerby` (UID 1000, zsh), CLI/IA/zsh completos, SSH sólo por llave con bienvenida dinámica y aspects Dendritic. La diferencia está en los aspectos que importa cada host.

| Host | Perfil | DE | Red / VPN | Aspectos clave | HM específico |
|---|---|---|---|---|---|
| `enerbypc` | Daily PC personal: ocio, multimedia, navegador personal, gaming, compras, sin desarrollo pesado | COSMIC DE | LAN doméstica (sin Tailscale) | `base`, `network-manager`, `desktop-cosmic`, `audio-pipewire`, `firefox`, `thunderbird`, `printing`, `openssh`, `gaming-steam`, `multimedia-obs`, `user-enerby` | `gui-apps`, `gaming-mangohud`, `gaming-apps`, `multimedia-apps` |
| `enerbydev` | Dev Lab / Daily Hybrid: I+D, diseño, programación, arquitectura e ingeniería IT | COSMIC DE | LAN / VPN Tailscale | `base`, `network-manager`, `tailscale`, `desktop-cosmic`, `audio-pipewire`, `firefox`, `printing`, `openssh`, `dev-rust`, `dev-node`, `dev-dotnet`, `dev-java`, `dev-python`, `dev-c`, `dev-infra`, `dev-infra-packages`, `dev-databases`, `dev-architecture`, `user-enerby` | `gui-apps`, `dev-design-apps`, `dev-cli` |
| `enerbywork` | Workstation de producción / cliente: sólo trabajo y productividad IT, ligera, hardened, secretos aislados | COSMIC DE | LAN / VPN estricta (SSH sólo Tailscale, firewall default-deny) | `base`, `network-manager`, `tailscale`, `desktop-cosmic`, `audio-pipewire`, `printing`, `openssh`, `work-browser`, `thunderbird`, `hardening-workstation`, `secrets-sops`, `user-enerby` | `gui-apps`, `work-apps` |
| `enerbyserver` | Servidor interno homelab: monitoreo, NAS, caché binaria, CI local; cero puertos a internet | Headless | LAN (`lan0` lógica) / Tailscale | `base`, `tailscale`, `openssh`, `server-monitoring`, `server-nas`, `server-cache`, `server-ci`, `server-secrets`, `user-enerby` | Ninguno extra |
| `enerbyservice` | VPS / edge público: productos, APIs y sitios web; Dokploy + Traefik | Headless | IP pública: firewall 22/80/443 + Tailscale | `base`, `tailscale`, `openssh`, `edge-dokploy`, `hardening-edge`, `secrets-sops`, `user-enerby` | Ninguno extra |

## Detalle por host

### `enerbypc`

- **Gaming**: `programs.steam.enable` (unfree; activa `hardware.graphics.enable/enable32Bit`, `hardware.steam-hardware`, udev y `uinput`), `programs.steam.extest.enable` (Steam Input en Wayland), `programs.steam.protontricks.enable`, `programs.gamemode.enable`, `programs.gamescope { enable = true; capSysNice = true; }`, MangoHud vía Home Manager.
- **Multimedia**: `programs.obs-studio.enable`, PipeWire con ALSA 32-bit, `vlc`, `mpv`, `ffmpeg`, `yt-dlp`, `qbittorrent`, `gimp`, `krita`, `inkscape`, `blender`, `audacity`, `handbrake`, `pavucontrol`, `easyeffects`, `libreoffice`, `telegram-desktop`, `spotify`, `discord`.
- **Personal**: Firefox, Thunderbird, COSMIC, impresión CUPS.
- **No incluye**: toolchains de desarrollo, Docker/Podman/libvirt, Tailscale, secretos sops, GNOME/GDM.
- SSH: puerto 22 abierto en LAN doméstica, sólo por llave.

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
- **CLI extra**: `jq`, `yq`, `ripgrep`, `fd`, `bat`, `eza`, `tealdeer`, `lazygit`, `gh`, `just`, `nil`, `nixd`, `nixfmt`, `statix`, `deadnix`, `httpie`.
- Red: Tailscale + SSH 22 en LAN.

### `enerbywork`

- **Sólo productividad**: Firefox ESR con políticas (telemetría/pocket/password manager desactivados), Thunderbird, LibreOffice, KeePassXC, COSMIC, audio, impresión, SSH.
- **Sin toolchains de desarrollo, gaming, multimedia ni Docker/libvirt** (decisión `classify`: `work_toolchains = sin_toolchains`, 0.97). El desarrollo se hace en `enerbydev`.
- **Hardening**: firewall default-deny y sin puertos abiertos (SSH sólo por `tailscale0`), SSH por llave, `fail2ban`, AppArmor + `apparmor-profiles`, `auditd`, sysctl hardened.
- **Secretos aislados**: `sops-nix` configurado con clave age propia de `enerbywork` (`/var/lib/sops-nix/key.txt`); todavía sin secretos declarados. Se añadirán en `secrets/work/` con `sops` cuando se necesiten.

### `enerbyserver`

- **Monitoreo**: Prometheus (`:9090`, retención 15d), node_exporter local (`127.0.0.1:9100`), Grafana (`:3001`, datasources Prometheus/Loki, plugins declarativos de Grafana 13), Loki (`:3100`, retención 168h) y Grafana Alloy enviando journal → Loki. Secretos de Grafana vía `$__file{}` desde sops-nix.
- **NAS**: Samba (`/srv/nas`, share `nas`, SMB2+ mínimo, sin invitados) + NFS (`/srv/nas` para LAN `192.168.0.0/16`, `all_squash`, anonuid 1000) + `restic`/`borgbackup` instalados.
- **Caché binaria**: Harmonia (`:5000`) firmada con `enerbyserver-cache-1` (clave privada en sops); clave pública: `enerbyserver-cache-1:1HDsHk8Y90C3vDP4YAkyjM1G4XnRlFPiVXkC9TY798Y=`; GC semanal >30d y `ensureFree = 10G`.
- **CI local**: Forgejo (`:3000`, SQLite, LFS, dumps diarios, registro deshabilitado) + `forgejo-runner` (Docker + host) con token en sops.
- **Red**: sin puertos a internet; firewall sólo en `tailscale0` (trusted) y `lan0` (interfaz lógica; ajustar al nombre real). `networking.useDHCP = true`. Timezone UTC.
- **Headless**: sin COSMIC ni apps GUI.

### `enerbyservice`

- **Dokploy v0.31.13**: `systemd.services.dokploy-bootstrap` ejecuta el instalador oficial pineado por hash (`sha256-LhVwn32AmOdfMqUp+S3gQ1HwQisyNVYOXMejI6wUeq0=`) de forma idempotente si el servicio Swarm `dokploy` no existe. NixOS declara Docker, red, SSH, Tailscale y firewall; Dokploy y Traefik (contenedor en 80/443) se gestionan desde Dokploy.
- **Firewall**: `allowedTCPPorts = [22 80 443]`, `allowedUDPPorts = [443]`, `tailscale0` trusted. Regla raw de iptables/ip6tables restringe el puerto 3000 del panel a `tailscale0`/loopback porque Docker puede saltarse el firewall de NixOS.
- **Hardening**: `fail2ban`, AppArmor + profiles, `auditd`, sysctl hardened, SSH por llave.
- **Secretos**: `secrets/service/` con clave age propia.
- **Headless**: sin COSMIC ni apps GUI.
