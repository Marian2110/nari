#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Setting up Container Apps Environment..."

if resource_exists "containerapp-env" "$CONTAINER_APP_ENV"; then
    log_info "✓ Container Apps Environment '$CONTAINER_APP_ENV' already exists"
else
    log_info "Creating Container Apps Environment '$CONTAINER_APP_ENV'..."
    az containerapp env create \
        --name "$CONTAINER_APP_ENV" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --tags $COMMON_TAGS
    log_info "✓ Container Apps Environment created successfully"
fi

# Create Container Apps (structure only, images will be deployed later)
log_info "Setting up Container Apps structure..."

# Backend App
if resource_exists "containerapp" "$BACKEND_APP_NAME"; then
    log_info "✓ Backend Container App '$BACKEND_APP_NAME' already exists"
else
    log_info "Creating Backend Container App structure '$BACKEND_APP_NAME'..."
    
    # Get ACR credentials
    ACR_USERNAME=$(az acr credential show --name "$ACR_NAME" --query username -o tsv)
    ACR_PASSWORD=$(az acr credential show --name "$ACR_NAME" --query passwords[0].value -o tsv)
    ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
    
    # Create with a placeholder image (will be updated during deployment)
    az containerapp create \
        --name "$BACKEND_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --environment "$CONTAINER_APP_ENV" \
        --image "mcr.microsoft.com/azuredocs/containerapps-helloworld:latest" \
        --target-port 8080 \
        --ingress external \
        --min-replicas 1 \
        --max-replicas 5 \
        --cpu 2.0 \
        --memory 4.0Gi \
        --registry-server "$ACR_LOGIN_SERVER" \
        --registry-username "$ACR_USERNAME" \
        --registry-password "$ACR_PASSWORD" \
        --tags $COMMON_TAGS
    
    # Ensure a system-assigned managed identity exists (needed for ACR AcrPull via identity)
    log_info "Assigning system-managed identity to backend app..."
    az containerapp identity assign \
        --name "$BACKEND_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --system-assigned >/dev/null

    log_info "✓ Backend Container App structure created"
fi

# Frontend App
if resource_exists "containerapp" "$FRONTEND_APP_NAME"; then
    log_info "✓ Frontend Container App '$FRONTEND_APP_NAME' already exists"
else
    log_info "Creating Frontend Container App structure '$FRONTEND_APP_NAME'..."
    
    # Get ACR credentials
    ACR_USERNAME=$(az acr credential show --name "$ACR_NAME" --query username -o tsv)
    ACR_PASSWORD=$(az acr credential show --name "$ACR_NAME" --query passwords[0].value -o tsv)
    ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
    
    az containerapp create \
        --name "$FRONTEND_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --environment "$CONTAINER_APP_ENV" \
        --image "mcr.microsoft.com/azuredocs/containerapps-helloworld:latest" \
        --target-port 80 \
        --ingress external \
        --min-replicas 0 \
        --max-replicas 3 \
        --cpu 0.25 \
        --memory 0.5Gi \
        --registry-server "$ACR_LOGIN_SERVER" \
        --registry-username "$ACR_USERNAME" \
        --registry-password "$ACR_PASSWORD" \
        --tags $COMMON_TAGS

    # Ensure a system-assigned managed identity exists
    log_info "Assigning system-managed identity to frontend app..."
    az containerapp identity assign \
        --name "$FRONTEND_APP_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --system-assigned >/dev/null
    
    log_info "✓ Frontend Container App structure created"
fi
