# Almacenamiento Btrfs, swap y hibernación

## Matriz por host

| Host | Sistema de archivos root | Swap | Hibernación | Aspectos |
|---|---|---|---|---|
| `enerbypc` | Btrfs (subvolúmenes `@`, `@home`, `@nix`) | Partición LUKS (o swapfile Btrfs) | Sí (`boot.resumeDevice`) | `filesystem-btrfs`, `power-hibernation` |
| `enerbydev` | Btrfs (subvolúmenes) | Partición LUKS (o swapfile Btrfs) | Sí (`boot.resumeDevice`) | `filesystem-btrfs`, `power-hibernation` |
| `enerbywork` | Btrfs (subvolúmenes) | Partición LUKS (o swapfile Btrfs) | Sí (`boot.resumeDevice`) | `filesystem-btrfs`, `power-hibernation` |
| `enerbyserver` | Btrfs (subvolúmenes) | Partición LUKS (o swapfile Btrfs) | Configurada pero opcional | `filesystem-btrfs`, `power-hibernation` |
| `enerbyservice` | ext4 (plantilla VPS) | — | No por defecto (VPS edge) | — |

- Las plantillas públicas de `modules/_hardware/*.nix` usan dispositivos placeholder (`/dev/mapper/luks-root`, `/dev/mapper/luks-swap`) y no contienen UUIDs reales. Al provisionar, se reemplazan por la salida de `nixos-generate-config --root /mnt` (o `--show-hardware-config`), pero **hay que fusionar, no copiar sin revisar**: el generador emite `boot.initrd.luks.devices` para los filesystems sobre LUKS, mientras que **no genera `boot.resumeDevice`** ni detecta la swap LUKS para reanudar. Conserva/añade `boot.initrd.luks.devices`, fusiona `swapDevices` y fija `boot.resumeDevice` y los mappers reales explícitamente; el procedimiento y el bloque de ejemplo están en el [runbook de provisión](operations.md#fusionar-luks-swap-y-bootresumedevice-al-provisionar). La instalación de un host nuevo se hace con `nixos-install --flake /mnt/etc/nixos#<host>` tras fusionar e instalar el hardware local con `scripts/use-local-hardware.sh`; `nixos-rebuild switch` solo actualiza un host ya instalado.
- Mientras una plantilla conserve los placeholders `/dev/mapper/luks-root`/`/dev/mapper/luks-swap` o `boot.initrd.luks.devices` vacío apuntando a un mapper LUKS, `power-hibernation` emite `warnings` de evaluación no bloqueantes recordando sustituirlos y fusionar el initrd; desaparecen con los mappers y dispositivos reales.
- Los datos concretos de hardware de cada máquina (UUIDs de mapper, tamaños de swap/RAM, rutas de keyfile) se mantienen fuera de la documentación pública: el checkout local de `enerbydev` usa `modules/_hardware/enerbydev.nix` con `git update-index --skip-worktree`, y los detalles reales viven en `docs/internal`. En público, `boot.resumeDevice` se documenta con el placeholder `/dev/mapper/luks-<uuid-swap>`.
- `enerbyservice` es un VPS edge público: la plantilla usa ext4 sin swap/hibernación porque los proveedores no suelen soportar S4 y un servicio expuesto no debe hibernar. Si el proveedor lo permite, se puede adaptar su `_hardware/enerbyservice.nix` e importar los aspectos.

## Aspectos

### `filesystem-btrfs.nix`

```nix
services.btrfs.autoScrub = {
  enable = true;
  interval = "monthly";
};
```

El módulo de NixOS añade `btrfs-progs` y los módulos necesarios en initrd; `autoScrub` programa `btrfs-scrub@<mount>.service` para cada sistema Btrfs montado (deduplicado por dispositivo). `btrfs scrub` verifica integridad leyendo datos y metadatos; no repara por sí solo (para RAID con redundancia, `btrfs scrub` repara desde la copia buena).

### `power-hibernation.nix`

- Comprueba en evaluación que `boot.resumeDevice != ""`; si falta, el eval falla con un mensaje indicando que se configure en `modules/_hardware/<host>.nix`. Si `boot.resumeDevice` conserva el placeholder `/dev/mapper/luks-swap` o `boot.initrd.luks.devices` está vacío con un mapper LUKS, emite `warnings` no bloqueantes (las plantillas públicas siguen evaluando; al provisionar deben desaparecer con los mappers reales).
- **NixOS 26.11**: el initrd scripted fue eliminado y `boot.initrd.systemd.enable` ya no existe; el initrd systemd es obligatorio. NixOS añade automáticamente `resume=${boot.resumeDevice}` a `boot.kernelParams` (en `nixos/modules/system/boot/systemd/initrd.nix`), por lo que no hay que escribir `resume=` manualmente.
- No se debe usar `randomEncryption` en la swap si se quiere hibernar: la clave aleatoria cambia en cada arranque y la imagen no se podría reanudar.

## Swap en partición LUKS (recomendado)

Ejemplo genérico (sustituir `<uuid-swap>` por el mapper LUKS real del host, nunca publicarlo):

```nix
swapDevices = [
  { device = "/dev/mapper/luks-<uuid-swap>"; }
];

boot.resumeDevice = "/dev/mapper/luks-<uuid-swap>";
```

- El dispositivo debe ser el mapper LUKS que usa el sistema (coincide con `/etc/fstab` y con `swapon -s`; `swapon --show` muestra el dispositivo de bloque subyacente, del que el mapper es symlink). En initrd, NixOS desbloquea el LUKS con el keyfile configurado (`boot.initrd.luks.devices.<nombre>.keyFile`) antes de reanudar, por lo que debes definir también las entradas reales de `boot.initrd.luks.devices` (`device = "/dev/disk/by-uuid/<uuid-swap>"`, `keyFile = ...`) al provisionar; `nixos-generate-config` no las detecta para la swap LUKS ni genera `boot.resumeDevice` (ver [runbook de provisión](operations.md#fusionar-luks-swap-y-bootresumedevice-al-provisionar)).
- La swap cifrada con LUKS protege la imagen de hibernación en disco.
- Tamaño recomendado: al menos la RAM instalada (la imagen se comprime, pero conviene margen).
- Verificar tras reiniciar en el host instalado (si se usó `nixos-install`) o tras el `switch` de un host existente:

```bash
swapon --show
cat /proc/cmdline | tr ' ' '\n' | grep '^resume='
sudo systemctl hibernate
```

## Swapfile en Btrfs

NixOS crea el swapfile automáticamente con `btrfs filesystem mkswapfile` (`nixos/modules/config/swap.nix`):

```nix
swapDevices = [
  {
    device = "/swap/swapfile";
    size = 16384; # MiB (ejemplo; ajustar a >= RAM)
  }
];

boot.resumeDevice = "/dev/mapper/luks-<root>"; # dispositivo que contiene el swapfile
boot.kernelParams = [ "resume_offset=<n>" ];
```

Calcular `<n>` en el host, con el swapfile ya montado/creado:

```bash
sudo btrfs inspect-internal map-swapfile -r /swap/swapfile
```

En una instalación nueva desde la ISO el swapfile aún no existe antes de `nixos-install`: créalo en el sistema montado en `/mnt` (`sudo mkdir -p /mnt/swap && sudo btrfs filesystem mkswapfile --size 16G /mnt/swap/swapfile`), calcula el offset con `sudo btrfs inspect-internal map-swapfile -r /mnt/swap/swapfile` e incluye `resume_offset` en `boot.kernelParams` antes de instalar; NixOS reutiliza el archivo tras el primer arranque. En un host ya instalado donde falte el swapfile, deja que NixOS lo cree con el `size` indicado, calcula el offset con el sistema arrancado y añade `resume_offset` en el siguiente `switch`.

Ese valor ya está en las unidades que espera `/sys/power/resume_offset` (depende del tamaño de página del sistema), por lo que se usa tal cual en `resume_offset=`. El `boot.resumeDevice` es el dispositivo Btrfs que contiene el archivo, no el archivo. Si el sistema Btrfs está dentro de LUKS, la imagen queda cifrada; si no, queda en claro en disco.

## Verificación y solución de problemas

1. `nix eval --json .#nixosConfigurations.<host>.config --apply 'c: { resume = c.boot.resumeDevice; params = builtins.filter (p: builtins.match "resume.*" p != null) c.boot.kernelParams; swap = map (s: s.device) c.swapDevices; }'`
2. `nixos-rebuild build --flake .#<host>` y `switch`; reiniciar si se cambió `boot.resumeDevice`/kernel params (el `resume=` entra en el próximo arranque).
3. `swapon --show` confirma que la swap está activa y su tamaño.
4. `cat /proc/cmdline` debe contener `resume=<mapper>` (y `resume_offset=<n>` si es swapfile).
5. `sudo systemctl hibernate` prueba la hibernación; al encender, el sistema debe reanudar en la misma sesión. Si arranca de cero, revisar que `resume` y `resume_offset` sean correctos y que el initrd pueda desbloquear el LUKS.
6. `systemd-analyze` o `journalctl -b -u systemd-hibernate-resume` ayudan a diagnosticar. No probar hibernación por primera vez en una máquina remota sin acceso de recuperación.

> **Límite de validación actual:** la configuración de hibernación se ha validado por evaluación (`drvPath`, `boot.resumeDevice`, `resume=` en kernelParams, swap LUKS); no se ha ejecutado `systemctl hibernate` ni `switch` en vivo en esta sesión. Probar en una ventana de mantenimiento y con acceso de recuperación.
