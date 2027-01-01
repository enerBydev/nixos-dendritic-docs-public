# Secretos con sops-nix

## Modelo

- **Herramienta:** `sops-nix` (`inputs.sops-nix.nixosModules.sops`) con `age` (claves X25519 clásicas).
- **Claves por host:** una clave age independiente para `enerbywork`, `enerbyserver`, `enerbyservice`; las claves privadas **nunca** se commitean.
- **Rutas:** `secrets/work/*.yaml`, `secrets/server/*.yaml` y `secrets/service/*.yaml` son rutas previstas en las reglas de `.sops.yaml` (que contiene solo claves públicas y reglas por ruta). Actualmente solo existe `secrets/server/example.yaml`; `secrets/work/` y `secrets/service/` aún no tienen archivos ni `defaultSopsFile` y se poblarán cuando se declaren secretos.
- **Aislamiento:** cada host tiene su propia clave age. `enerbyserver` importa `server-secrets` (módulo sops-nix + clave + secretos); `enerbywork` y `enerbyservice` importan `secrets-sops` (módulo + clave, sin `defaultSopsFile` ni secretos declarados todavía, listos para añadir). La clave de un host no descifra secretos de otro y `enerbypc`/`enerbydev` no importan sops.
- **En el host:** la clave privada se instala en `/var/lib/sops-nix/key.txt` (root, 0600); `sops.age.keyFile` apunta ahí. `sops.age.generateKey = false` para no generar una clave nueva que no descifraría los archivos existentes.
- **Validación:** `sops.validateSopsFiles = true` (por defecto) verifica el archivo cifrado en evaluación.

## Claves actuales (públicas)

| Host | Clave pública age (en `.sops.yaml`) |
|---|---|
| `enerbywork` | `age16ewyneyjclqd4wa9szru9xdl0g7v35dsphqsf8z6gdwte4w903vqxq3r3w` |
| `enerbyserver` | `age1lfwtvvpawvlqx3xww7lj4tdgu477nlr3y7umgzq0luluxck2yy0swnkapm` |
| `enerbyservice` | `age1x5dpmr9k4yn3uckvj7v3nwusu7zet0xvw4c3vw5vpqzc7586cf6spcmlf8` |

Las claves privadas correspondientes viven fuera del repo (resguardo offline del propietario; en cada host se despliega la suya).

## Bootstrap de un host

```bash
# 1. En un equipo seguro: generar clave si no existe (X25519 clásica para compatibilidad)
age-keygen -pq=false -o enerbyserver.age
age-keygen -y enerbyserver.age   # copiar la clave pública a .sops.yaml

# 2. Editar/cifrar secretos (la clave privada queda fuera del repo)
export SOPS_AGE_KEY_FILE=$PWD/enerbyserver.age
sops secrets/server/example.yaml
# o crear uno nuevo:
sops --encrypt --filename-override secrets/server/nuevo.yaml --input-type yaml --output-type yaml secreto.yaml > secrets/server/nuevo.yaml

# 3. En el host, tras instalar NixOS: copiar la clave privada de forma segura
sudo install -d -m 700 /var/lib/sops-nix
sudo install -m 600 enerbyserver.age /var/lib/sops-nix/key.txt

# 4. Declarar el secreto en el aspecto del host
#    sops.secrets."server/nuevo" = { key = "nuevo"; owner = "..."; mode = "0400"; };
#    y usarlo en /run/secrets/server/nuevo (o $__file{/run/secrets/server/nuevo} en Grafana)
```

## Secretos configurados actualmente

| Archivo | Clave(s) | Estado / uso |
|---|---|---|
| `secrets/server/example.yaml` | `grafana-admin`, `grafana-secret-key`, `forgejo-runner-token`, `harmonia-cache-key` | Grafana admin y `secret_key` son **aleatorios reales** (cifrados; se leen con `$__file{}`); la clave de firma Harmonia es real; `forgejo-runner-token` es un **placeholder** que se sustituye al registrar el runner en Forgejo |

- **`enerbywork`** y **`enerbyservice`**: importan el módulo `secrets-sops` con su clave age propia en `/var/lib/sops-nix/key.txt`, pero todavía no tienen secretos declarados; se añaden con `sops secrets/<host>/<archivo>.yaml` y `sops.secrets."<host>/<clave>"` cuando se necesiten.
- **Permisos en `enerbyserver`**: Grafana lee directamente sus dos archivos (`grafana:grafana 0400`, `$__file{}`); Harmonia y `forgejo-runner` son `DynamicUser` y reciben sus secretos `root:root 0400` por `LoadCredential` de systemd (`sign-key-0` y `server__connections__default__token_url`). No cambiar esos root-only a owner del usuario dinámico; `scripts/ci/check-secret-consumers.sh` valida esta coherencia en CI.
- La clave de firma de Harmonia (`server/harmonia-cache-key`) se genera con `nix key generate-secret --key-name enerbyserver-cache-1`; su pública es `enerbyserver-cache-1:1HDsHk8Y90C3vDP4YAkyjM1G4XnRlFPiVXkC9TY798Y=`. La privada está cifrada en `secrets/server/example.yaml` y en el resguardo offline del propietario.
- El único valor no definitivo es `forgejo-runner-token` (no se puede obtener hasta crear el runner en Forgejo); el servicio `forgejo-runner` no conectará hasta sustituirlo.

## Reglas de seguridad

1. Nunca commitear: claves privadas `AGE-SECRET-KEY-*`, `*.dec.yaml`, tokens, contraseñas en claro.
2. `gitleaks` corre en `./scripts/ci/check.sh` y en CI; revisar antes de cada push.
3. Rotar un secreto: `sops secrets/<host>/archivo.yaml`, actualizar valor, commit; para compromiso, rotar también la clave age y re-cifrar.
4. No usar el mismo secreto en hosts distintos si el aislamiento es requisito.
5. El repo es público: los archivos cifrados pueden serlo; las claves privadas no.
6. Los UUID reales de hardware/LUKS (formato `8-4-4-4-12`) no se publican en la documentación; usar placeholders como `/dev/mapper/luks-<uuid-swap>`.

## Nota sobre el UUID LUKS histórico

El UUID real de la swap LUKS local estuvo publicado en versiones anteriores de esta documentación pública y sigue presente en el historial público de git. **No es una clave de descifrado**: conocerlo no permite descifrar el volumen LUKS ni acceder a los datos. La rotación del UUID (o la reescritura del historial público) queda como decisión operativa pendiente del propietario. El superproyecto incluye `scripts/ci/check-no-hardware-uuids.sh`, conectado a `scripts/ci/check.sh`, para impedir nuevas apariciones en `README.md` y `docs/public/**`; el guard escanea el árbol de trabajo, no el historial.
