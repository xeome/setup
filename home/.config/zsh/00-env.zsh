export XDG_DATA_HOME="$HOME/.local/share"
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_STATE_HOME="$HOME/.local/state"
export XDG_CACHE_HOME="$HOME/.cache"

export VISUAL="nvim"
export EDITOR="nvim"
export PAGER="most"
export LC_ALL="en_US.UTF-8"
export LANG="en_US.UTF-8"
export LANGUAGE="en_US.UTF-8"
export SSH_AUTH_SOCK="/run/user/$UID/rbw/ssh-agent-socket"
export SOPS_AGE_KEY_CMD="rbw get age-key"

# sshd drops the COLORTERM that Ghostty's ssh-env sends, so Claude Code over SSH fell back to 256 colours.
[[ -n $SSH_CONNECTION && -z $COLORTERM ]] && export COLORTERM=truecolor

export PARALLEL_HOME="$XDG_CONFIG_HOME/parallel"
export LESSHISTFILE="$XDG_CACHE_HOME/less/history"
export GHCUP_USE_XDG_DIRS="true"
export CARGO_HOME="$XDG_DATA_HOME/cargo"
export CMAKE_CXX_COMPILER_LAUNCHER="ccache"

typeset -U path PATH
path=(
    "$HOME/.local/bin"
    "$HOME/.local/bin/zig"
    "$HOME/.npm-global/bin"
    "$HOME/.cache/.bun/bin"
    "${path[@]}"
)

# mise activates go only after this file, so `go env GOPATH` fails here.
path+=("$HOME/go/bin")
[[ -d "$HOME/.local/share/junest/bin" ]] && path+=("$HOME/.local/share/junest/bin")

export XDG_DATA_DIRS="/var/home/$USER/.local/share/flatpak/exports/share:/home/$USER/.local/share/flatpak/exports/share:/var/lib/flatpak/exports/share:/usr/local/share:/usr/share:/home/$USER/.local/share"
