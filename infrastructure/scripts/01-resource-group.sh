#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Setting up Resource Group..."

if resource_exists "group" "$RESOURCE_GROUP"; then
    log_info "✓ Resource Group '$RESOURCE_GROUP' already exists"
else
    log_info "Creating Resource Group '$RESOURCE_GROUP'..."
    az group create \
        --name "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --tags $COMMON_TAGS
    log_info "✓ Resource Group created successfully"
fi
