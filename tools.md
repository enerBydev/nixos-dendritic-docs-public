# Herramientas CLI, agentes IA y bienvenida SSH

## Matriz común (los 5 hosts, usuario `enerby`)

Se importan desde `user-enerby` (NixOS) → Home Manager:

```nix
users.${userName}.imports = with home; [ user-base zsh cli-core ai-agents ];
```

| Herramienta | Implementación HM / paquete | Versión nixpkgs 26.11 | Integración zsh | Licencia |
|---|---|---|---|---|
| zsh | `programs.zsh.enable` (NixOS con `enableGlobalCompInit = false` + HM con `enableCompletion = true`), autosuggestions, syntax-highlighting, historial 100k | — | shell principal | MIT |
| starship | `programs.starship.enable` | 1.28.1 | `enableZshIntegration` | ISC |
| zoxide | `programs.zoxide.enable` | 0.10.0 | `enableZshIntegration` | MIT |
| fzf | `programs.fzf.enable` + `historyWidget.command = ""` para no chocar con Atuin en Ctrl-R | 0.75.0 | `enableZshIntegration` | MIT |
| broot | `programs.broot.enable` | 1.61.0 | `enableZshIntegration` | MIT |
| atuin | `programs.atuin.enable` | 18.26.0 | `enableZshIntegration` | MIT |
| yazi | `programs.yazi.enable` | 26.9.1 | `enableZshIntegration` | MIT |
| carapace | `programs.carapace.enable` | 1.8.2 | `enableZshIntegration` | MIT |
| direnv + nix-direnv | `programs.direnv { enable = true; nix-direnv.enable = true; }` | 2.38.2 / 3.2.0 | `enableZshIntegration` | MIT |
| opencode | `home.packages = [ pkgs.opencode ]` | 2.3.0 | CLI | MIT |
| claude-code | `programs.claude-code.enable` (paquete `pkgs.claude-code`) | 2.1.331 | CLI | **unfree** |
| git | `programs.git.enable` + `settings` (`user.name = "Rene Mendoza"`, `user.email = "admin@enerby.dev"`, `init.defaultBranch = "main"`) | 2.56.1 | — | GPL-2.0 |

> `claude-code` es unfree; por eso `nixpkgs.config.allowUnfree = true` está en `base.nix` (afecta a todos los hosts). Las herramientas CLI/IA no son GUI y sí se instalan en `enerbyserver` y `enerbyservice`. `programs.claude-code.enable` permite que la integración de worktrunk en `enerbydev` declare hooks y skills en `~/.claude/settings.json`.

**Compinit único en zsh:** NixOS mantiene `programs.zsh.enable = true` pero fija `programs.zsh.enableGlobalCompInit = false`, de modo que `/etc/zshrc` no ejecuta `compinit`; Home Manager usa `programs.zsh.enableCompletion = true` y su `.zshrc` ejecuta `autoload -U compinit && compinit` una sola vez, conservando el `fpath` de perfiles Nix (`fpath+=...`) y la integración `programs.carapace.enableZshIntegration = true`. `scripts/ci/check-zsh-compinit.sh` (sección 27 de `scripts/ci/check.sh`) valida en los 5 hosts las opciones, los textos generados (`0` invocaciones en `/etc/zshrc`, exactamente `1` en `.zshrc` HM, referencias a `fpath`/carapace) y `zsh -n`; no mide tiempos de arranque.

## Git, GitHub y worktrunk (específicos de `enerbydev`)

`modules/aspects/home/dev-cli.nix` añade a `enerbydev`:

| Herramienta | Implementación HM | Versión nixpkgs 26.11 | Configuración |
|---|---|---|---|
| GitHub CLI (`gh`) | `programs.gh.enable = true` | 2.108.0 | `git_protocol = "ssh"`, credential helper de Git para `github.com`/`gist.github.com`; la autenticación se hace una vez con `gh auth login` y queda fuera del repo |
| worktrunk (`wt`) | `programs.worktrunk.enable = true`, `enableZshIntegration = true` | 0.83.0 | `~/.config/worktrunk/config.toml` con `skip-shell-integration-prompt = true`; integración Claude Code (`claudeCodeIntegration.enable = true`): hooks `WorktreeCreate`/`WorktreeRemove`, seguimiento de actividad 🤖/💬, statusline y skill `/wt-switch-create`; `configurationSkill` desactivada porque HM gestiona `config.toml` |

- `git` se configura de forma reproducible en `user-base.nix` para los cinco hosts (`~/.config/git/config`); el repositorio `/etc/nixos` conserva además su configuración local en `.git/config` (`user.name`, `user.email`, `commit.gpgsign=false` y remotos/submódulos locales), que tiene prioridad para ese repo.
- `wt` requiere `git` y funciona con worktrees; para GitHub usa `gh` (autenticado aparte). `wt config show` muestra la configuración y el estado (incluida la sección `SHELL INTEGRATION`); el plugin de OpenCode de worktrunk es opcional y se instala con `wt config plugins opencode install` (no lo gestiona Home Manager en esta versión).
- No se instala `worktrunk` en `enerbypc`, `enerbywork`, `enerbyserver` ni `enerbyservice`: el perfil de desarrollo con `git`/`gh`/`github` es `enerbydev`.

