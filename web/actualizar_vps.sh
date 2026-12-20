#!/usr/bin/env bash
# Ejecutar en el VPS: bash /opt/signum/web/actualizar_vps.sh
set -Eeuo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
entorno=/root/signum-sol.env
compose="$raiz/deploy/compose.prod.yaml"
remoto=https://github.com/rafaelatilano02-boop/correo_sunat.git

fallar() { printf 'Actualización detenida: %s\n' "$*" >&2; exit 1; }
dc() { docker compose --env-file "$entorno" -f "$compose" --profile automatizacion "$@"; }

[[ "$raiz" == /opt/signum ]] || fallar 'el repositorio debe estar en /opt/signum'
[[ "$(id -u)" == 0 ]] || fallar 'ejecuta el script como root en el VPS'
[[ -f "$entorno" ]] || fallar 'falta el entorno privado del VPS'
[[ "$(git -C "$raiz" remote get-url origin)" == "$remoto" ]] || fallar 'origin no es el repositorio esperado'
[[ "$(git -C "$raiz" branch --show-current)" == main ]] || fallar 'la rama actual debe ser main'
[[ -z "$(git -C "$raiz" status --porcelain)" ]] || fallar 'hay cambios locales; revísalos antes de actualizar'
command -v docker >/dev/null || fallar 'Docker no está disponible'
command -v curl >/dev/null || fallar 'curl no está disponible'
dc config --quiet
dc exec -T db true >/dev/null || fallar 'la base de Signum no está en ejecución'

# Una instalación con datos requiere una copia externa comprobada antes de migrar.
datos="$(dc exec -T db sh -c 'MYSQL_PWD="$MARIADB_PASSWORD" mariadb -N -u signum signum -e "SELECT (SELECT COUNT(*) FROM clientes)+(SELECT COUNT(*) FROM documentos)+(SELECT COUNT(*) FROM documento_archivos)"' | tr -d '[:space:]')"
[[ "$datos" =~ ^[0-9]+$ ]] || fallar 'no se pudo comprobar si hay datos'
if (( 10#$datos > 0 )) && [[ "${1:-}" != --respaldo-verificado ]]; then
    fallar 'hay datos; comprueba el respaldo externo y su restauración, luego ejecuta con --respaldo-verificado'
fi
[[ $# -eq 0 || ( $# -eq 1 && "$1" == --respaldo-verificado ) ]] || fallar 'opción no reconocida'

git -C "$raiz" fetch origin main
git -C "$raiz" merge-base --is-ancestor HEAD FETCH_HEAD || fallar 'main remoto diverge de esta instalación'
git -C "$raiz" merge --ff-only FETCH_HEAD
dc config --quiet
dc build web

cola_activa="$(dc ps --status running -q cola)"
programador_activo="$(dc ps --status running -q programador)"
mantenimiento=0
terminado=0
al_salir() {
    if (( terminado == 0 )); then
        if (( mantenimiento == 1 )); then
            printf 'La web queda en mantenimiento. Revisa el error antes de ejecutar artisan up.\n' >&2
        else
            printf 'La actualización no terminó; revisa el estado de Signum antes de repetirla.\n' >&2
        fi
    fi
}
trap al_salir EXIT

if [[ -n "$programador_activo" ]]; then dc stop programador; fi
if [[ -n "$cola_activa" ]]; then dc stop -t 960 cola; fi
dc exec -T --user www-data web php artisan down
mantenimiento=1
dc up -d --no-deps --force-recreate web
dc exec -T --user www-data web php artisan migrate --force
dc exec -T --user www-data web php artisan up
mantenimiento=0
curl --fail --silent --show-error --retry 5 --retry-delay 2 https://buzon.erpfcs.com/up >/dev/null
if [[ -n "$cola_activa" ]]; then dc up -d --no-deps --force-recreate cola; fi
if [[ -n "$programador_activo" ]]; then dc up -d --no-deps --force-recreate programador; fi
terminado=1
printf 'Actualizado a %s; /up responde correctamente.\n' "$(git -C "$raiz" rev-parse HEAD)"
