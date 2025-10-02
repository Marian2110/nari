#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Setting up Azure OpenAI Service..."

# Step 1: Check and create OpenAI service if needed
if resource_exists "cognitive" "$OPENAI_NAME"; then
    log_info "✓ OpenAI service '$OPENAI_NAME' already exists"
else
    log_info "Creating Azure OpenAI service '$OPENAI_NAME'..."
    
    # Check for soft-deleted resources and purge if needed
    DELETED_RESOURCE=$(az cognitiveservices account list-deleted --query "[?name=='$OPENAI_NAME' && location=='$LOCATION']") 
    if [ "$DELETED_RESOURCE" != "[]" ]; then
        log_info "Found soft-deleted OpenAI service, purging it first..."
        az cognitiveservices account purge --name "$OPENAI_NAME" --location "$LOCATION" --resource-group "$RESOURCE_GROUP" || true
        sleep 10  # Wait for purge to complete
    fi
    
    az cognitiveservices account create \
        --name "$OPENAI_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --kind OpenAI \
        --sku "$OPENAI_SKU" \
        --custom-domain "$OPENAI_NAME" \
        --tags $COMMON_TAGS
    
    log_info "Waiting for OpenAI service to be ready..."
    sleep 30
    
    log_info "✓ OpenAI service created successfully"
fi

