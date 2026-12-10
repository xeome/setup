#!/bin/bash
# Now-playing for the lock screen's bottom left (hyprlock.conf).
#   --arturl   path of the current art, also linked as current.png; remote art
#              is cached in ~/.cache/playerctlock-art under a hash of its URL
#              (never cleaned up). With nothing playing it is a transparent
#              pixel, because hyprlock keeps the last image when the path stops
#              resolving.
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
	current="$cache_dir/current.png"
	[ -f "$none" ] || echo 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==' | base64 -d >"$none"
	url=$(metadata mpris:artUrl)
	if [ -z "$url" ]; then
		art_path=$none
	elif [[ $url == file://* ]]; then
		art_path=${url#file://}
	else
		cache_file="$cache_dir/$(echo -n "$url" | sha1sum | awk '{print $1}')"
		if [ -f "$cache_file" ]; then
			art_path=$cache_file
		else
			# Fetched in the background, so the lock never waits on the network; a
			# later refresh finds it. The .part file keeps one download per cover
			# and hides a half-written one.
			if [ ! -e "$cache_file.part" ]; then
				(curl --silent --fail --max-time 10 --output "$cache_file.part" "$url" &&
					mv "$cache_file.part" "$cache_file" || rm -f "$cache_file.part") >/dev/null 2>&1 &
			fi
			art_path=$(readlink "$current")
			art_path=${art_path:-$none}
		fi
	fi
	# hyprlock opens current.png on its first frame, so the last cover shows at once.
	[ "$(readlink "$current")" = "$art_path" ] || ln -sfn "$art_path" "$current"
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
