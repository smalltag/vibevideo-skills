#!/bin/sh
# Exercise the real libsecret API inside a disposable session, never the login keyring.
set -eu
sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
export HOME="$sandbox" XDG_RUNTIME_DIR="$sandbox"
unset XDG_DATA_HOME XDG_CONFIG_HOME GNOME_KEYRING_CONTROL
dbus-run-session -- sh -ec '
    printf test-only | gnome-keyring-daemon --unlock --components=secrets
    python3 - <<PY
from staging import bridge

store = bridge.credential_store()
assert isinstance(store, bridge.SecretService)
assert store.access() is None
store.access("dummy-credential")
assert bridge.credential_store().access() == "dummy-credential"
store.access("changed-credential")
assert bridge.credential_store().access() == "changed-credential"
print("Secret Service round-trip and replacement passed")
PY
'
