#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

# Container Registry
log_info "Setting up Container Registry..."
if resource_exists "acr" "$ACR_NAME"; then
    log_info "✓ Container Registry '$ACR_NAME' already exists"
else
    log_info "Creating Container Registry '$ACR_NAME'..."
    az acr create \
        --resource-group "$RESOURCE_GROUP" \
        --name "$ACR_NAME" \
        --sku Basic \
        --admin-enabled true \
        --location "$LOCATION" \
        --tags $COMMON_TAGS
    log_info "✓ Container Registry created successfully"
fi

# Key Vault
log_info "Setting up Key Vault..."
if resource_exists "keyvault" "$KEYVAULT_NAME"; then
    log_info "✓ Key Vault '$KEYVAULT_NAME' already exists"
else
    log_info "Creating Key Vault '$KEYVAULT_NAME'..."
    az keyvault create \
        --name "$KEYVAULT_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --sku standard \
        --enable-rbac-authorization true \
        --tags $COMMON_TAGS
    log_info "✓ Key Vault created successfully"
fi

# Ensure current identity has permission to set secrets early (before other scripts try to write)
log_info "Ensuring current identity has Key Vault RBAC role for secrets..."
CURRENT_USER_ID=$(get_current_user_info)
KEYVAULT_SCOPE="/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.KeyVault/vaults/$KEYVAULT_NAME"

# Prefer 'Key Vault Secrets Officer' (least privilege for secret CRUD); fall back to 'Key Vault Administrator' if needed
ROLE_CHECK=$(az role assignment list \
    --assignee "$CURRENT_USER_ID" \
    --scope "$KEYVAULT_SCOPE" \
    --query "[?roleDefinitionName=='Key Vault Secrets Officer' || roleDefinitionName=='Key Vault Administrator'] | length(@)" -o tsv || echo "0")

if [ "$ROLE_CHECK" == "0" ]; then
    if az role assignment create --assignee "$CURRENT_USER_ID" --role "Key Vault Secrets Officer" --scope "$KEYVAULT_SCOPE" >/dev/null 2>&1; then
        log_info "✓ Assigned 'Key Vault Secrets Officer' role to current identity ($(echo $CURRENT_USER_ID))"
    else
        log_warn "Could not assign 'Key Vault Secrets Officer' (insufficient rights?). Trying 'Key Vault Administrator'..."
        if az role assignment create --assignee "$CURRENT_USER_ID" --role "Key Vault Administrator" --scope "$KEYVAULT_SCOPE" >/dev/null 2>&1; then
            log_info "✓ Assigned 'Key Vault Administrator' role to current identity"
        else
            log_warn "Failed to assign a Key Vault role automatically. You may need an Owner/User Access Administrator to grant access."
        fi
    fi
else
    log_info "✓ Current identity already has a Key Vault role for secrets"
fi

log_info "(RBAC propagation can take a few minutes; secret-set operations will retry later if added with retry logic)"

# Storage Account
log_info "Setting up Storage Account..."
if resource_exists "storage" "$STORAGE_ACCOUNT_NAME"; then
    log_info "✓ Storage Account '$STORAGE_ACCOUNT_NAME' already exists"
else
    log_info "Creating Storage Account '$STORAGE_ACCOUNT_NAME'..."
    az storage account create \
        --name "$STORAGE_ACCOUNT_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --sku Standard_LRS \
        --kind StorageV2 \
        --tags $COMMON_TAGS
    
    # Create blob containers
    log_info "Creating blob containers..."
    STORAGE_KEY=$(az storage account keys list --resource-group "$RESOURCE_GROUP" --account-name "$STORAGE_ACCOUNT_NAME" --query '[0].value' -o tsv)
    
    # Only documents container - embeddings are stored in PostgreSQL pgvector
    az storage container create --name "documents" --account-name "$STORAGE_ACCOUNT_NAME" --account-key "$STORAGE_KEY" 2>/dev/null || true
    
    log_info "✓ Storage Account created successfully"
fi
