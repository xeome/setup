#!/bin/bash
# Network and battery glyphs for the lock screen's top right (hyprlock.conf).

bat=/sys/class/power_supply/BAT0
out=()

pgrep -x create_ap >/dev/null && out+=("󱜠")
for i in /sys/class/net/*; do
	[ "$(<"$i/operstate")" = up ] || continue
	if [ -d "$i/wireless" ]; then out+=("󰖩"); else out+=("󰈀"); fi
	break
done

# Machines without a battery show only the network.
if [ -r "$bat/capacity" ]; then
	percentage=$(<"$bat/capacity")
	icons=("󰂃" "󰁺" "󰁻" "󰁼" "󰁽" "󰁾" "󰁿" "󰂀" "󰂁" "󰁹")
	index=$((percentage / 10))
	[ "$index" -gt 9 ] && index=9
	icon=${icons[index]}
	[ "$(<"$bat/status")" = "Charging" ] && icon="󰂄"
	out+=("$icon $percentage%")
fi

echo "${out[*]}"
