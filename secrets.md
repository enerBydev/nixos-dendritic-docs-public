# Secretos con sops-nix

## Modelo

- **Herramienta:** `sops-nix` (`inputs.sops-nix.nixosModules.sops`) con `age` (claves X25519 clásicas).
- **Claves por host:** una clave age independiente para `enerbywork`, `enerbyserver`, `enerbyservice`; las claves privadas **nunca** se commitean.
- **Rutas:** `secrets/work/*.yaml`, `secrets/server/*.yaml`, `secrets/service/*.yaml`; `.sops.yaml` contiene solo claves públicas y reglas por ruta.
- **Aislamiento:** `enerbywork` sólo importa `secrets-sops` + `work-secrets`; su clave no descifra secretos de server/service y viceversa. Los otros hosts no importan sops.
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

## Secretos de ejemplo actuales

Todos los archivos están cifrados; los valores son **dummies** que deben rotarse:

| Archivo | Clave(s) | Uso |
|---|---|---|
| `secrets/work/example.yaml` | `example` | Validar `sops-nix` en `enerbywork` (`/run/secrets/work/example`) |
| `secrets/server/example.yaml` | `grafana-admin`, `grafana-secret-key`, `forgejo-runner-token`, `harmonia-cache-key` | Grafana `$__file{}`, token de `forgejo-runner`, clave de firma Harmonia `energyserver-cache-1` |
| `secrets/service/example.yaml` | `example` | Validar `sops-nix` en `enerbyservice` |

> La clave de firma de Harmonia (`server/harmonia-cache-key`) se genera con `nix key generate-secret --key-name enerbyserver-cache-1`; su pública es `energyserver-cache-1:xqm5V5fes98Mypw/x9NEcZDWs1NWbY+ZeqIx2oZtF1s=`. La privada está cifrada en `secrets/server/example.yaml` y también en el resguardo offline del propietario.

## Reglas de seguridad

1. Nunca commitear: claves privadas `AGE-SECRET-KEY-*`, `*.dec.yaml`, tokens, contraseñas en claro.
2. `gitleaks` corre en `./scripts/ci/check.sh` y en CI; revisar antes de cada push.
3. Rotar un secreto: `sops secrets/<host>/archivo.yaml`, actualizar valor, commit; para compromiso, rotar también la clave age y re-cifrar.
4. No usar el mismo secreto en hosts distintos si el aislamiento es requisito.
5. El repo es público: los archivos cifrados pueden serlo; las claves privadas no.
