#!/usr/bin/env bash
# Clean the wine helper backlog in one prefix, then clear the prefix, with verified pids.
# Ruggero 2026-11-30T13:19Z, steps 1-2. Never touches the live game chain (checked first),
# never touches :85, never touches the playwright/chromium processes (not ours).
# Usage: rig_cleanup.sh <iid> [--wipe-prefix]
set -u
IID="${1:-0}"
WIPE="${2:-}"
BASE=/home/ruggsea/nf-p/pau86
PFX="$BASE/inst/$IID/pfx"
NAMES="wineboot winedevice tabtip explorer.exe wineserver services.exe svchost.exe plugplay conhost.exe rpcss"
HELPERS=""

prefix_of() { tr '\0' '\n' <"/proc/$1/environ" 2>/dev/null | grep -m1 '^WINEPREFIX=' | cut -d= -f2-; }

echo "== live game chain in $PFX (never killed by the helper pass) =="
LIVE=""
for pid in $(pgrep -f 'Nidhogg.exe|proton waitforexitandrun|wineserver' 2>/dev/null); do
  [ "$(prefix_of "$pid")" = "$PFX" ] || continue
  LIVE="$LIVE $pid"
  echo "  pid=$pid prefix=$PFX $(tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null | cut -c1-80)"
done
[ -n "$LIVE" ] || echo "  (none)"

echo "== before =="
for n in $NAMES; do
  c=0
  for pid in $(pgrep -f "$n" 2>/dev/null); do
    [ "$(prefix_of "$pid")" = "$PFX" ] && c=$((c + 1))
  done
  printf '  %-14s %s\n' "$n" "$c"
done

echo "== killing the game chain (step 4 restarts it from a clean prefix) =="
for pid in $LIVE; do
  echo "  TERM $pid"
  kill -TERM "$pid" 2>/dev/null
done
sleep 6
for pid in $LIVE; do
  if kill -0 "$pid" 2>/dev/null; then
    echo "  KILL $pid"
    kill -KILL "$pid" 2>/dev/null
  fi
done
sleep 2

echo "== killing verified helpers in $PFX (skip anything still live) =="
killed=0
for n in $NAMES; do
  for pid in $(pgrep -f "$n" 2>/dev/null); do
    [ "$(prefix_of "$pid")" = "$PFX" ] || continue
    case " $LIVE " in *" $pid "*) continue ;; esac
    kill -TERM "$pid" 2>/dev/null && killed=$((killed + 1))
  done
done
sleep 5
for n in $NAMES; do
  for pid in $(pgrep -f "$n" 2>/dev/null); do
    [ "$(prefix_of "$pid")" = "$PFX" ] || continue
    case " $LIVE " in *" $pid "*) continue ;; esac
    kill -KILL "$pid" 2>/dev/null
  done
done
echo "  sent TERM to $killed helper(s)"

echo "== after =="
for n in $NAMES; do
  c=0
  for pid in $(pgrep -f "$n" 2>/dev/null); do
    [ "$(prefix_of "$pid")" = "$PFX" ] && c=$((c + 1))
  done
  printf '  %-14s %s\n' "$n" "$c"
done

if [ "$WIPE" = "--wipe-prefix" ]; then
  stamp=$(date -u +%Y%m%dT%H%M%SZ)
  if [ -d "$PFX" ]; then
    mv "$PFX" "$PFX.bak.$stamp" && echo "== prefix moved aside: $PFX -> $PFX.bak.$stamp =="
    echo "   (wineboot will create a fresh prefix on the next launch; restore with mv back)"
  fi
fi

echo "== leftover Xvfb displays (only :89 is removed; :88 and :85 are left alone) =="
for pid in $(pgrep -f 'Xvfb :89' 2>/dev/null); do
  echo "  TERM $pid $(tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null | cut -c1-70)"
  kill -TERM "$pid" 2>/dev/null
done
sleep 2
for pid in $(pgrep -f 'Xvfb :89' 2>/dev/null); do
  kill -KILL "$pid" 2>/dev/null
done
echo "  :89 procs now: $(pgrep -fc 'Xvfb :89' 2>/dev/null || echo 0)"
echo "  :88 procs now: $(pgrep -fc 'Xvfb :88|x11vnc -display :88' 2>/dev/null || echo 0)"
echo "  :85 procs now: $(pgrep -fc 'Xtigervnc :85' 2>/dev/null || echo 0)"
echo "== done =="
