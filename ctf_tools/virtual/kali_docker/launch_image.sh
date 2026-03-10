#!/usr/bin/env bash

set -e

CONTAINER_NAME="kali-cmd-runner"

IMAGE_NAME="kali-cmd:1.0"

# Argument parsing
MODE=""
HOST_PATH=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --cmd)
            MODE="cmd"
            shift
            ;;
        --copy-file)
            MODE="copy"
            HOST_PATH="$2"
            shift 2
            ;;
        *)
            echo "[HALT] Invalid parameter: $1"
            exit 1
            ;;
    esac
done

if ! docker info > /dev/null 2>&1; then
    echo "[HALT] Docker not running."
    exit 1
fi

if ! docker image inspect "${IMAGE_NAME}" > /dev/null 2>&1; then
    zstd -d kali-cmd-image.tar.zst -c | docker load > /dev/null
fi

if ! docker ps -a --format '{{.Names}}' | grep -qx "${CONTAINER_NAME}"; then
    # Create the container if not exists
    docker create \
        --name "${CONTAINER_NAME}" \
        -it \
        "${IMAGE_NAME}" > /dev/null
fi


if [[ "$MODE" == "cmd" ]]; then
    docker cp "$(pwd)/script.sh" "${CONTAINER_NAME}:/work/script.sh" > /dev/null
    docker start -ai "${CONTAINER_NAME}"
elif [[ "$MODE" == "copy" ]]; then
    if [[ -z "$HOST_PATH" ]]; then
        echo "[HALT] --copy-file requires a path argument"
        exit 1
    fi
    
    docker cp "$HOST_PATH" "${CONTAINER_NAME}:/work/files"
else
    echo "[HALT] No mode specified."
    exit 1
fi