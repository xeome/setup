#!/bin/bash
# The account's full name (passwd GECOS) for the lock screen, else $USER.
# --initial prints only its first letter, upper case.

name=$(getent passwd "$USER" | cut -d: -f5 | cut -d, -f1)
name=${name:-$USER}
if [ "$1" = --initial ]; then echo "${name:0:1}" | tr '[:lower:]' '[:upper:]'; else echo "$name"; fi
