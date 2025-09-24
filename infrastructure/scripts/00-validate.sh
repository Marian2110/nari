#!/bin/bash
set -e

# Load configuration and utilities
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config/env.sh"
source "$SCRIPT_DIR/../utils/common.sh"

log_info "Starting validation..."

# Check if logged in to Azure
if ! az account show &>/dev/null; then
    log_error "Not logged in to Azure. Please run: az login"
    exit 1
fi

# Basic tool checks
for tool in jq openssl; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    log_warn "Missing dependency: $tool. Please install it for full functionality."
  fi
done

# Verify subscription
CURRENT_SUB=$(az account show --query id -o tsv)
if [ "$CURRENT_SUB" != "$SUBSCRIPTION_ID" ]; then
    log_warn "Current subscription ($CURRENT_SUB) differs from configured ($SUBSCRIPTION_ID)"
    log_info "Setting subscription to $SUBSCRIPTION_ID..."
    az account set --subscription "$SUBSCRIPTION_ID"
fi

# Check required providers
log_info "Checking Azure resource providers..."
PROVIDERS=(
    "Microsoft.ContainerRegistry"
    "Microsoft.App"
    "Microsoft.KeyVault"
    "Microsoft.DBforPostgreSQL"
    "Microsoft.Cache"
    "Microsoft.CognitiveServices"
    "Microsoft.Storage"
    "Microsoft.OperationalInsights"
)

for provider in "${PROVIDERS[@]}"; do
    STATE=$(az provider show --namespace $provider --query "registrationState" -o tsv 2>/dev/null || echo "NotRegistered")
    if [ "$STATE" != "Registered" ]; then
        log_warn "Provider $provider is not registered. Registering..."
        az provider register --namespace $provider --wait
        log_info "Provider $provider registered successfully"
    else
        log_info "✓ Provider $provider is already registered"
    fi
done

log_info "Validation completed successfully!"
