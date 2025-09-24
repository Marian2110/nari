#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Setting up PostgreSQL Flexible Server..."

if resource_exists "postgres" "$POSTGRES_SERVER_NAME"; then
    log_info "✓ PostgreSQL server '$POSTGRES_SERVER_NAME' already exists"
    
    # Check if server is running
    SERVER_STATE=$(az postgres flexible-server show --name "$POSTGRES_SERVER_NAME" --resource-group "$RESOURCE_GROUP" --query "state" -o tsv)
    if [ "$SERVER_STATE" == "Stopped" ]; then
        log_info "Starting PostgreSQL server..."
        az postgres flexible-server start --name "$POSTGRES_SERVER_NAME" --resource-group "$RESOURCE_GROUP"
    fi
else
    # Generate admin password
    POSTGRES_ADMIN_PASSWORD=$(generate_password)
    
    log_info "Creating PostgreSQL Flexible Server '$POSTGRES_SERVER_NAME'..."
    log_info "This may take 5-10 minutes..."
    
    az postgres flexible-server create \
        --name "$POSTGRES_SERVER_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --admin-user "$POSTGRES_ADMIN_USER" \
        --admin-password "$POSTGRES_ADMIN_PASSWORD" \
        --sku-name "$POSTGRES_SKU" \
        --tier Burstable \
        --storage-size 32 \
        --version 15 \
        --public-access 0.0.0.0 \
        --tags $COMMON_TAGS
    
    # Enable extensions
    log_info "Enabling PostgreSQL extensions..."
    az postgres flexible-server parameter set \
        --server-name "$POSTGRES_SERVER_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --name azure.extensions \
        --value "uuid-ossp,vector,pg_trgm"
    
    # Create database
    log_info "Creating database '$POSTGRES_DB_NAME'..."
    az postgres flexible-server db create \
        --server-name "$POSTGRES_SERVER_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --database-name "$POSTGRES_DB_NAME"
    
    # Save password to KeyVault
    log_info "Saving PostgreSQL credentials to Key Vault..."
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "postgres-admin-password" \
        --value "$POSTGRES_ADMIN_PASSWORD" \
        --description "PostgreSQL admin password" >/dev/null
    
    # Create connection string
    CONNECTION_STRING="postgresql://${POSTGRES_ADMIN_USER}:${POSTGRES_ADMIN_PASSWORD}@${POSTGRES_SERVER_NAME}.postgres.database.azure.com/${POSTGRES_DB_NAME}?sslmode=require"
    
    az keyvault secret set \
        --vault-name "$KEYVAULT_NAME" \
        --name "database-url" \
        --value "$CONNECTION_STRING" \
        --description "PostgreSQL connection string" >/dev/null
    
    log_info "✓ PostgreSQL setup completed"
fi
