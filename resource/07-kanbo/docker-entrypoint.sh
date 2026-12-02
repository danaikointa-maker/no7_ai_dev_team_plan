#!/bin/sh
set -eu

# Bind mounts may be created by Docker as root. Make the only writable runtime
# paths available to the unprivileged application account before dropping root.
mkdir -p /app/data /app/storage/uploads
chown -R kanbo:kanbo /app/data /app/storage

exec setpriv --reuid=1001 --regid=1001 --init-groups "$@"
