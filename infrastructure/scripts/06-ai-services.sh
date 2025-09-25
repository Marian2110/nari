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
        --sku-capacity 30 \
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
        --sku-capacity 50 \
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
log_info "Setting up Azure Content Safety Service..."

if resource_exists "cognitive" "$CONTENT_SAFETY_NAME"; then
    log_info "✓ Content Safety service '$CONTENT_SAFETY_NAME' already exists"
else
    log_info "Creating Content Safety service '$CONTENT_SAFETY_NAME'..."
    
    # Check for soft-deleted resources and purge if needed
    DELETED_CONTENT_SAFETY=$(az cognitiveservices account list-deleted --query "[?name=='$CONTENT_SAFETY_NAME' && location=='$LOCATION']") 
    if [ "$DELETED_CONTENT_SAFETY" != "[]" ]; then
        log_info "Found soft-deleted Content Safety service, purging it first..."
        az cognitiveservices account purge --name "$CONTENT_SAFETY_NAME" --location "$LOCATION" --resource-group "$RESOURCE_GROUP" || true
        sleep 10  # Wait for purge to complete
    fi
    
    az cognitiveservices account create \
        --name "$CONTENT_SAFETY_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --kind ContentSafety \
        --sku "$CONTENT_SAFETY_SKU" \
        --tags $COMMON_TAGS
    
    log_info "Waiting for Content Safety service to be ready..."
    sleep 15
    
    log_info "✓ Content Safety service created successfully"
fi

# Step 6: Get Content Safety credentials and save to Key Vault
log_info "Retrieving Content Safety credentials..."
CONTENT_SAFETY_ENDPOINT=$(az cognitiveservices account show \
    --name "$CONTENT_SAFETY_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query properties.endpoint -o tsv)

CONTENT_SAFETY_KEY=$(az cognitiveservices account keys list \
    --name "$CONTENT_SAFETY_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query key1 -o tsv)

# Save Content Safety credentials to Key Vault
log_info "Saving Content Safety credentials to Key Vault..."
az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "content-safety-endpoint" \
    --value "$CONTENT_SAFETY_ENDPOINT" \
    --description "Azure Content Safety endpoint" >/dev/null

az keyvault secret set \
    --vault-name "$KEYVAULT_NAME" \
    --name "content-safety-api-key" \
    --value "$CONTENT_SAFETY_KEY" \
    --description "Azure Content Safety API key" >/dev/null

log_info "✓ AI Services setup completed successfully (OpenAI + Content Safety)"
