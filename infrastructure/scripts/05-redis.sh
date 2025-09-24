#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Setting up Azure Cache for Redis..."

# Helper: retry wrapper for setting Key Vault secrets (handles RBAC propagation delays)
kv_set_with_retry() {
    local name="$1" value="$2" desc="$3"
    local attempts=0 max_attempts=8 delay=4
    while true; do
        if az keyvault secret set --vault-name "$KEYVAULT_NAME" --name "$name" --value "$value" ${desc:+--description "$desc"} >/dev/null 2>kv_redis_err.log; then
            log_info "✓ Secret '$name' stored${attempts:+ (attempt $((attempts+1)))}"
            return 0
        fi
        attempts=$((attempts+1))
        if [ $attempts -ge $max_attempts ]; then
            log_error "Failed to store secret '$name' after $attempts attempts:" && cat kv_redis_err.log
            return 1
        fi
        if grep -qi "Forbidden" kv_redis_err.log; then
            log_warn "RBAC not ready for secret '$name'. Retry in ${delay}s (attempt $attempts/$max_attempts)..."
        else
            log_warn "Error setting secret '$name' (attempt $attempts). Retrying in ${delay}s..."
            cat kv_redis_err.log
        fi
        sleep $delay
        [ $delay -lt 60 ] && delay=$((delay*2))
    done
}

if resource_exists "redis" "$REDIS_NAME"; then
    log_info "✓ Redis cache '$REDIS_NAME' already exists"

    # Ensure primary key secret exists
    if ! az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "redis-password" >/dev/null 2>&1; then
        log_info "Secret 'redis-password' missing. Fetching current primary key..."
        REDIS_KEY=$(az redis list-keys --name "$REDIS_NAME" --resource-group "$RESOURCE_GROUP" --query primaryKey -o tsv)
        kv_set_with_retry "redis-password" "$REDIS_KEY" "Redis primary access key"
    else
        log_info "✓ Secret 'redis-password' present"
    fi

    # Ensure host secret exists
    if ! az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "redis-host" >/dev/null 2>&1; then
        log_info "Secret 'redis-host' missing. Storing hostname..."
        REDIS_HOSTNAME="${REDIS_NAME}.redis.cache.windows.net"
        kv_set_with_retry "redis-host" "$REDIS_HOSTNAME" "Redis hostname"
    else
        log_info "✓ Secret 'redis-host' present"
    fi

    log_info "✓ Redis secrets reconciliation complete"
else
    log_info "Creating Azure Cache for Redis '$REDIS_NAME'..."
    log_info "This may take 15-20 minutes..."
    
    az redis create \
        --name "$REDIS_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --sku "$REDIS_SKU" \
        --vm-size C0 \
        --minimum-tls-version 1.2 \
        --tags $COMMON_TAGS
    
    log_info "Waiting for Redis to be provisioned..."
    wait_for_resource "redis" "$REDIS_NAME" 60 20
    
    # Get Redis password and save to KeyVault
    log_info "Saving Redis credentials to Key Vault..."
    REDIS_KEY=$(az redis list-keys --name "$REDIS_NAME" --resource-group "$RESOURCE_GROUP" --query primaryKey -o tsv)
    
    kv_set_with_retry "redis-password" "$REDIS_KEY" "Redis primary access key"
    
    # Save Redis connection info
    REDIS_HOSTNAME="${REDIS_NAME}.redis.cache.windows.net"
    kv_set_with_retry "redis-host" "$REDIS_HOSTNAME" "Redis hostname"
    
    log_info "✓ Redis setup completed"
fi
