#!/usr/bin/env bash
# Sube datos/ de los lectores al repo aparte desk-servidor-datos (rama datos-servidor). No toca desk-memecoins. Solo los archivos de resultados.
set -u
DIR=/opt/lectores; W=$DIR/rama
export GIT_SSH_COMMAND="ssh -i $DIR/.ssh/id_ed25519 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$DIR/.ssh/known_hosts"
REPO=git@github.com:fjmunoznieves/desk-servidor-datos.git
if [ ! -d "$W/.git" ]; then
  rm -rf "$W"; mkdir -p "$W"; cd "$W"; git init -q; git remote add origin "$REPO"
  git config user.name "servidor-lectores"; git config user.email "servidor@users.noreply.github.com"
fi
cd "$W"
git fetch -q --depth 1 origin datos-servidor 2>/dev/null && git checkout -q -B datos-servidor FETCH_HEAD || git checkout -q --orphan datos-servidor 2>/dev/null || true
mkdir -p servidor; cp $DIR/datos/rh_min1_* servidor/ 2>/dev/null
date -u +"%F %T UTC" > servidor/ultimo_envio.txt
git add servidor; git commit -qm "Lectores servidor $(date -u +%FT%H:%MZ)" || exit 0
git push -q origin HEAD:datos-servidor && echo "subido" || { echo "no se pudo subir (¿llave agregada en Deploy keys?)"; exit 1; }
