#!/usr/bin/env bash
# Guarda los archivos del frente W sin perder señales.
# 3-dic 17:30 UTC: el escaneo ligero chocó con la corrida del frente W al subir (conflicto en frente_w.tsv),
# el paso terminó "bien" sin subir nada y se perdieron QUANTUM y 抄底. Ahora:
#  - si el rebase choca, toma lo que ya está en main, repone los archivos propios del workflow
#    (argumentos, p. ej. datos/universo_ligero.tsv) y recalcula el frente (las señales de main se conservan
#    porque frente_w.py solo agrega);
#  - si después de 8 intentos no sube, el paso FALLA (se ve en rojo en Actions).
# Uso: bash scripts/guardar_frente.sh "mensaje" [archivos propios...]
set -u
MSG="$1"; shift
PROPIOS="$*"
F="datos/frente_w.tsv datos/frente_w_evaluados.tsv datos/frente_w_resumen.txt datos/frente_w_registro.tsv datos/frente_w_registro_resumen.txt"
# 1-ene-2027: el registro de aprendizaje W (frente_w_registro.py) solo se corrió a mano el 10-dic y nadie lo llamaba desde entonces.
# Ahora se recalcula en cada guardado del frente W (cada hora en escaneo_ligero y frente_w); solo lee, no cambia regla ni modelo.
registro() { timeout 600 python3 scripts/frente_w_registro.py > /dev/null || echo "::warning::frente_w_registro.py falló"; }
git config user.name "desk-bot"
git config user.email "desk-bot@users.noreply.github.com"
tmp=$(mktemp -d)
for f in $PROPIOS; do [ -e "$f" ] && cp -r --parents "$f" "$tmp"/; done
registro
git add $F $PROPIOS 2>/dev/null || true
git commit -qm "$MSG" || { echo "sin cambios"; exit 0; }
for i in 1 2 3 4 5 6 7 8; do
  git push -q && { echo "guardado (intento $i)"; exit 0; }
  git fetch -q origin main
  if git rebase -q origin/main; then
    continue
  fi
  echo "conflicto al subir: recalculo el frente sobre main (intento $i)"
  git rebase --abort
  git reset -q --hard origin/main
  [ -d "$tmp/datos" ] && cp -r "$tmp"/datos/. datos/
  python3 scripts/frente_w.py > /dev/null || echo "::warning::frente_w.py falló al recalcular"
  rm -f datos/frente_w_avisos.md   # los avisos ya se publicaron en el paso anterior
  registro
  git add $F $PROPIOS 2>/dev/null || true
  git commit -qm "$MSG (recalculado tras conflicto)" || true
  sleep $((RANDOM % 20 + 5))
done
echo "::error::no se pudo guardar el frente W tras 8 intentos"
exit 1
