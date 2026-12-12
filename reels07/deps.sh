#!/usr/bin/env bash
# Resolve missing packages via APT, then unpack them privately without running maintainer scripts.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
app=$PWD
base="$HOME/.local/opt/whatamicraft07"
check() {
    bash "$app/runtime.sh" /usr/bin/python3 -c 'import numpy, cairo' &&
    bash "$app/runtime.sh" ffprobe -version >/dev/null &&
    bash "$app/runtime.sh" ffmpeg -hide_banner -encoders | grep ' libx264 ' >/dev/null &&
    bash "$app/runtime.sh" fc-match -f '%{family}' Lato | grep -i Lato >/dev/null
}
if check 2>/dev/null; then
    echo "Dependencias disponibles en $(hostname)"
    exit 0
fi
mkdir -p "$base"
tmp=$(mktemp -d "$base/packages.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p root archives lists/partial
export LC_ALL=C
packages=(python3-numpy python3-cairo ffmpeg fonts-lato fontconfig)
opts=(-o Dir::Cache="$tmp" -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache=
      -o Acquire::Languages=none -o Acquire::Retries=1)
fetch() {
    local -a specs
    apt-get "${opts[@]}" -s --no-upgrade --no-remove --no-install-recommends install "${packages[@]}" > plan || return 1
    # Inst package [old-version] (candidate-version source [arch])
    mapfile -t specs < <(awk '/^Inst /{name=$2; sub(/^.* \(/,""); print name "=" $1}' plan)
    if (( ! ${#specs[@]} )); then
        specs=("${packages[@]}")
    fi
    (cd archives && apt-get "${opts[@]}" download "${specs[@]}") || return 1
}
echo "Preparando dependencias locales en $(hostname) para $(dpkg --print-architecture)"
if ! fetch; then
    echo "Actualizando índices de paquetes en una carpeta temporal..." >&2
    opts+=(-o Dir::State::lists="$tmp/lists")
    apt-get "${opts[@]}" update
    fetch || { echo "No se pudieron descargar las dependencias de los repositorios configurados" >&2; exit 1; }
fi
for package in archives/*.deb; do
    dpkg-deb -x "$package" root
done
# Resolve these directories relative to the file so the runtime can move.
cat > root/fonts.conf <<'XML'
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <include ignore_missing="yes">/etc/fonts/fonts.conf</include>
  <dir>/usr/share/fonts</dir>
  <dir prefix="relative">usr/share/fonts</dir>
  <cachedir prefix="xdg">fontconfig</cachedir>
</fontconfig>
XML
export WAC_RUNTIME="$tmp/root"
check || { echo "Falló la validación del entorno privado" >&2; exit 1; }
version=$(mktemp -d "$base/runtime.XXXXXXXX")
mv -T root "$version"
ln -s "$version" "$tmp/link"
mv -Tf "$tmp/link" "$base/runtime"
unset WAC_RUNTIME
check
echo "Entorno privado verificado en $(hostname)"