# Step 2: Check and deploy chat model if needed
log_info "Checking chat model deployment..."
CHAT_DEPLOYMENT_EXISTS=$(az cognitiveservices account deployment show \
    --name "$OPENAI_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --deployment-name "$OPENAI_DEPLOYMENT_NAME" \
    --query "name" -o tsv 2>/dev/null || echo "")

if [ -n "$CHAT_DEPLOYMENT_EXISTS" ]; then
    log_info "✓ Chat model deployment '$OPENAI_DEPLOYMENT_NAME' already exists"
else
    log_info "Deploying chat model '$OPENAI_MODEL' version '$OPENAI_MODEL_VERSION'..."
    az cognitiveservices account deployment create \
        --name "$OPENAI_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --deployment-name "$OPENAI_DEPLOYMENT_NAME" \
        --model-name "$OPENAI_MODEL" \
        --model-version "$OPENAI_MODEL_VERSION" \
        --model-format OpenAI \
        --sku-capacity 100 \
        --sku-name GlobalStandard 2>/dev/null || log_warn "Chat model deployment failed or model not available in region"
    
    log_info "✓ Chat model deployment completed"
fi

# Step 3: Check and deploy embeddings model if needed
log_info "Checking embeddings model deployment..."
EMBEDDINGS_DEPLOYMENT_EXISTS=$(az cognitiveservices account deployment show \
    --name "$OPENAI_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --deployment-name "$OPENAI_EMBEDDINGS_DEPLOYMENT_NAME" \
    --query "name" -o tsv 2>/dev/null || echo "")

if [ -n "$EMBEDDINGS_DEPLOYMENT_EXISTS" ]; then
    log_info "✓ Embeddings model deployment '$OPENAI_EMBEDDINGS_DEPLOYMENT_NAME' already exists"
else
    log_info "Deploying embeddings model '$OPENAI_EMBEDDINGS_MODEL' version '$OPENAI_EMBEDDINGS_MODEL_VERSION'..."
    az cognitiveservices account deployment create \
        --name "$OPENAI_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --deployment-name "$OPENAI_EMBEDDINGS_DEPLOYMENT_NAME" \
        --model-name "$OPENAI_EMBEDDINGS_MODEL" \
        --model-version "$OPENAI_EMBEDDINGS_MODEL_VERSION" \
        --model-format OpenAI \
        --sku-capacity 120 \
        --sku-name Standard 2>/dev/null || log_warn "Embeddings model deployment failed or model not available in region"
    
    log_info "✓ Embeddings model deployment completed"
fi

# Step 4: Get credentials and save to Key Vault
log_info "Retrieving OpenAI credentials..."
OPENAI_ENDPOINT=$(az cognitiveservices account show \
    --name "$OPENAI_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query properties.endpoint -o tsv)

OPENAI_KEY=$(az cognitiveservices account keys list \
    --name "$OPENAI_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query key1 -o tsv)

# Save to Key Vault
log_info "Saving OpenAI credentials to Key Vault..."
az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "azure-openai-endpoint" \
    --value "$OPENAI_ENDPOINT" \
    --description "Azure OpenAI endpoint" >/dev/null

az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "azure-openai-api-key" \
    --value "$OPENAI_KEY" \
    --description "Azure OpenAI API key" >/dev/null

# Step 5: Check and create Content Safety service if needed
# log_info "Setting up Azure Content Safety Service..."

# if resource_exists "cognitive" "$CONTENT_SAFETY_NAME"; then
#     log_info "✓ Content Safety service '$CONTENT_SAFETY_NAME' already exists"
# else
#     log_info "Creating Content Safety service '$CONTENT_SAFETY_NAME'..."
    
#     # Check for soft-deleted resources and purge if needed
#     DELETED_CONTENT_SAFETY=$(az cognitiveservices account list-deleted --query "[?name=='$CONTENT_SAFETY_NAME' && location=='$LOCATION']") 
#     if [ "$DELETED_CONTENT_SAFETY" != "[]" ]; then
#         log_info "Found soft-deleted Content Safety service, purging it first..."
#         az cognitiveservices account purge --name "$CONTENT_SAFETY_NAME" --location "$LOCATION" --resource-group "$RESOURCE_GROUP" || true
#         sleep 10  # Wait for purge to complete
#     fi
    
#     az cognitiveservices account create \
#         --name "$CONTENT_SAFETY_NAME" \
#         --resource-group "$RESOURCE_GROUP" \
#         --location "$LOCATION" \
#         --kind ContentSafety \
#         --sku "$CONTENT_SAFETY_SKU" \
#         --tags $COMMON_TAGS
    
#     log_info "Waiting for Content Safety service to be ready..."
#     sleep 15
    
#     log_info "✓ Content Safety service created successfully"
# fi

# # Step 6: Get Content Safety credentials and save to Key Vault
# log_info "Retrieving Content Safety credentials..."
# CONTENT_SAFETY_ENDPOINT=$(az cognitiveservices account show \
#     --name "$CONTENT_SAFETY_NAME" \
#     --resource-group "$RESOURCE_GROUP" \
#     --query properties.endpoint -o tsv)

# CONTENT_SAFETY_KEY=$(az cognitiveservices account keys list \
#     --name "$CONTENT_SAFETY_NAME" \
#     --resource-group "$RESOURCE_GROUP" \
#     --query key1 -o tsv)

# # Save Content Safety credentials to Key Vault
# log_info "Saving Content Safety credentials to Key Vault..."
# az keyvault secret set \
#     --vault-name "$KEYVAULT_NAME" \
#     --name "content-safety-endpoint" \
#     --value "$CONTENT_SAFETY_ENDPOINT" \
#     --description "Azure Content Safety endpoint" >/dev/null

# az keyvault secret set \
#     --vault-name "$KEYVAULT_NAME" \
#     --name "content-safety-api-key" \
#     --value "$CONTENT_SAFETY_KEY" \
#     --description "Azure Content Safety API key" >/dev/null

# Step 7: Check and create Azure Translator service if needed
log_info "Setting up Azure Translator Service..."

if resource_exists "cognitive" "$TRANSLATOR_NAME"; then
    log_info "✓ Translator service '$TRANSLATOR_NAME' already exists"
else
    log_info "Creating Azure Translator service '$TRANSLATOR_NAME'..."
    
    # Check for soft-deleted resources and purge if needed
    # List soft-deleted Translator resources (tolerate failures and default to empty array)
    DELETED_TRANSLATOR=$(az cognitiveservices account list-deleted \
        --query "[?name=='$TRANSLATOR_NAME' && location=='$LOCATION']" 2>/dev/null || echo '[]') 
    if [ "$DELETED_TRANSLATOR" != "[]" ]; then
        log_info "Found soft-deleted Translator service, purging it first..."
        az cognitiveservices account purge --name "$TRANSLATOR_NAME" --location "$LOCATION" --resource-group "$RESOURCE_GROUP" || true
        sleep 10  # Wait for purge to complete
    fi
    
    az cognitiveservices account create \
        --name "$TRANSLATOR_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --kind TextTranslation \
        --sku "$TRANSLATOR_SKU" \
        --tags $COMMON_TAGS
    
    log_info "Waiting for Translator service to be ready..."
    sleep 15
    
    log_info "✓ Translator service created successfully"
fi

# Step 8: Get Translator credentials and save to Key Vault
log_info "Retrieving Translator credentials..."
TRANSLATOR_ENDPOINT=$(az cognitiveservices account show \
    --name "$TRANSLATOR_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query properties.endpoint -o tsv)

TRANSLATOR_KEY=$(az cognitiveservices account keys list \
    --name "$TRANSLATOR_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query key1 -o tsv)

# Save Translator credentials to Key Vault
log_info "Saving Translator credentials to Key Vault..."
az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "azure-translator-endpoint" \
    --value "$TRANSLATOR_ENDPOINT" \
    --description "Azure Translator endpoint" >/dev/null

az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "azure-translator-api-key" \
    --value "$TRANSLATOR_KEY" \
    --description "Azure Translator API key" >/dev/null

az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "azure-translator-region" \
    --value "$LOCATION" \
    --description "Azure Translator region" >/dev/null

# Step 9: Enable System-assigned Managed Identity for Translator (for Document Translation)
log_info "Setting up Managed Identity for Translator service..."

# Check if managed identity is already enabled
TRANSLATOR_PRINCIPAL_ID=$(az cognitiveservices account identity show \
    --name "$TRANSLATOR_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query principalId -o tsv 2>/dev/null || echo "")

if [ -n "$TRANSLATOR_PRINCIPAL_ID" ]; then
    log_info "✓ Translator managed identity already exists (Principal ID: $TRANSLATOR_PRINCIPAL_ID)"
else
    log_info "Enabling system-assigned managed identity for Translator service..."
    IDENTITY_RESULT=$(az cognitiveservices account identity assign \
        --name "$TRANSLATOR_NAME" \
        --resource-group "$RESOURCE_GROUP")
    
    TRANSLATOR_PRINCIPAL_ID=$(echo $IDENTITY_RESULT | grep -o '"principalId": "[^"]*"' | cut -d'"' -f4)
    log_info "✓ Managed identity enabled successfully (Principal ID: $TRANSLATOR_PRINCIPAL_ID)"
fi

# Step 10: Grant Storage Blob Data Contributor role to Translator for Document Translation
log_info "Setting up storage permissions for Document Translation..."

# Get storage account resource ID
STORAGE_RESOURCE_ID=$(az storage account show \
    --name "$STORAGE_ACCOUNT_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query id -o tsv)

if [ -z "$STORAGE_RESOURCE_ID" ]; then
    log_warn "Storage account '$STORAGE_ACCOUNT_NAME' not found. Skipping role assignment."
    log_warn "You will need to manually assign 'Storage Blob Data Contributor' role to the Translator service."
else
    # Check if role assignment already exists
    EXISTING_ASSIGNMENT=$(az role assignment list \
        --assignee "$TRANSLATOR_PRINCIPAL_ID" \
        --scope "$STORAGE_RESOURCE_ID" \
        --role "Storage Blob Data Contributor" \
        --query "[0].id" -o tsv 2>/dev/null || echo "")
    
    if [ -n "$EXISTING_ASSIGNMENT" ]; then
        log_info "✓ Storage Blob Data Contributor role already assigned to Translator"
    else
        log_info "Assigning Storage Blob Data Contributor role to Translator service..."
        az role assignment create \
            --role "Storage Blob Data Contributor" \
            --assignee "$TRANSLATOR_PRINCIPAL_ID" \
            --scope "$STORAGE_RESOURCE_ID" >/dev/null
        
        log_info "✓ Storage permissions configured successfully for Document Translation"
    fi
fi

# Step 11: Update Translator endpoint in Key Vault with regional endpoint from Azure
log_info "Retrieving regional Translator endpoint from Azure resource..."

# Get the regional endpoint directly from the Azure resource
# Both TextTranslation and DocumentTranslation use the same regional endpoint
REGIONAL_TRANSLATOR_ENDPOINT=$(az cognitiveservices account show \
    --name "$TRANSLATOR_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query "properties.endpoints.DocumentTranslation" -o tsv)


log_info "Retrieved regional endpoint from Azure: $REGIONAL_TRANSLATOR_ENDPOINT"


# Save the regional endpoint to Key Vault (overwrite existing)
az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "azure-translator-endpoint" \
    --value "$REGIONAL_TRANSLATOR_ENDPOINT" \
    --description "Azure Translator regional endpoint (supports both Text and Document Translation)" >/dev/null

log_info "✓ Updated Translator endpoint in Key Vault: $REGIONAL_TRANSLATOR_ENDPOINT"

log_info "✓ AI Services setup completed successfully (OpenAI + Translator + Managed Identity)"
log_info "  - Document Translation enabled with Managed Identity authentication"
log_info "  - Storage permissions configured automatically"
log_info "  - Regional endpoint configured for optimal performance"
