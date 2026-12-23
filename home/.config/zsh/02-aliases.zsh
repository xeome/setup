alias wget='wget --hsts-file="$XDG_DATA_HOME/wget-hsts"'
alias fixmouse="su -c 'echo on > /sys/bus/usb/devices/1-2/power/control'"
alias mp3='yt-dlp -x --audio-format mp3'
alias v='neovide --multigrid'
alias gamerun='mesa_glthread=true gamemoderun'
alias yt="yt-dlp --format 'bestvideo[height<=1080]+bestaudio'"
alias vim='nvim'
alias gia='git add .'
alias gica='git commit -a'
alias rsync='rsync -avz --progress --partial --human-readable'
alias tldr='cht.sh'
[[ -t 1 ]] && alias cd='z'  # only in a terminal, so agents get the real cd
alias dctl='uv run --project tools/deployctl -- python -m tools.deployctl'
