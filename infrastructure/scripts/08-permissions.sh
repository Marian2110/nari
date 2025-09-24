#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Setting up permissions and role assignments..."

# Get current user/service principal ID
CURRENT_USER_ID=$(get_current_user_info)
log_info "Current identity: $CURRENT_USER_ID"

# Key Vault permissions
log_info "Setting Key Vault permissions..."
KEYVAULT_SCOPE="/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.KeyVault/vaults/$KEYVAULT_NAME"

safe_role_assign() {
    local assignee=$1
    local role=$2
    local scope=$3
    local principalType=$4 # optional
    local extra=()
    
    # Always use --assignee-object-id to avoid Graph API issues
    if [ -n "$principalType" ]; then
        extra+=(--assignee-object-id "$assignee" --assignee-principal-type "$principalType")
    else
        extra+=(--assignee "$assignee")
    fi
    
    if ! OUTPUT=$(az role assignment create --role "$role" --scope "$scope" "${extra[@]}" 2>&1); then
        if echo "$OUTPUT" | grep -qi "Insufficient privileges\|does not have authorization"; then
            log_warn "Insufficient privileges to assign role '$role' on scope '$scope'."
            log_warn "You need: Owner or User Access Administrator over scope, or a custom role with Microsoft.Authorization/roleAssignments/write."
        else
            log_warn "Failed to assign role '$role': $OUTPUT"
        fi
        return 1
    fi
    return 0
}

# Assign Key Vault Secrets Officer role (least privilege) if missing
ROLE_EXISTS=$(az role assignment list \
    --assignee "$CURRENT_USER_ID" \
    --scope "$KEYVAULT_SCOPE" \
    --query "[?roleDefinitionName=='Key Vault Secrets Officer' || roleDefinitionName=='Key Vault Administrator'] | length(@)" -o tsv)

if [ "$ROLE_EXISTS" == "0" ]; then
    log_info "Assigning Key Vault Secrets Officer role..."
    safe_role_assign "$CURRENT_USER_ID" "Key Vault Secrets Officer" "$KEYVAULT_SCOPE" || true
else
    log_info "✓ Key Vault Secrets Officer (or higher) role already assigned"
fi

# ACR permissions for Container Apps
log_info "Setting ACR permissions for Container Apps..."
ACR_SCOPE="/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.ContainerRegistry/registries/$ACR_NAME"

# Get Container Apps managed identity (if exists)
BACKEND_IDENTITY=$(az containerapp identity show \
    --name "$BACKEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query principalId -o tsv 2>/dev/null || echo "")

if [ -n "$BACKEND_IDENTITY" ] && [ "$BACKEND_IDENTITY" != "" ]; then
    ROLE_EXISTS=$(az role assignment list \
        --assignee "$BACKEND_IDENTITY" \
        --scope "$ACR_SCOPE" \
        --query "[?roleDefinitionName=='AcrPull'] | length(@)" -o tsv)
    
    if [ "$ROLE_EXISTS" == "0" ]; then
        log_info "Assigning AcrPull role to backend app..."
        safe_role_assign "$BACKEND_IDENTITY" "AcrPull" "$ACR_SCOPE" || true
    else
        log_info "✓ Backend app already has AcrPull"
    fi
else
    log_warn "Backend Container App identity not found (app may not exist yet or has no managed identity). Skipping AcrPull assignment."
fi

# Create Service Principal for Azure DevOps pipeline
log_info "Checking Service Principal for Azure DevOps pipeline..."
SP_EXISTS=$(az ad sp list --display-name "$SERVICE_PRINCIPAL_NAME" --query "length(@)" -o tsv)
if [ "$SP_EXISTS" == "0" ]; then
    log_info "Creating Service Principal '$SERVICE_PRINCIPAL_NAME' for Azure DevOps pipeline..."
    if ! SP_CREDENTIALS=$(az ad sp create-for-rbac \
        --name "$SERVICE_PRINCIPAL_NAME" \
        --role Contributor \
        --scopes "/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP" \
        --years 2 2>&1); then
        log_warn "Failed to create Service Principal. You likely lack tenant-wide permissions to create service principals."
        log_warn "To create manually: az ad sp create-for-rbac --name '$SERVICE_PRINCIPAL_NAME' --role Contributor --scopes '/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP'"
    else
        # Extract JSON from output (last lines that form valid JSON)
        SP_JSON=$(echo "$SP_CREDENTIALS" | grep -A 20 '{' | tail -n +1)
        
        # Save SP credentials to KeyVault
        SP_APP_ID=$(echo "$SP_JSON" | jq -r '.appId // empty')
        SP_PASSWORD=$(echo "$SP_JSON" | jq -r '.password // empty')
        SP_TENANT=$(echo "$SP_JSON" | jq -r '.tenant // empty')
        
        # Get Object ID for role assignment (App ID ≠ Object ID)
        SP_OBJECT_ID=$(az ad sp show --id "$SP_APP_ID" --query "id" -o tsv)
        
        # Grant Service Principal access to Key Vault
        log_info "Granting Service Principal access to Key Vault..."
        safe_role_assign "$SP_OBJECT_ID" "Key Vault Secrets User" "$KEYVAULT_SCOPE" "ServicePrincipal" || true
        
        log_info "Saving Service Principal credentials to Key Vault..."
        az keyvault secret set --vault-name "$KEYVAULT_NAME" --name "sp-app-id" --value "$SP_APP_ID" >/dev/null
        az keyvault secret set --vault-name "$KEYVAULT_NAME" --name "sp-password" --value "$SP_PASSWORD" >/dev/null
        az keyvault secret set --vault-name "$KEYVAULT_NAME" --name "sp-tenant" --value "$SP_TENANT" >/dev/null
        
        log_info "✓ Service Principal created and configured!"
        log_info "  App ID: $SP_APP_ID"
        log_info "  Credentials saved to Key Vault for pipeline access"
    fi
else
    log_info "✓ Service Principal '$SERVICE_PRINCIPAL_NAME' already exists"
    # Get existing SP details and ensure it has proper access
    EXISTING_SP=$(az ad sp list --display-name "$SERVICE_PRINCIPAL_NAME" --query "[0]" -o json 2>/dev/null)
    if [ "$EXISTING_SP" != "null" ] && [ "$EXISTING_SP" != "" ]; then
        EXISTING_APP_ID=$(echo "$EXISTING_SP" | jq -r '.appId // empty')
        if [ -n "$EXISTING_APP_ID" ]; then
            log_info "  Existing App ID: $EXISTING_APP_ID"
            
            # Get Object ID for role assignment (App ID ≠ Object ID)
            EXISTING_OBJECT_ID=$(echo "$EXISTING_SP" | jq -r '.id // empty')
            
            # Ensure existing SP has Key Vault access
            log_info "Ensuring Service Principal has Key Vault access..."
            safe_role_assign "$EXISTING_OBJECT_ID" "Key Vault Secrets User" "$KEYVAULT_SCOPE" "ServicePrincipal" || true
            
            # Save App ID to Key Vault for reference
            az keyvault secret set --vault-name "$KEYVAULT_NAME" --name "sp-app-id" --value "$EXISTING_APP_ID" >/dev/null
            log_info "  App ID saved to Key Vault for pipeline reference"
        fi
    fi
fi

log_info "✓ Permissions setup completed"