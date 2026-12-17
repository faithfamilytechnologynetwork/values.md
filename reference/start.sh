# Starts the service in its container (see Dockerfile).
#
# The hosting platform mounts the data directory as a volume owned by root. Started as root,
# this makes the directory the service's own and then runs the service as the user `values`,
# which has no other privileges. Started as any other user, it runs the service as that user.
set -eu
if [ "$(id -u)" = 0 ]; then
    if [ -d "$DATA_DIRECTORY" ]; then
        chown -R values:values "$DATA_DIRECTORY"
    fi
    exec setpriv --reuid=values --regid=values --clear-groups -- python -m values_host serve
fi
exec python -m values_host serve
