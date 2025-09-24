# Narada Infrastructure Setup

This folder contains scripts to automatically provision all required Azure resources for the Narada application.

## Prerequisites

- Azure CLI installed and configured
- An active Azure subscription
- Contributor or Owner role on the subscription/resource group

## Quick Start

1. **Configure your environment:**
   ```bash
   # Edit the configuration file
   nano config/env.sh  # Add your SUBSCRIPTION_ID
   ```

2. **Run the setup:**
   ```bash
   chmod +x setup.sh
   chmod +x scripts/*.sh
   ./setup.sh
   ```

## What Gets Created

- **Resource Group**: Container for all resources
- **Container Registry**: For Docker images
- **Key Vault**: For secure secrets management
- **Container Apps Environment**: Hosting environment
- **Container Apps**: Backend and Frontend applications
- **PostgreSQL Flexible Server**: Database with pgvector extension
- **Redis Cache**: For caching and sessions
- **Azure OpenAI**: AI services
- **Storage Account**: For file storage

## Scripts Structure

```
scripts/
├── 00-validate.sh       # Validates prerequisites
├── 01-resource-group.sh # Creates resource group
├── 02-core-resources.sh # ACR, KeyVault, Storage
├── 03-container-apps.sh # Container Apps environment
├── 04-database.sh       # PostgreSQL setup
├── 05-redis.sh          # Redis cache
├── 06-ai-services.sh    # Azure OpenAI
├── 07-secrets.sh        # Populate Key Vault
└── 08-permissions.sh    # Role assignments
```

## Individual Script Execution

You can run scripts individually for debugging:

```bash
# Just validate
bash scripts/00-validate.sh

# Just create database
bash scripts/04-database.sh
```

## Troubleshooting

### Provider Registration
If you see provider registration errors, run as subscription Owner:
```bash
az provider register --namespace Microsoft.App --wait
```

### Key Vault Access
If you have Key Vault access issues:
```bash
# Check your current identity
az ad signed-in-user show

# Manually assign role
az role assignment create \
  --assignee YOUR_USER_ID \
  --role "Key Vault Secrets Officer" \
  --scope /subscriptions/SUB_ID/resourceGroups/RG/providers/Microsoft.KeyVault/vaults/VAULT_NAME
```

### Resource Already Exists
The scripts are idempotent - they check if resources exist before creating them. You can safely re-run them.

## Clean Up

To delete all resources:
```bash
az group delete --name rg-narada-prod-gwc --yes --no-wait
```

## Support

For issues, check:
1. Azure Portal for resource status
2. Key Vault for stored secrets
3. Container Apps logs for application issues
