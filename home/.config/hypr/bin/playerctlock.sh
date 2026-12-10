#!/bin/bash
# Now-playing for the lock screen's bottom left (hyprlock.conf).
#   --arturl   path of the current art; remote art is cached in
#              ~/.cache/playerctlock-art under a hash of its URL (never cleaned
#              up). With nothing playing it is a transparent pixel, because
#              hyprlock keeps the last image when the path stops resolving.
#   --text DIM "title · player" as Pango markup, the player part in colour DIM;
#              empty with nothing playing.

cache_dir="$HOME/.cache/playerctlock-art"

metadata() {
	playerctl metadata --format "{{ $1 }}" 2>/dev/null
}

escape() {
	local s=${1//&/&amp;}
	s=${s//</&lt;}
	echo "${s//>/&gt;}"
}

case "$1" in
--arturl)
	mkdir -p "$cache_dir"
	none="$cache_dir/none.png"
	[ -f "$none" ] || echo 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==' | base64 -d >"$none"
	url=$(metadata mpris:artUrl)
	art_path=$none
	if [[ $url == file://* ]]; then
		art_path=${url#file://}
	elif [ -n "$url" ]; then
		cache_file="$cache_dir/$(echo -n "$url" | sha1sum | awk '{print $1}')"
		[ -f "$cache_file" ] || curl --silent --max-time 4 --output "$cache_file" "$url"
		[ -f "$cache_file" ] && art_path=$cache_file
	fi
	echo "$art_path"
	;;
--text)
	title=$(metadata xesam:title)
	[ -n "$title" ] || exit 0
	player=$(metadata playerName)
	echo "<span weight=\"500\">$(escape "${title:0:28}")</span><span foreground=\"$2\"> · $(escape "$player")</span>"
	;;
*)
	echo "Usage: $0 --arturl | --text DIM"
	exit 1
	;;
esac
