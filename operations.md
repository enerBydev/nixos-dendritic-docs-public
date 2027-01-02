# Operación, bootstrap y runbooks

## 1. Provisionar un host nuevo y hardware local

### Instalar un host nuevo desde ISO/minimal

Procedimiento para instalar NixOS en un disco vacío desde la ISO/minimal. No
sirve para actualizar un host ya instalado (ver
[Actualizar un host existente](#actualizar-un-host-existente)).

1. **Arrancar la ISO/minimal y montar el destino en `/mnt`.** Conecta la red,
   particiona el disco (GPT + ESP/`/boot`, raíz y swap; para `enerbyservice`,
   ext4 sin LUKS ni hibernación) y monta los sistemas de archivos en `/mnt`.
   En los hosts con LUKS + Btrfs abre los contenedores y monta los subvolúmenes
   `@`, `@home` y `@nix` en `/mnt`, `/mnt/home` y `/mnt/nix` (más
   `/mnt/boot`); ejemplo orientativo (sustituye los placeholders y dispositivos
   por los reales):

   ```bash
   sudo cryptsetup luksOpen /dev/disk/by-uuid/<uuid-root> luks-root
   sudo mount -o subvol=@,compress=zstd,noatime /dev/mapper/luks-root /mnt
   sudo mkdir -p /mnt/home /mnt/nix /mnt/boot
   sudo mount -o subvol=@home,compress=zstd,noatime /dev/mapper/luks-root /mnt/home
   sudo mount -o subvol=@nix,compress=zstd,noatime /dev/mapper/luks-root /mnt/nix
   sudo mount /dev/disk/by-label/boot /mnt/boot
   ```

   Ajusta el esquema al host y a [storage-hibernation.md](storage-hibernation.md);
   no continúes hasta que `/mnt`, `/mnt/boot` (y `/mnt/home`/`/mnt/nix` si son
   Btrfs) estén montados.

2. **Clonar el repo en `/mnt/etc/nixos`.** El clon por defecto no inicializa
   submódulos (`docs/internal` es privado y no hace falta para evaluar o
   instalar; en CI `ci.yml` inicializa solo `docs/public` por HTTPS y no clona
   `docs/internal`):

   ```bash
   sudo mkdir -p /mnt/etc
   sudo git clone https://github.com/enerBydev/nixos-dendritic.git /mnt/etc/nixos
   # Opcional (solo documentación pública):
   sudo git -C /mnt/etc/nixos submodule update --init docs/public
   ```

   Si la ISO minimal no incluye `git`, úsalo temporalmente desde el live
   (`nix-shell -p git` o `nix shell nixpkgs#git -c ...`) sin instalarlo en el
   sistema destino. No uses `git clone --recurse-submodules` por defecto: falla
   al intentar clonar `docs/internal` sin llave/acceso SSH.

3. **Generar el hardware real en `/mnt/etc/nixos/hardware-configuration.nix`.**
   Con el sistema destino montado en `/mnt`:

   ```bash
   sudo nixos-generate-config --root /mnt
   # Alternativa que no crea configuration.nix:
   # sudo nixos-generate-config --root /mnt --show-hardware-config \
   #   | sudo tee /mnt/etc/nixos/hardware-configuration.nix >/dev/null
   ```

   `--root /mnt` escribe `/mnt/etc/nixos/hardware-configuration.nix` y, si no
   existe, un `/mnt/etc/nixos/configuration.nix` de plantilla que **no** usa el
   flake (puedes borrarlo o dejarlo sin trackear; no lo añadas al repo).
   `hardware-configuration.nix` queda sin trackear; el hardware local se guarda
   en `modules/_hardware/<host>.nix` con `skip-worktree` (ver
   [Hardware local y `skip-worktree`](#hardware-local-y-skip-worktree)).

4. **Fusionar y revisar el hardware (no copiarlo en bloque) e instalarlo con
   `scripts/use-local-hardware.sh`.** Revisa que el hardware generado incluya
   los `fileSystems` reales, `boot.initrd.luks.devices` de los filesystems LUKS
   y `swapDevices`; añade la swap LUKS que falte y `boot.resumeDevice`. Para
   **swapfile Btrfs** en una instalación nueva, crea el archivo antes de
   calcular el offset (NixOS lo reutiliza al arrancar):
   `sudo mkdir -p /mnt/swap && sudo btrfs filesystem mkswapfile --size 16G /mnt/swap/swapfile`,
   calcula `sudo btrfs inspect-internal map-swapfile -r /mnt/swap/swapfile` y pon
   ese valor en `boot.kernelParams = [ "resume_offset=<n>" ]` con
   `swapDevices = [ { device = "/swap/swapfile"; size = 16384; } ];` (ver
   [Fusionar LUKS, swap y `boot.resumeDevice` al provisionar](#fusionar-luks-swap-y-bootresumedevice-al-provisionar)
   y [storage-hibernation.md](storage-hibernation.md)).
   Conserva de la plantilla `modules/_hardware/<host>.nix` el loader/imports
   correspondiente (`imports = [ ./common-btrfs.nix ];` en `enerbypc`,
   `enerbydev`, `enerbywork` y `enerbyserver`, o GRUB ext4 en `enerbyservice`).
   Trabaja sobre una copia fuera del repo y pásala al script desde el repo
   montado en `/mnt/etc/nixos`:

   ```bash
   sudo cp /mnt/etc/nixos/modules/_hardware/<host>.nix /mnt/hardware-<host>.local.nix
   sudo cp /mnt/etc/nixos/hardware-configuration.nix /mnt/hardware-<host>.generated.nix
   sudoedit /mnt/hardware-<host>.local.nix   # fusionar fileSystems/LUKS/swap/resumeDevice reales
   cd /mnt/etc/nixos
   sudo ./scripts/use-local-hardware.sh --allow-real-hardware <host> /mnt/hardware-<host>.local.nix
   sudo git ls-files -v modules/_hardware/<host>.nix   # debe empezar por S (skip-worktree)
   ```

   El script evalúa el flake con el Nix del live
   (`nix eval ... nixosConfigurations`) contra `/mnt/etc/nixos`, valida que
   `<host>` exista, comprueba que el origen parezca hardware NixOS (`fileSystems`
   o `boot`), copia a `modules/_hardware/<host>.nix`, marca `skip-worktree` y
   verifica `S`; avisa si falta `boot.resumeDevice` con swap/Btrfs. No hace falta
   `nixos-enter` para este paso (el sistema destino aún no está instalado); si
   el Nix del live no tiene flakes activados, prefija
   `sudo NIX_CONFIG='experimental-features = nix-command flakes'`. El clon en
   `/mnt/etc/nixos` es propiedad de root en la ISO: ejecuta como root (`sudo`)
   todos los comandos de git/script sobre él; tras el primer arranque normaliza
   la propiedad a `enerby` (ver paso 6). Si el origen no tuviera UUIDs reales
   (caso raro), omite `--allow-real-hardware`; con UUIDs reales es obligatorio
   confirmar y **no** ejecutar `git add -f` sobre `modules/_hardware/<host>.nix`
   (ver [Hardware local y `skip-worktree`](#hardware-local-y-skip-worktree)).

5. **Instalar el sistema en `/mnt` con `nixos-install`:**

   ```bash
   sudo nixos-install --flake /mnt/etc/nixos#<host>
   ```

   `nixos-install` copia Nix y el sistema al disco montado en `/mnt` e instala
   el bootloader; pide la contraseña de root (puedes añadir
   `--no-root-passwd` si no quieres contraseña de root; SSH root está
   deshabilitado). No ejecutes `nixos-rebuild` desde el live para instalar en
   `/mnt`: ese comando actúa sobre el sistema en ejecución (la ISO), no sobre el
   destino. Si `nixos-install` falla por red o descarga, es idempotente y puedes
   repetirlo.

6. **Bootstrap de contraseña de `enerby` y reinicio.** Con el sistema ya
   instalado en `/mnt` y antes del primer arranque:

   ```bash
   sudo nixos-enter --root /mnt -c 'passwd enerby'
   sudo nixos-enter --root /mnt -c 'grep "^enerby:" /etc/shadow'   # debe mostrar hash
   sudo umount -R /mnt
   sudo reboot
   ```

   Ver [Bootstrap de contraseña de enerby](#bootstrap-de-contraseña-de-enerby).
   Tras el primer arranque, normaliza la propiedad del checkout y verifica:

   ```bash
   sudo chown -R enerby:users /etc/nixos   # permite operar como enerby (git, checks, pull)
   nixos-version
   git -C /etc/nixos ls-files -v modules/_hardware/<host>.nix   # empieza por S
   swapon --show
   cat /proc/cmdline | tr ' ' '\n' | grep -E '^resume'
   tailscale status   # en hosts con Tailscale (ver sección 2)
   ```

### Actualizar un host existente

`nixos-rebuild switch` solo se ejecuta **desde el sistema ya instalado y
arrancado**; no sirve para instalar en `/mnt` desde la ISO. Actualiza el host
con:

```bash
cd /etc/nixos
./scripts/ci/check.sh
sudo nixos-rebuild switch --flake /etc/nixos#<host>
# Alternativas: boot (aplica en el próximo arranque), test (no permanente),
# build (solo construye) o switch --rollback.
```

- Antes de actualizar hardware local o hacer `git pull`/`git merge` que toque
  `modules/_hardware/`, sigue [Hardware local y `skip-worktree`](#hardware-local-y-skip-worktree).
- `nixos-rebuild switch` cambia la generación activa del host actual;
  `nixos-install` (sección anterior) instala un host nuevo en `/mnt`. No mezcles
  ambos flujos.

### Hardware local y `skip-worktree`

- `scripts/use-local-hardware.sh` valida que `<host>` exista en `nixosConfigurations` del flake (sin lista hardcodeada), comprueba que el origen parezca una configuración de hardware NixOS (`fileSystems` o `boot`), copia a `modules/_hardware/<host>.nix`, ejecuta `git update-index --skip-worktree` y verifica que `git ls-files -v` muestre la marca `S`.
- **UUIDs reales**: el script rechaza orígenes con UUIDs reales (distintos del UUID cero) salvo que se pase `--allow-real-hardware`. Ese flag confirma que el hardware es local y **no se commiteará**; no ejecutes `git add -f` sobre `modules/_hardware/<host>.nix`. El CI inspecciona el contenido del índice git de `modules/_hardware/*.nix` (`scripts/ci/check-tracked-hardware.sh`) y falla si hay UUIDs reales stageados, pero no rompe con el hardware local en `skip-worktree`.
- **Hibernación**: `nixos-generate-config` no genera `boot.resumeDevice` (y no detecta el swap LUKS para reanudar). El script imprime un `WARNING` si el origen tiene `swapDevices` no vacío o `fsType = "btrfs"` sin `boot.resumeDevice`; añade el mapper de swap y, para swapfile Btrfs, `resume_offset` en `boot.kernelParams`. Al fusionar, conserva también los `boot.initrd.luks.devices` generados. Ver [storage-hibernation.md](storage-hibernation.md) y la sección siguiente.
- **`skip-worktree` y actualizaciones**: el índice git conserva la plantilla pública, pero el estado es local. Ejecuta estos comandos como propietario del checkout (`enerby` tras `sudo chown -R enerby:users /etc/nixos` en un host recién instalado) o prefíjalos con `sudo` si el clon sigue siendo de root. Antes de `git pull` o `git merge` que toquen `modules/_hardware/`, respalda el hardware real fuera del repo, desmarca `skip-worktree`, restaura el placeholder del índice y, después del pull, vuelve a instalar el hardware local:
  ```bash
  cp modules/_hardware/<host>.nix /ruta/segura/hardware-<host>.local.nix
  git update-index --no-skip-worktree modules/_hardware/<host>.nix
  git checkout -- modules/_hardware/<host>.nix   # o: git stash push -- modules/_hardware/<host>.nix
  git pull
  ./scripts/use-local-hardware.sh --allow-real-hardware <host> /ruta/segura/hardware-<host>.local.nix
  git ls-files -v modules/_hardware/<host>.nix   # debe empezar por S
  ```
  Sin `--no-skip-worktree` y la restauración del placeholder, `git pull`/`merge` puede abortar con “Los cambios locales … serán sobrescritos”. El hardware real se restaura **después** del pull con el script; no ejecutes `git add -f` sobre `modules/_hardware/<host>.nix`.
- Para volver a la plantilla pública: respalda primero el hardware real, ejecuta `git update-index --no-skip-worktree modules/_hardware/<host>.nix` y `git checkout -- modules/_hardware/<host>.nix`.
- Las plantillas públicas de `_hardware/` son genéricas (sin UUIDs reales). En `enerbydev`, el hardware real se mantiene local con `git update-index --skip-worktree modules/_hardware/enerbydev.nix` (el commit público conserva la plantilla).
- Las plantillas de `enerbypc`, `enerbydev`, `enerbywork` y `enerbyserver` asumen **Btrfs + swap LUKS + hibernación** (`boot.resumeDevice`); ajustar los mapper reales (`/dev/mapper/luks-...`) y conservar `boot.resumeDevice`. Mientras sigan los placeholders `/dev/mapper/luks-root`/`/dev/mapper/luks-swap` y `boot.initrd.luks.devices` vacío, el aspecto `power-hibernation` emite `warnings` de evaluación (no bloqueantes); desaparecen al fijar los mappers reales y los dispositivos LUKS del initrd. Ver [storage-hibernation.md](storage-hibernation.md). La plantilla de `enerbyservice` usa ext4 sin hibernación por defecto.
- **Interfaz LAN de `enerbyserver`**: el host y los aspectos `server-*` abren sus puertos en `networking.firewall.interfaces.<lanInterface>` usando la opción de flake-parts `dendritic.lanInterface` (`modules/options.nix`), cuyo default `"lan0"` es un **placeholder lógico** para que la plantilla pública evalúe sin hardware real. La opción no crea ni renombra la interfaz. Al provisionar, identifica la NIC real con `ip -br link` (p. ej. `enp1s0`) y añádela al attrset que devuelve `modules/hosts/enerbyserver.nix`:
  ```nix
  {
    dendritic.lanInterface = "enp1s0";
    dendritic.hosts.${hostName} = hostModule;
  }
  ```
  Mientras siga `"lan0"`, la evaluación de `enerbyserver` emite un `warning` recordando sustituirlo (no es una assertion: la plantilla pública sigue evaluando). El check `scripts/ci/check-lan-interface.sh` verifica que no hay referencias hardcodeadas a `interfaces.lan0`, que la clave de `networking.firewall.interfaces` coincide con la opción y que cambiar la opción mueve las reglas conservando los puertos. Ver [hosts.md](hosts.md).
- **Subred NFS de `enerbyserver`**: el export NFS de `/srv/nas` usa como clave la opción de flake-parts `dendritic.lanSubnet` (`modules/options.nix`), con default placeholder seguro `"192.168.1.0/24"` (no toda la RFC1918). Al provisionar, fija la subred LAN real en `modules/hosts/enerbyserver.nix` (por ejemplo `dendritic.lanSubnet = "10.20.30.0/24";`); mientras siga el placeholder, la evaluación emite un `warning` no bloqueante. `scripts/ci/check-server-hardening.sh` verifica que `dendritic.lanSubnet` es la clave única del export `/srv/nas` y que no queda `192.168.0.0/16` hardcodeado en `modules/`.
- El repo incluye por defecto una clave pública SSH (`ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGRwndEdRRcV8IFhMGGFaU/mbRH2QHTdgdZKqdJY9yFO enerby@nixos-dendritic`); la privada está en `~/.ssh/id_ed25519` de la máquina de administración (fuera del repo). Sustituirla por la clave propia al clonar. `PasswordAuthentication = false` y `PermitRootLogin = no` están activos en todos los hosts.

### Fusionar LUKS, swap y `boot.resumeDevice` al provisionar

`nixos-generate-config --root /mnt` (o `--show-hardware-config`) **no genera `boot.resumeDevice`** y no detecta la swap LUKS para reanudar: para los filesystems montados sobre LUKS sí emite `boot.initrd.luks.devices`, pero `swapDevices` sale de `/proc/swaps` y la hibernación queda sin configurar. Copiar el archivo generado sobre la plantilla sin fusionar deja `boot.resumeDevice = ""`, y la aserción de `power-hibernation` falla en evaluación.

En los hosts Btrfs con swap en partición LUKS (`enerbypc`, `enerbydev`, `enerbywork`, `enerbyserver`), fusiona explícitamente estos bloques en la copia de trabajo de `modules/_hardware/<host>.nix` antes de instalar el hardware local (conservando lo generado y sustituyendo los placeholders por los valores reales del host, sin commitearlos):

```nix
# Dispositivos LUKS que debe desbloquear el initrd (generados por
# nixos-generate-config para /, /home y /nix; añade la swap si falta).
boot.initrd.luks.devices."luks-<uuid-root>" = {
  device = "/dev/disk/by-uuid/<uuid-root>";
};
boot.initrd.luks.devices."luks-<uuid-swap>" = {
  device = "/dev/disk/by-uuid/<uuid-swap>";
  keyFile = "/boot/crypto_keyfile.bin"; # si se usa keyfile para desbloquear
};

swapDevices = [
  { device = "/dev/mapper/luks-<uuid-swap>"; }
];

# Mismo mapper que swapDevices (y que /etc/fstab); NixOS añade `resume=` solo.
boot.resumeDevice = "/dev/mapper/luks-<uuid-swap>";
```

- Ajusta `fileSystems.*.device`, `swapDevices` y `boot.resumeDevice` a los **mappers reales** (`ls -l /dev/mapper/`); el nombre de cada entrada de `boot.initrd.luks.devices` debe coincidir con el mapper que referencian `fileSystems`/`swapDevices`.
- Comprueba la fusión antes de instalar (`nixos-install`) o cambiar (`nixos-rebuild switch`):
  ```bash
  cd /mnt/etc/nixos   # o /etc/nixos en un host ya instalado
  # En la ISO el clon es de root (usa sudo); en un host instalado puede omitirse si es de enerby.
  sudo nix eval --json .#nixosConfigurations.<host>.config --apply 'c: {
    resume = c.boot.resumeDevice;
    luks = builtins.attrNames c.boot.initrd.luks.devices;
    swap = map (s: s.device) c.swapDevices;
  }'
  ```
  No deben aparecer los `warnings` de placeholder (`luks-swap`) ni de `boot.initrd.luks.devices` vacío de `power-hibernation`.
- Tras arrancar, verifica `swapon --show` y que `/proc/cmdline` contenga `resume=<mapper>` (`cat /proc/cmdline | tr ' ' '\n' | grep '^resume='`); `swapon --show` muestra el dispositivo de bloque subyacente y el mapper es su symlink en `/dev/mapper/`.
- Si el host no usa LUKS o no tiene swap (p. ej. `enerbyservice` ext4), adapta la plantilla a ese esquema, no importes `power-hibernation` y deja `swapDevices = [ ];` sin `boot.resumeDevice`; si usa swapfile Btrfs, sigue [storage-hibernation.md](storage-hibernation.md) y añade `resume_offset` en `boot.kernelParams`.

### Bootstrap de contraseña de enerby

El repositorio **no almacena contraseña ni hash en claro**: `modules/aspects/user-enerby.nix` deja `hashedPassword`/`initialPassword` sin definir y NixOS mantiene `mutableUsers = true`. En un host recién instalado `enerby` puede entrar por SSH con su llave, pero `sudo` (con `security.sudo.wheelNeedsPassword = true`) y el greeter de COSMIC no pueden autenticar hasta que exista una contraseña para el usuario.

Después de `nixos-install` y antes del primer arranque, desde la ISO/instalador con el sistema instalado en `/mnt`:

```bash
sudo nixos-enter --root /mnt -c 'passwd enerby'
```

Si el host ya está instalado y accedes a una consola/TTY como root, ejecuta `passwd enerby`.

Verifica que `/etc/shadow` del sistema instalado tiene un hash para `enerby` (por ejemplo `sudo nixos-enter --root /mnt -c 'grep "^enerby:" /etc/shadow'` tras `nixos-install` y antes de reiniciar, o `sudo grep "^enerby:" /etc/shadow` en el sistema arrancado) y que `sudo`/COSMIC pueden autenticar con esa contraseña.

- Se mantiene `security.sudo.wheelNeedsPassword = true`: no desactives la contraseña de `sudo`; SSH sigue permitiendo sólo autenticación por llave.
- Opción futura recomendada para provisión 100 % desatendida: gestionar la contraseña con `sops-nix` (`hashedPasswordFile` o `initialHashedPassword`) en lugar de incrustarla en el usuario global; nunca commitear un hash o contraseña en claro.

## 2. Red y Tailscale

```bash
sudo tailscale up --ssh=false
tailscale status
sudo tailscale netcheck
```

- `enerbydev`, `enerbywork`, `enerbyserver`, `enerbyservice`: `services.tailscale.enable = true` y `networking.firewall.trustedInterfaces = [ "tailscale0" ]` (sin duplicados; NixOS añade `lo`). `enerbypc` no importa `tailscale`.
- **Política de firewall (UDP 41641)**: `modules/aspects/tailscale.nix` fija `services.tailscale.openFirewall = lib.mkDefault false`; cada host puede sobrescribirlo en su `hostModule`. `openFirewall = true` abre únicamente UDP 41641 (`services.tailscale.port`, el puerto WireGuard de Tailscale) para conexiones directas entrantes y **no** abre ningún puerto de servicios. `openFirewall = false` no abre UDP 41641: Tailscale sigue funcionando por DERP/relay o agujereado saliente (NAT traversal), con mayor latencia/ancho de banda cuando no consigue ruta directa.
  - `enerbydev` (LAN doméstica/VPN): `services.tailscale.openFirewall = true` fijado en `modules/hosts/enerbydev.nix` → UDP 41641 abierto para conexiones directas.
  - `enerbywork`, `enerbyserver`, `enerbyservice`: mantienen `openFirewall = false` → sin UDP 41641 (mínimo ataque; server con cero puertos a internet y service sólo 80/443 TCP + 443 UDP); usan DERP/relay o agujereado saliente.
  - **Verificación tras provisionar**: `tailscale status` muestra la ruta por peer (`direct` o `relay "<región>"`); `sudo tailscale netcheck` informa `UDP: true/false`, puerto 41641 y NAT/mapeo. En `enerbydev` se espera ruta directa cuando la red lo permite; en work/server/service una ruta `relay`/DERP es esperada y no un fallo (no abrir UDP 41641 global en esos hosts). `tailscale ping <peer>` permite confirmar si el camino es directo o relay. El check `scripts/ci/check-tailscale-policy.sh` valida la evaluación de `openFirewall`, `allowedUDPPorts` y `trustedInterfaces` en los 4 hosts; cualquier override para abrir directo en otro host debe actualizar ese check y esta política.
- `enerbypc` y `enerbydev`: perfil doméstico/dev; se mantiene Avahi/mDNS de COSMIC con `services.avahi.openFirewall = true` (UDP/5353 abierto en LAN) para descubrimiento de dispositivos. Ambos importan `hardening-common` (fail2ban, AppArmor + `apparmor-profiles`, auditd, sysctl y límites SSH) sin cambiar su política de firewall (pc: TCP 22 + UDP 5353/trusted `lo`; dev: TCP 22 + UDP 5353/41641 y `tailscale0` trusted).
- `enerbywork`: firewall default-deny sin puertos abiertos TCP/UDP; Avahi/mDNS desactivado (`services.avahi.enable = false`, `openFirewall = false`); Tailscale con `openFirewall = false` (sin UDP 41641, DERP/relay); SSH sólo a través de `tailscale0`. No abrir 22 a LAN/WAN. `hardening-workstation` importa `hardening-common` (fail2ban, AppArmor + `apparmor-profiles`, auditd, sysctl y límites SSH).
- `enerbyserver`: sólo `tailscale0` y la interfaz LAN configurada en `dendritic.lanInterface` (default placeholder `lan0`; fijar la NIC real en `modules/hosts/enerbyserver.nix` y ajustar la subred NFS con `dendritic.lanSubnet`, default placeholder `192.168.1.0/24`). Tailscale con `openFirewall = false` (sin UDP 41641, DERP/relay; cero puertos globales a internet). Importa `hardening-common`: fail2ban, AppArmor + `apparmor-profiles`, auditd, sysctl hardened y límites SSH activos. En la interfaz LAN sólo se abren SSH (22), Harmonia (5000) y NAS/Samba/NFS; los paneles/servicios internos Forgejo (3000), Grafana (3001), Prometheus (9090) y Loki (3100) no se abren en LAN: quedan sólo por `tailscale0` (trusted, cifrado con WireGuard) y loopback. `scripts/ci/check-server-access.sh` valida que esos puertos no estén en LAN, que la lista LAN legítima no cambie, que no haya puertos globales, que `tailscale0` siga trusted sin duplicados y que servicios/URLs internos sigan coherentes.
- `enerbyservice`: firewall público sólo 80/443 TCP + 443 UDP (Traefik HTTP/HTTPS y HTTP/3); `tailscale0` trusted para administración. SSH sólo por Tailscale (`ssh enerby@<tailscale-ip>`), sin 22 público; `hardening-edge` → `hardening-common` mantiene `fail2ban`, AppArmor + `apparmor-profiles`, `auditd`, sysctl hardened y límites SSH activos. Tailscale con `openFirewall = false`: el `[443]` UDP es de Traefik/HTTP/3, no se añade 41641 (usa DERP/relay o agujereado saliente).
- **Hardening común a los 5 hosts**: `hardening-common` habilita `fail2ban`, AppArmor + `apparmor-profiles`, `auditd`, sysctl (`kernel.kptr_restrict=2`, `kernel.dmesg_restrict=1`, `kernel.unprivileged_bpf_disabled=1`, `kernel.yama.ptrace_scope=1`, `kernel.randomize_va_space=2`, `fs.protected_hardlinks`/`symlinks=1`, `fs.suid_dumpable=0`, etc.) y límites SSH (`MaxAuthTries=3`, `LoginGraceTime=30`, `ClientAliveInterval=300`, `ClientAliveCountMax=2`) sin duplicar `ports=[22]` ni `AllowUsers=[enerby]`. El aspecto no añade reglas de firewall: cada host conserva su exposición LAN/Tailscale. `scripts/ci/check-hardening-coverage.sh` (sección 14 de `scripts/ci/check.sh`) evalúa los 5 hosts, exige la línea base y valida que la política de firewall/mDNS/Tailscale no cambie (pc/dev/work/server/service); tras un `switch`, comprobar `systemctl status fail2ban apparmor auditd` y `sysctl kernel.kptr_restrict kernel.dmesg_restrict kernel.yama.ptrace_scope kernel.unprivileged_bpf_disabled`.

### Modelo de confianza LAN/Tailscale

- **LAN doméstica (confianza limitada)**: en `enerbyserver` la interfaz `dendritic.lanInterface` sólo expone SSH (22), Harmonia (5000) y NAS/Samba/NFS (139/445/111/2049/20048/32765/32769 TCP y 137/138/111/2049/20048/32765/32769 UDP). El export NFS de `/srv/nas` está restringido a `dendritic.lanSubnet` (no a toda la RFC1918) y Samba usa `smb encrypt = desired`.
- **Paneles internos sólo por Tailscale/loopback**: Forgejo (3000), Grafana (3001), Prometheus (9090) y Loki (3100) no se abren en LAN; se acceden por `tailscale0` (trusted) o loopback. El HTTP que viaja por Tailscale va cifrado por WireGuard entre peers y nunca en claro por la red local. `ROOT_URL`/`root_url` usan `http://enerbyserver:<puerto>/` a través de MagicDNS/IP tailnet; el runner, Alloy y los datasources usan `127.0.0.1`.
- **TLS extremo a extremo (mejora futura)**: no se añade proxy TLS propio ahora. Si la LAN deja de considerarse confiable o se requiere cifrado extremo a extremo/autenticación delante de los paneles incluso dentro de Tailscale, añadir un reverse proxy con TLS interno, mantener los puertos cerrados en LAN y actualizar `scripts/ci/check-server-access.sh` y esta documentación.

## 3. Secretos sops

Ver [secrets.md](secrets.md). Resumen:

```bash
sudo install -d -m 700 /var/lib/sops-nix
sudo install -m 600 /ruta/segura/<host>.age /var/lib/sops-nix/key.txt
sudo nixos-rebuild switch --flake .#<host>
```

Si el host arranca sin la clave, los servicios que usan secretos fallarán hasta instalar `/var/lib/sops-nix/key.txt`.

### Permisos y consumo de secretos en `enerbyserver`

- `server/grafana-admin` y `server/grafana-secret-key` son `grafana:grafana 0400`: el proceso de Grafana corre como `User=grafana` y los lee directamente con `$__file{/run/secrets/server/...}`.
- `server/harmonia-cache-key` y `server/forgejo-runner-token` son `root:root 0400` a propósito. Harmonia y `forgejo-runner` usan `DynamicUser=true`; systemd (root) abre el archivo y lo entrega mediante `LoadCredential` (Harmonia: `sign-key-0` y `SIGN_KEY_PATHS=%d/sign-key-0`; runner: `server__connections__default__token_url`). El usuario dinámico no lee `/run/secrets/...` directamente; no cambiar el owner a `harmonia` ni al usuario del runner (puede no existir durante la activación de sops-nix y root-only es más restrictivo).
- `scripts/ci/check-secret-consumers.sh` (sección 16 de `scripts/ci/check.sh`) evalúa rutas, unidades, `LoadCredential`, `SIGN_KEY_PATHS` y permisos, y falla si un secreto consumido no es legible por su servicio (lectura directa o `LoadCredential`). Sólo imprime metadatos, nunca valores.

## 4. `enerbyserver`: servicios

### Forgejo

- Interfaz: `http://enerbyserver:3000/` o `http://<tailscale-ip>:3000/` **sólo por Tailscale** (MagicDNS/IP tailnet) o loopback; no se abre en LAN. El HTTP viaja cifrado dentro del túnel WireGuard de Tailscale, nunca en claro por la LAN; `ROOT_URL = "http://enerbyserver:3000/"` se usa a través de Tailscale.
- Registro deshabilitado. `forgejo` está en `/run/current-system/sw/bin/forgejo` porque `modules/aspects/server-ci.nix` añade `config.services.forgejo.package` a `environment.systemPackages`. Crear el admin **después del primer arranque/servicio** (cuando `forgejo-secrets` y el `preStart` ya generaron `/var/lib/forgejo/custom/conf/app.ini` e inicializaron la base SQLite) y ejecutando la CLI como el usuario `forgejo` (la configuración fija `RUN_USER = forgejo` y `app.ini`/la DB pertenecen a `forgejo:forgejo`), con `--config` y `--work-path` explícitos a las rutas del servicio:
  ```bash
  sudo sh -c 'set -C; umask 077; sudo -u forgejo forgejo --config /var/lib/forgejo/custom/conf/app.ini --work-path /var/lib/forgejo admin user create --admin --username enerby --email admin@enerby.dev --random-password > /root/forgejo-admin-pass'
  sudo cat /root/forgejo-admin-pass   # copiar la contraseña a KeePassXC
  sudo shred -u /root/forgejo-admin-pass
  ```
- El `sudo sh -c 'set -C; umask 077; … > /root/forgejo-admin-pass'` hace que el archivo lo cree root con permisos `0600` fuera de `/tmp` compartido; `set -C` (noclobber) evita truncar una copia existente (si el archivo ya existe, léelo/guárdalo y bórralo antes de reintentar; si la creación falla, borra el archivo vacío antes de repetir). Comprueba que el comando termina con `exit 0` antes de leerlo y bórralo con `shred -u` en cuanto lo guardes. `--random-password` imprime por stdout la contraseña generada junto con la confirmación (`New user ... has been successfully created!`); Forgejo 15 no tiene un flag para escribirla directamente a un archivo. Verifica el alta con:
  ```bash
  sudo -u forgejo forgejo --config /var/lib/forgejo/custom/conf/app.ini --work-path /var/lib/forgejo admin user list
  ```
- Runner: registrar el runner en Forgejo (Site Administration → Actions → Runners → Create new runner) y copiar `uuid` y `token`:
  - `uuid` → `modules/aspects/server-ci.nix` (`server.connections.default.uuid`; el placeholder actual es `00000000-...`).
  - `token` → cifrar en `secrets/server/example.yaml` con clave `forgejo-runner-token` (`sops secrets/server/example.yaml`).
  - Aplicar con `sudo nixos-rebuild switch --flake .#enerbyserver`.
- El token se declara `root:root 0400` y systemd lo entrega al runner `DynamicUser` mediante `LoadCredential=server__connections__default__token_url:...`; el runner no lo lee directamente de `/run/secrets`.
- El runner es Docker-only por defecto: label `docker:docker://node:24-bookworm` con `runtimes.host = false` y sin label `host:host` (el runtime host es root-equivalente y queda deshabilitado por seguridad; si se necesita, habilitarlo sólo con un runner/VM/usuario dedicado aislado). Los jobs Docker corren con acceso al daemon Docker: no confiar en PRs no revisados en este runner.

### Grafana / Prometheus / Loki / Alloy

- URLs (sólo por Tailscale/loopback, nunca LAN): Grafana `http://enerbyserver:3001` (o `http://<tailscale-ip>:3001`), Prometheus `http://enerbyserver:9090` (o IP tailnet) y Loki `http://enerbyserver:3100` (API interna). El HTTP viaja cifrado por WireGuard dentro de Tailscale; no hay TLS propio ni apertura en LAN.
- Usuario `admin`; contraseña y `secret_key` son valores aleatorios reales cifrados en sops y se leen de `/run/secrets/server/grafana-*`. Sus archivos son `grafana:grafana 0400` porque el proceso Grafana (`User=grafana`) los abre directamente con `$__file{}` (a diferencia de Harmonia/runner, que usan `LoadCredential`).
- Datasources Prometheus y Loki provisionados; plugins `grafanaPlugins.prometheus` y `grafanaPlugins.loki` declarados (Grafana 13 los separó del paquete base).
- Alloy lee el journal del sistema y lo envía a Loki (`127.0.0.1:3100`).

### Samba / NFS

- Share Samba `nas` en `/srv/nas`, usuario `enerby`. Crear contraseña Samba:
  ```bash
  sudo smbpasswd -a enerby
  ```
- NFS exporta `/srv/nas` a la subred indicada por `dendritic.lanSubnet` (default placeholder `192.168.1.0/24`, warning en evaluación mientras siga el placeholder) con `rw,sync,no_subtree_check,all_squash,anonuid=1000,anongid=100`. Fijar la subred LAN real con `dendritic.lanSubnet` en `modules/hosts/enerbyserver.nix` al provisionar; `scripts/ci/check-server-hardening.sh` valida que es la clave única del export.
- Puertos abiertos en la interfaz LAN `dendritic.lanInterface` (placeholder `lan0`): SSH 22, Harmonia 5000 y NAS/Samba/NFS 139, 445, 111, 2049, 20048, 32765, 32769 (TCP) y 137, 138, 111, 2049, 20048, 32765, 32769 (UDP). Los puertos 3000/3001/9090/3100 de Forgejo/Grafana/Prometheus/Loki no se abren en LAN (sólo `tailscale0` trusted y loopback); los puertos globales quedan vacíos. `scripts/ci/check-server-access.sh` valida la lista exacta y la ausencia de aperturas LAN de paneles.

### Caché Harmonia

- Endpoint: `http://enerbyserver:5000` (o IP Tailscale).
- Clave pública: `enerbyserver-cache-1:1HDsHk8Y90C3vDP4YAkyjM1G4XnRlFPiVXkC9TY798Y=`.
- Clientes (opcional):
  ```nix
  nix.settings = {
    substituters = [ "http://enerbyserver:5000" ];
    trusted-public-keys = [ "enerbyserver-cache-1:1HDsHk8Y90C3vDP4YAkyjM1G4XnRlFPiVXkC9TY798Y=" ];
  };
  ```
- La clave privada de firma está en sops (`server/harmonia-cache-key`) como `root:root 0400`: el módulo NixOS de Harmonia la entrega mediante `LoadCredential=sign-key-0:/run/secrets/server/harmonia-cache-key` y `SIGN_KEY_PATHS=%d/sign-key-0`. Es systemd (root) quien abre el secreto; el servicio `DynamicUser` `harmonia` consume la credencial montada y no necesita permiso directo sobre `/run/secrets`. Si se pierde, regenerar con `nix key generate-secret --key-name enerbyserver-cache-1` y actualizar la pública en clientes.

## 5. `enerbyservice`: Dokploy

- `systemd.services.dokploy-bootstrap` ejecuta el instalador oficial de Dokploy **v0.31.13** (hash verificado) una sola vez si el servicio Swarm `dokploy` no existe. Crea el stack Dokploy (panel + PostgreSQL 16 + Traefik) en Docker Swarm.
- **Orden de arranque**: `dokploy-firewall-guard` declara `before = [ "dokploy-bootstrap.service" ]` y `after = [ "docker.service" "firewall.service" ]`; `dokploy-bootstrap` lo espera y lo requiere (`after`/`requires`). Así las reglas raw existen antes de que el instalador publique el panel en el puerto 3000.
- **Verificación y reaplicación**: comprobar las reglas raw tras provisionar o cambiar el firewall:
  ```bash
  sudo iptables -t raw -S PREROUTING | grep -- '--dport 3000'
  sudo ip6tables -t raw -S PREROUTING | grep -- '--dport 3000'
  ```
  Deben aparecer reglas `DROP` para TCP 3000 salvo `tailscale0` y `lo`. NixOS recarga `firewall.service` sin vaciar la tabla `raw` y propaga la recarga al guard; si se reinicia el firewall o se vacía la tabla manualmente, reaplicar con `sudo systemctl restart dokploy-firewall-guard` y volver a verificar.
- **Acceso inicial al panel (3000)**: sólo por `tailscale0` o loopback gracias a la regla raw de `dokploy-firewall-guard`; entrar con `http://<tailscale-ip-del-vps>:3000` o túnel SSH:
  ```bash
  ssh -L 3000:127.0.0.1:3000 enerby@<tailscale-ip>
  ```
  No abrir 3000 en el firewall público.
- Crear la cuenta admin en el panel y configurar un dominio con HTTPS (Traefik de Dokploy).
- Tras verificar el dominio, deshabilitar el puerto 3000 en Dokploy:
  ```bash
  sudo docker service update --publish-rm "published=3000,target=3000,mode=host" dokploy
  ```
- Actualizar Dokploy (manual, desde release pinada):
  ```bash
  curl -fsSL https://github.com/Dokploy/dokploy/releases/download/v0.31.13/install.sh | sudo bash -s update
  ```
- **Naturaleza híbrida**: NixOS gestiona Docker, firewall, SSH, Tailscale, hardening y el bootstrap; Dokploy gestiona aplicaciones, bases de datos y configuración de Traefik de forma imperativa en `/etc/dokploy` y volúmenes Docker. Los backups de Dokploy/Postgres deben programarse desde Dokploy o con restic.

## 6. Actualizaciones y rollback

```bash
cd /etc/nixos
nix flake update                # actualizar inputs (revisar PR en dev)
nix fmt -- --ci
./scripts/ci/check.sh
sudo nixos-rebuild build --flake .#<host>
sudo nixos-rebuild switch --flake .#<host>
# Rollback:
sudo nixos-rebuild switch --rollback
```

- No ejecutar `switch` sin build previo en hosts remotos; usar `--target-host`/`--build-host` o el runner de CI.
- `hardware-configuration.nix` real no se publica; tras `nixos-generate-config`, revisar que no se añadan claves o tokens.

## 7. `enerbypc`: GeForceNOW (Flatpak)

- El aspecto `gaming-geforcenow` habilita Flatpak declarativo con `nix-flatpak`, añade los remotos `flathub` y `GeForceNOW` (repositorio oficial de NVIDIA: `https://international.download.nvidia.com/GFNLinux/flatpak/geforcenow.flatpakrepo`) y declara la app `com.nvidia.geforcenow`.
- Al hacer `switch`, `flatpak-managed-install.service` instala remotos y app; un timer semanal actualiza Flatpak (`update.auto.enable = true`).
- Uso:

```bash
flatpak list --app
flatpak run com.nvidia.geforcenow
flatpak remotes --show-details
```

- Iniciar sesión con la cuenta NVIDIA dentro de la app. GeForceNOW no está en nixpkgs; el Flatpak oficial es la vía soportada por NVIDIA. No se habilita `uninstallUnmanaged`, así que las apps Flatpak instaladas manualmente se conservan (las no gestionadas no se tocan).
- Requiere COSMIC/Wayland con XWayland y aceleración gráfica; el cliente es unfree pero se distribuye fuera del store de Nix, por lo que `allowUnfree` no aplica a esta app. La GPU/driver VA-API se elige al provisionar según el hardware: ver [GPU y VA-API en enerbypc](#8-gpu-y-va-api-en-enerbypc).

## 8. GPU y VA-API en `enerbypc`

La plantilla `modules/_hardware/enerbypc.nix` **no fija driver GPU ni paquetes VA-API** porque la GPU real aún no se conoce: por defecto `services.xserver.videoDrivers` queda en `["modesetting", "fbdev"]` y `hardware.graphics.enable = true` (activado por Steam) aporta Mesa/RADV para lo básico en AMD/Intel. NVIDIA requiere el driver propietario; `hardware.nvidia.videoAcceleration` (activo por defecto) añade `pkgs.nvidia-vaapi-driver` para VA-API.

1. Detecta la GPU en el host provisionado:

```bash
lspci -k | grep -A3 -E 'VGA|3D'
```

2. Descomenta **un solo** bloque en `modules/_hardware/enerbypc.nix` (si usas `extraPackages`, añade `pkgs` a los argumentos del módulo, `{ pkgs, ... }:`):

- **NVIDIA propietario** (requiere unfree; `base` ya habilita `nixpkgs.config.allowUnfree = true`):
  ```nix
  services.xserver.videoDrivers = [ "nvidia" ];
  # Obligatorio con drivers >= 560: true para Turing+ (RTX/GTX 16xx), false para anteriores.
  hardware.nvidia.open = true;
  # `hardware.nvidia.videoAcceleration` está activo por defecto y ya añade
  # `pkgs.nvidia-vaapi-driver` a `hardware.graphics.extraPackages`; no lo dupliques.
  # Si lo desactivas, añádelo explícitamente:
  # hardware.nvidia.videoAcceleration = false;
  # hardware.graphics.extraPackages = [ pkgs.nvidia-vaapi-driver ];
  ```
  Con el paquete NVIDIA por defecto (>= 535), `hardware.nvidia.modesetting.enable` ya es `true`; no hace falta fijarlo salvo con drivers más antiguos o configuraciones SLI.
- **AMD** (Mesa/RADV ya cubre OpenGL/Vulkan; añade libva/VDPAU si lo necesitas):
  ```nix
  hardware.graphics.extraPackages = with pkgs; [
    libva
    libva-vdpau-driver
    libvdpau-va-gl
  ];
  ```
- **Intel** (Broadwell+ con `intel-media-driver`; GPUs antiguas con `intel-vaapi-driver`):
  ```nix
  hardware.graphics.extraPackages = with pkgs; [
    intel-media-driver
    libva
    libva-utils # proporciona vainfo
  ];
  ```

Paquetes y opciones verificados en el nixpkgs fijado: `nvidia-vaapi-driver` 0.0.18, `intel-media-driver` 26.3.5, `libva` 2.24.1, `libva-vdpau-driver` 0.7.4, `libvdpau-va-gl` 0.4.2-unstable-2025-05-18, `libva-utils` 2.24.0, `vulkan-tools` 1.4.363.0, `mesa-demos` 9.0.0; opciones `hardware.nvidia.modesetting.enable`, `hardware.nvidia.open`, `hardware.nvidia.videoAcceleration` y `hardware.graphics.extraPackages`.

3. Rebuild y verifica según la GPU:

```bash
sudo nixos-rebuild switch --flake .#enerbypc
nvidia-smi             # NVIDIA propietario
vainfo                 # VA-API (libva-utils)
vulkaninfo --summary   # Vulkan (vulkan-tools)
glxinfo -B             # OpenGL (mesa-demos)
flatpak run com.nvidia.geforcenow
steam
```

Si las utilidades de verificación no están en el sistema, ejecútalas sin instalar nada permanente, por ejemplo `nix shell nixpkgs#libva-utils -c vainfo`, `nix shell nixpkgs#vulkan-tools -c vulkaninfo --summary` o `nix shell nixpkgs#mesa-demos -c glxinfo -B`.

## 9. `enerbydev`: git, GitHub y worktrunk (`wt`)

- **Git**: Home Manager escribe `~/.config/git/config` con `user.name = "Rene Mendoza"`, `user.email = "admin@enerby.dev"`, `init.defaultBranch = "main"`. El repo `/etc/nixos` conserva además configuración local en `.git/config` (tiene prioridad sobre la global). Comprobar:

```bash
git config --list --show-origin
git var GIT_AUTHOR_IDENT
git -C /etc/nixos config --local --list
```

- **GitHub CLI**: `programs.gh.enable = true` con `git_protocol = "ssh"` y credential helper de Git. La autenticación no se guarda en el repo:

```bash
gh auth login        # una vez por host/usuario
gh auth status
```

- **worktrunk (`wt`)**: `programs.worktrunk.enable = true` (paquete 0.83.0), integración zsh (`enableZshIntegration = true`) y Claude Code (`claudeCodeIntegration.enable = true`: hooks de worktree, actividad, statusline y skill `/wt-switch-create`). `skip-shell-integration-prompt = true` evita que `wt` intente modificar `~/.zshrc` por su cuenta. Configuración generada en `~/.config/worktrunk/config.toml`.
- Uso típico:

```bash
wt --help
wt list
wt switch --create feature/mi-cambio
wt config show
wt config shell init zsh
```

- `wt config show` muestra el estado de la configuración y de la integración de shell (`SHELL INTEGRATION`); `wt config shell init zsh` genera el código de integración para `eval "$(wt config shell init zsh)"`. En NixOS/Home Manager la integración ya se gestiona con `programs.worktrunk.enableZshIntegration = true`: no ejecutar `wt config shell install` ni editar manualmente `~/.zshrc` si Home Manager la gestiona.
- Para OpenCode, el plugin opcional se instala con `wt config plugins opencode install` (no está gestionado por Home Manager). `gh` y `wt` solo se instalan en `enerbydev`; en los demás hosts no aplican al perfil.

## 10. Almacenamiento Btrfs, swap e hibernación

Ver la guía detallada en [storage-hibernation.md](storage-hibernation.md). Resumen operativo:

```bash
swapon --show
cat /proc/cmdline | tr ' ' '\n' | grep -E '^resume'
sudo systemctl hibernate
```

- `boot.resumeDevice` se define en `modules/_hardware/<host>.nix`; el aspecto `power-hibernation` falla en evaluación si falta y emite `warnings` no bloqueantes si aún usa el placeholder `/dev/mapper/luks-swap` o si `boot.initrd.luks.devices` está vacío con un mapper LUKS. Ver la [fusión LUKS/swap al provisionar](#fusionar-luks-swap-y-bootresumedevice-al-provisionar).
- Swap en partición LUKS: `boot.resumeDevice = "/dev/mapper/luks-<swap>"` (igual que `/etc/fstab`).
- Swapfile Btrfs: `swapDevices = [ { device = "/swap/swapfile"; size = 16384; } ];`, `boot.resumeDevice = "/dev/mapper/luks-<root>"`, y `boot.kernelParams = [ "resume_offset=<n>" ]` con `n = btrfs inspect-internal map-swapfile -r /swap/swapfile`.
- `services.btrfs.autoScrub` ejecuta scrub mensual; `btrfs filesystem usage /` y `btrfs subvolume list /` para inspección.
- No usar `randomEncryption` en la swap destinada a hibernación.
