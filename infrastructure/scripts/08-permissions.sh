#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

# Function to display Service Connection setup instructions
display_service_connection_instructions() {
    local mi_client_id=$1
    local subscription_id=$(az account show --query id -o tsv)
    local tenant_id=$(az account show --query tenantId -o tsv)
    local subscription_name=$(az account show --query name -o tsv)
    
    echo ""
    log_info "🔧 MANUAL SETUP REQUIRED: Azure DevOps Service Connection"
    log_info "============================================================"
    log_info "To enable Azure DevOps pipeline deployment, create a Service Connection manually:"
    echo ""
    log_info "1. Open Azure DevOps: https://dev.azure.com/$AZURE_DEVOPS_ORG/$AZURE_DEVOPS_PROJECT/_settings/adminservices"
    log_info "2. Click 'New service connection' → 'Azure Resource Manager'"
    log_info "3. Select 'Managed identity' from Identity type dropdown"
    echo ""
    log_info "4. STEP 1 - Managed Identity details:"
    log_info "   - Subscription: $subscription_name ($subscription_id)"
    log_info "   - Resource group: $RESOURCE_GROUP"
    log_info "   - Managed Identity: $MANAGED_IDENTITY_NAME"
    echo ""
    log_info "5. STEP 2 - Azure scope:"
    log_info "   - Scope level: Subscription (keep default selected)"
    log_info "   - Subscription: $subscription_name ($subscription_id)"
    log_info "   - Resource group: $RESOURCE_GROUP (optional but recommended)"
    echo ""
    log_info "6. STEP 3 - Service connection details:"
    log_info "   - Service Connection Name: narada-connection"
    log_info "   - Description: Managed Identity for Narada infrastructure deployment"
    log_info "   - ✅ IMPORTANT: Check 'Grant access permission to all pipelines'"
    log_info "     (Requires Project Administrator role - you have this!)"
    echo ""
    log_info "7. Click 'Save' to create the Service Connection"
    echo ""
    log_info "💡 All values are automatically configured by this script!"
    echo ""
    log_info "⚠️  Without this Service Connection, Azure DevOps pipelines will fail!"
    log_info "============================================================"
    echo ""
}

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

# Create User-assigned Managed Identity for Azure DevOps pipeline
log_info "Setting up User-assigned Managed Identity for Azure DevOps pipeline..."
if az identity show --name "$MANAGED_IDENTITY_NAME" --resource-group "$RESOURCE_GROUP" >/dev/null 2>&1; then
    log_info "✓ Managed Identity '$MANAGED_IDENTITY_NAME' already exists"
else
    log_info "Creating User-assigned Managed Identity '$MANAGED_IDENTITY_NAME'..."
    az identity create \
        --name "$MANAGED_IDENTITY_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --tags $COMMON_TAGS
    log_info "✓ Managed Identity created successfully"
fi

# Get Managed Identity details
MI_DETAILS=$(az identity show --name "$MANAGED_IDENTITY_NAME" --resource-group "$RESOURCE_GROUP" -o json)
MI_PRINCIPAL_ID=$(echo "$MI_DETAILS" | jq -r '.principalId')
MI_CLIENT_ID=$(echo "$MI_DETAILS" | jq -r '.clientId')

log_info "Managed Identity details:"
log_info "  Principal ID: $MI_PRINCIPAL_ID"
log_info "  Client ID: $MI_CLIENT_ID"

# Wait for Managed Identity propagation
log_info "Waiting for Managed Identity propagation..."
sleep 10

# Assign Contributor role on Resource Group
log_info "Assigning Contributor role on Resource Group..."
RG_SCOPE="/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RESOURCE_GROUP"
safe_role_assign "$MI_PRINCIPAL_ID" "Contributor" "$RG_SCOPE" "ServicePrincipal" || true

# Assign Key Vault permissions
log_info "Assigning Key Vault permissions..."
safe_role_assign "$MI_PRINCIPAL_ID" "Key Vault Secrets User" "$KEYVAULT_SCOPE" "ServicePrincipal" || true
safe_role_assign "$MI_PRINCIPAL_ID" "Key Vault Reader" "$KEYVAULT_SCOPE" "ServicePrincipal" || true

# Save Managed Identity details to Key Vault for reference
log_info "Saving Managed Identity details to Key Vault..."
az keyvault secret set --vault-name "$KEYVAULT_NAME" --name "managed-identity-client-id" --value "$MI_CLIENT_ID" --description "Managed Identity Client ID" >/dev/null
az keyvault secret set --vault-name "$KEYVAULT_NAME" --name "managed-identity-principal-id" --value "$MI_PRINCIPAL_ID" --description "Managed Identity Principal ID" >/dev/null

log_info "✓ Managed Identity configured successfully!"
log_info "  Name: $MANAGED_IDENTITY_NAME"
log_info "  Principal ID: $MI_PRINCIPAL_ID"
log_info "  Client ID: $MI_CLIENT_ID"

# Display Service Connection setup instructions
display_service_connection_instructions "$MI_CLIENT_ID"

log_info "✓ Permissions setup completed"