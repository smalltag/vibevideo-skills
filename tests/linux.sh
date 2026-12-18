#!/bin/sh
# Exercise the real libsecret API inside a disposable session, never the login keyring.
set -eu
sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
export HOME="$sandbox" XDG_RUNTIME_DIR="$sandbox"
unset XDG_DATA_HOME XDG_CONFIG_HOME GNOME_KEYRING_CONTROL
dbus-run-session -- sh -ec '
    printf test-only | gnome-keyring-daemon --unlock --components=secrets
    python3 - plugins/bollovideo/bridge.py dist/staging/*/git/plugins/bollovideo-staging/bridge.py <<PY
import runpy
import sys

_, production, staging = sys.argv
stores = {}
for path in (production, staging):
    bridge = runpy.run_path(path)
    create = bridge["credential_store"]
    store = create()
    assert isinstance(store, bridge["SecretService"])
    assert store.access() is None
    store.access("dummy-credential")
    assert create().access() == "dummy-credential"
    store.access("changed-" + path)
    stores[path] = create()
for path, store in stores.items():
    assert store.access() == "changed-" + path
print("Secret Service round-trip, replacement and isolation passed")
PY
'
