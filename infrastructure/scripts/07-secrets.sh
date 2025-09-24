#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Managing secrets in Key Vault..."

# Generic retry wrapper for Key Vault secret set (handles RBAC propagation delays)
kv_set_with_retry() {
    local name=$1
    local value=$2
    local description=$3
    local attempts=0
    local max_attempts=8
    local backoff=5
    while true; do
        if az keyvault secret set \
            --vault-name "$KEYVAULT_NAME" \
            --name "$name" \
            --value "$value" \
            --description "$description" >/dev/null 2>kv_err.log; then
            return 0
        fi
        attempts=$((attempts+1))
        if [ $attempts -ge $max_attempts ]; then
            log_error "Failed to set secret '$name' after $attempts attempts:" && cat kv_err.log
            return 1
        fi
        if grep -qi "Forbidden" kv_err.log; then
            log_warn "RBAC not yet propagated for secret '$name'. Retrying in ${backoff}s (attempt $attempts/$max_attempts)..."
            sleep $backoff
            backoff=$((backoff*2))
            [ $backoff -gt 60 ] && backoff=60
        else
            log_warn "Non-forbidden error setting secret '$name' (attempt $attempts) - retrying in 5s" && cat kv_err.log
            sleep 5
        fi
    done
}

# Function to set secret if not exists
set_secret_if_not_exists() {
    local name=$1
    local value=$2
    local description=$3
    
    if az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "$name" &>/dev/null; then
        log_info "✓ Secret '$name' already exists"
    else
        log_info "Setting secret '$name'..."
        kv_set_with_retry "$name" "$value" "$description"
    fi
}

# Get ACR credentials
log_info "Getting ACR credentials..."
ACR_USERNAME=$(az acr credential show --name "$ACR_NAME" --query username -o tsv)
ACR_PASSWORD=$(az acr credential show --name "$ACR_NAME" --query passwords[0].value -o tsv)
ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)

set_secret_if_not_exists "acr-username" "$ACR_USERNAME" "ACR admin username"
set_secret_if_not_exists "acr-password" "$ACR_PASSWORD" "ACR admin password"
set_secret_if_not_exists "acr-login-server" "$ACR_LOGIN_SERVER" "ACR login server"

# Get Storage Account connection string
log_info "Getting Storage Account credentials..."
STORAGE_CONNECTION=$(az storage account show-connection-string \
    --name "$STORAGE_ACCOUNT_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query connectionString -o tsv)

# Always update storage connection string to ensure fresh keys
log_info "Setting/updating storage connection string..."
kv_set_with_retry "storage-connection-string" "$STORAGE_CONNECTION" "Storage account connection string"


# Application URLs (will be updated after deployment)
BACKEND_URL=$(az containerapp show \
    --name "$BACKEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query properties.configuration.ingress.fqdn -o tsv 2>/dev/null || echo "")

if [ -n "$BACKEND_URL" ]; then
    set_secret_if_not_exists "backend-url" "https://$BACKEND_URL" "Backend API URL"
fi

FRONTEND_URL=$(az containerapp show \
    --name "$FRONTEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query properties.configuration.ingress.fqdn -o tsv 2>/dev/null || echo "")

if [ -n "$FRONTEND_URL" ]; then
    set_secret_if_not_exists "frontend-url" "https://$FRONTEND_URL" "Frontend URL"
fi

log_info "✓ Secrets management completed"
