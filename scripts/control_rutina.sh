#!/usr/bin/env bash
# Lo corre .github/workflows/control_rutina.yml. Ver cabecera de ese archivo.
set -u
git config user.name "desk-bot"; git config user.email "desk-bot@users.noreply.github.com"
toca_phva() {
  [ "$FORZAR" = "1" ] && return 0
  H=$(date -u +%H); HOY=$(date -u +%F)
  [ "$H" = "23" ] && return 0
  [ "$H" -ge 13 ] && ! grep -q "^$HOY" datos/phva_diario.tsv 2>/dev/null && return 0
  return 1
}
PHVA=0; toca_phva && PHVA=1
correr_phva() { [ "$PHVA" = "1" ] && { python3 scripts/phva_diario.py || echo "::error::phva_diario.py falló"; python3 scripts/ganadores_limpios.py || echo "::error::ganadores_limpios.py falló"; }; }
correr_phva
python3 scripts/control_rutina.py || { echo "::error::control_rutina.py falló"; exit 1; }
tmp=$(mktemp -d); cp datos/control_rutina.txt "$tmp"/; tail -n 1 datos/control_rutina_hist.tsv > "$tmp"/fila.tsv; cp datos/control_rutina_hist.tsv "$tmp"/hist_full.tsv
F="datos/control_rutina.txt datos/control_rutina_hist.tsv"; [ "$PHVA" = "1" ] && F="$F datos/phva_diario.tsv datos/phva_registro.tsv datos/ganadores_limpios.tsv"
git add $F; git commit -qm "Control de rutina $(date -u +%FT%H:%MZ)$([ "$PHVA" = "1" ] && echo ' + PHVA diario')" || { echo "sin cambios"; exit 0; }
for i in 1 2 3 4 5 6 7 8; do
  git push -q origin HEAD:main && { echo "guardado (intento $i)"; exit 0; }
  sleep $((RANDOM % 15 + 5))
  git fetch -q --depth 1 origin main && git reset -q --hard FETCH_HEAD
  correr_phva                                   # idempotente: reemplaza las filas de hoy sobre lo último de main
  cp "$tmp"/control_rutina.txt datos/
  if [ -s datos/control_rutina_hist.tsv ]; then cat "$tmp"/fila.tsv >> datos/control_rutina_hist.tsv; else cp "$tmp"/hist_full.tsv datos/control_rutina_hist.tsv; fi
  git add $F; git commit -qm "Control de rutina $(date -u +%FT%H:%MZ) (reintento $i)" || true
done
echo "::error::no se pudo guardar tras 8 intentos"; exit 1
