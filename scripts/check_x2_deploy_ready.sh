#!/usr/bin/env bash
exec conda run --no-capture-output -n beyondmimic python "$(dirname "$0")/check_x2_deploy_ready.py" "$@"
