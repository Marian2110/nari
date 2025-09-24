#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_debug() {
    echo -e "${BLUE}[DEBUG]${NC} $1"
}

# Check if resource exists
resource_exists() {
    local resource_type=$1
    local name=$2
    
    case $resource_type in
        "group")
            az group show --name "$name" &>/dev/null
            ;;
        "acr")
            az acr show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        "keyvault")
            az keyvault show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        "postgres")
            az postgres flexible-server show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        "redis")
            az redis show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        "containerapp-env")
            az containerapp env show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        "containerapp")
            az containerapp show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        "cognitive")
            az cognitiveservices account show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        "storage")
            az storage account show --name "$name" --resource-group "$RESOURCE_GROUP" &>/dev/null
            ;;
        *)
            return 1
            ;;
    esac
}

# Wait for resource to be ready
wait_for_resource() {
    local resource_type=$1
    local name=$2
    local max_attempts=${3:-30}
    local sleep_time=${4:-10}
    
    log_info "Waiting for $resource_type '$name' to be ready..."
    
    for i in $(seq 1 $max_attempts); do
        if resource_exists "$resource_type" "$name"; then
            log_info "$resource_type '$name' is ready!"
            return 0
        fi
        echo -n "."
        sleep $sleep_time
    done
    
    log_error "$resource_type '$name' not ready after $((max_attempts * sleep_time)) seconds"
    return 1
}

# Generate secure password
generate_password() {
    openssl rand -base64 32 | tr -d "=+/" | cut -c1-25
}

# Get current user info
get_current_user_info() {
    CURRENT_USER_TYPE=$(az account show --query user.type -o tsv)
    if [ "$CURRENT_USER_TYPE" == "user" ]; then
        CURRENT_USER_ID=$(az ad signed-in-user show --query id -o tsv)
    else
        # Service Principal
        SP_APP_ID=$(az account show --query user.name -o tsv)
        CURRENT_USER_ID=$(az ad sp show --id "$SP_APP_ID" --query id -o tsv 2>/dev/null || echo "$SP_APP_ID")
    fi
    echo "$CURRENT_USER_ID"
}