## GeForceNOW en `enerbypc`

NVIDIA distribuye el cliente oficial de GeForce NOW para Linux como Flatpak desde su propio repositorio; **no hay paquete nixpkgs** del cliente nativo. El aspecto `gaming-geforcenow.nix` importa `inputs.nix-flatpak.nixosModules.nix-flatpak` y declara:

```nix
services.flatpak = {
  enable = true;
  remotes = [
    { name = "flathub"; location = "https://dl.flathub.org/repo/flathub.flatpakrepo"; }
    { name = "GeForceNOW"; location = "https://international.download.nvidia.com/GFNLinux/flatpak/geforcenow.flatpakrepo"; }
  ];
  packages = [ { appId = "com.nvidia.geforcenow"; origin = "GeForceNOW"; } ];
  update.auto = { enable = true; onCalendar = "weekly"; };
};
```

El servicio `flatpak-managed-install` instala remotos y apps en activación; `flatpak-managed-install-timer` actualiza semanalmente. La app se lanza con `flatpak run com.nvidia.geforcenow` o desde COSMIC.

## Herramientas GUI (sólo hosts COSMIC)

| Herramienta | Paquete nixpkgs 26.11 | Implementación | Hosts | Licencia |
|---|---|---|---|---|
| Sublime Text 4 | `pkgs.sublime4` (`sublimetext4-4215`) | HM `gui-apps` | `enerbypc`, `enerbydev`, `enerbywork` | **unfree** |
| Obsidian | `pkgs.obsidian` (`1.15.1`) | HM `gui-apps` | `enerbypc`, `enerbydev`, `enerbywork` | **unfree** |

**Decisión (`classify` Call A, 0.81 vs 0.07):** el usuario dijo "todos absolutamente todos", pero `enerbyserver` y `enerbyservice` son headless. Se cumple con CLI/IA/zsh en los cinco y Sublime/Obsidian en los tres desktops. Si se quisiera el literal, bastaría añadir `gui-apps` a los imports HM de server/service, con el coste de cierre/superficie correspondiente.

**Perfil GUI de `enerbywork` (issue #25, F-13):** `enerbywork` mantiene `gui-apps` (Sublime Text 4 + Obsidian, unfree) además de `work-apps` (LibreOffice + KeePassXC). El trade-off frente a un perfil estrictamente ofimático es un closure mayor, más superficie de ataque y más carga de actualizaciones; la decisión se mantiene alineada con el requisito de GUI de escritorio en los 3 hosts COSMIC (`enerbypc`, `enerbydev`, `enerbywork`). Si el requisito cambiara a sólo ofimática estricta, bastaría retirar `gui-apps` de los imports HM de `enerbywork` sin tocar `work-apps`.

## Bienvenida SSH dinámica

Implementación en `modules/_lib/mk-ssh-welcome.nix` + `modules/aspects/home/zsh.nix`:

1. Cada host añade a `environment.systemPackages` un paquete `ssh-welcome` generado con sus metadatos: `hostName`, `profile`, `role`, `network`, `greeting`.
2. `zsh.initContent` (Home Manager, `lib.mkAfter`) ejecuta:
   ```zsh
   if [[ -n "${SSH_CONNECTION:-}" && -z "${SSH_WELCOME_SHOWN:-}" ]] && (( $+commands[ssh-welcome] )); then
     export SSH_WELCOME_SHOWN=1
     ssh-welcome
   fi
   ```
3. El script muestra usuario, host, perfil, rol, red, IP de origen, hora, uptime y carga. No se muestra en terminales locales ni se repite en subshells; para repetirla: `ssh-welcome`.
4. Alternativas descartadas: `/etc/issue.net`/Banner (global, no por usuario), `pam_exec` (más privilegiado) y `~/.ssh/rc` (más frágil). `classify`: `zsh_script_pkg` 0.97.

Ejemplo de salida (prueba local):

```text
  Usuario:  enerby
  Host:     enerbydev (Dev Lab / Daily Hybrid)
  Rol:      I+D, diseño, programación, arquitectura e ingeniería IT
  Red:      LAN / VPN Tailscale
  Origen:   203.0.113.10
  Hora:     2026-12-30 03:58:50 CST
  Uptime:   ...
  Carga:    0.40 1.07 1.45
```

## nix-super-skill

La skill `nix-super-skill` (MIT, <https://github.com/enerBydev/nix-super-skill>) está vendoreada en `.opencode/skills/nix-super-skill/` y `.opencode/skill/nix-super-skill/` para que los agentes OpenCode la descubran al abrir el repo. Su `SKILL.md` obliga a usar herramientas Nix antes que la CLI cuando estén disponibles; en entornos sin MCP `nix.*` se usa la CLI para la operación concreta.

Para instalar la skill/MCP en un usuario (fuera de NixOS, o desde Home Manager):

```bash
nix shell nixpkgs#nodejs_24 -c npx -y nix-super-skill install --host opencode --project
```
