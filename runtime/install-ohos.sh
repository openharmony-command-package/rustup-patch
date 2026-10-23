#!/system/bin/sh
set -eu
prefix=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
signer=${BINARY_SIGN_TOOL:-binary-sign-tool}
chmod 755 "$prefix/bin/rustup-init"
"$signer" sign -inFile "$prefix/bin/rustup-init" -outFile "$prefix/bin/rustup-init" -selfSign 1
exec "$prefix/bin/rustup-init" "$@"
