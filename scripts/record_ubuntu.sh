#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then
    echo 'usage: sh scripts/record_ubuntu.sh STUDENT_ID' >&2; exit 2
fi
case "$1" in ''|*[!0-9]*) echo 'student ID must contain digits only' >&2; exit 2;; esac
mkdir -p logs
if [ -e "logs/$1.txt" ]; then
    echo "log already exists: logs/$1.txt (preserve or rename it before rerun)" >&2; exit 2
fi
script -e -f -c 'sh scripts/validate_ubuntu.sh' "logs/$1.txt"
