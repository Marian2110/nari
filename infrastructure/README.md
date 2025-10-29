# Narada Infrastructure Setup

Automated Azure infrastructure provisioning scripts for the Narada application. Creates all required resources with a single command.

## 📊 Overview

These scripts automate the **Phase 1: Infrastructure Setup** of the Narada deployment process. They create a complete Azure environment ready for application deployment via Azure DevOps Pipelines.

**What this does:**
- Creates all Azure resources (Container Registry, Key Vault, PostgreSQL, Redis, etc.)
- Configures networking and security
- Sets up service principals for CI/CD
- Stores all secrets in Key Vault
- Generates credentials for Azure DevOps

**What this doesn't do:**
- Application deployment (handled by `azure-pipelines.yml`)
- Application updates (handled by CI/CD pipeline)

## ✅ Prerequisites

### Required
- **Azure CLI** installed and logged in
- **Active Azure subscription** with appropriate permissions
- **Contributor or Owner** role on subscription/resource group
- **Bash shell** (Linux, macOS, WSL, or Git Bash on Windows)

### Check Prerequisites

```bash
# Check Azure CLI installation
az --version

# Login to Azure
az login

# List your subscriptions
az account list --output table

# Set active subscription
az account set --subscription "<SUBSCRIPTION_ID>"
```

## 🚀 Quick Start

### 1. Configure Environment

Edit the configuration file with your details:

```bash
cd infrastructure
nano config/env.sh  # or use your preferred editor
```

**Required settings:**
```bash
# Azure subscription ID (get from: az account show)
SUBSCRIPTION_ID="your-subscription-id-here"

# Other settings have sensible defaults but can be customized
RESOURCE_GROUP="rg-narada-prod-gwc"
LOCATION="germanywestcentral"
# ... see config/env.sh for all options
```

### 2. Run Setup

```bash
# Make scripts executable
chmod +x setup.sh
chmod +x scripts/*.sh

# Run the complete setup
./setup.sh
```

**Estimated time:** 15-20 minutes

### 3. Configure Azure DevOps

**⚠️ IMPORTANT: Setup Self-Hosted Agent First**

Before proceeding, you must have a self-hosted Azure DevOps agent running:
📖 **[Self-Hosted Agent Setup Guide](../docs/AZURE_DEVOPS_AGENT_SETUP.md)**

After infrastructure setup completes:

1. **Copy the generated service principal credentials** from the output
2. **Create Azure DevOps Service Connection:**
   - Go to Project Settings → Service Connections
   - New Service Connection → Azure Resource Manager
   - Use the generated App ID, Tenant ID, and Client Secret
3. **Configure the pipeline** to use the service connection

See [DEPLOYMENT.md](../DEPLOYMENT.md) for detailed Azure DevOps setup.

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

## 📝 Script Structure

```
infrastructure/
├── setup.sh                    # Main orchestrator script
├── config/
│   └── env.sh                 # Environment configuration
└── scripts/                   # Individual provisioning scripts
    ├── 00-validate.sh         # Validates prerequisites and config
    ├── 01-resource-group.sh   # Creates resource group
    ├── 02-core-resources.sh   # ACR, Key Vault, Storage Account
    ├── 03-container-apps.sh   # Container Apps Environment + Apps
    ├── 04-database.sh         # PostgreSQL Flexible Server + pgvector
    ├── 05-redis.sh            # Azure Cache for Redis
    ├── 06-ai-services.sh      # Azure OpenAI + Content Safety
    ├── 07-secrets.sh          # Populate Key Vault with secrets
    └── 08-permissions.sh      # Service Principal + Role assignments
```

### Script Details

#### `00-validate.sh`
**Purpose:** Pre-flight checks before provisioning

**Checks:**
- Azure CLI installation and version
- Active Azure login
- Subscription access
- Required environment variables
- Provider registrations

**Run standalone:**
```bash
bash scripts/00-validate.sh
```

#### `01-resource-group.sh`
**Purpose:** Create resource group with tags

**Creates:**
- Resource Group in specified region
- Tags for environment, project, managed-by

**Idempotent:** Safe to re-run

#### `02-core-resources.sh`
**Purpose:** Core infrastructure components

**Creates:**
- **Azure Container Registry** (ACR) - For Docker images
  - Basic SKU for cost efficiency
  - Admin user enabled for pipeline access
- **Azure Key Vault** - Secrets management
  - Soft-delete and purge protection
  - Role-based access control
- **Azure Storage Account** - File/blob storage
  - Standard LRS
  - Containers: `documents`, `uploads`

**Idempotent:** Checks existence before creation

#### `03-container-apps.sh`
**Purpose:** Container hosting platform

**Creates:**
- **Container Apps Environment** - Isolated hosting env
  - Log Analytics workspace for monitoring
  - Virtual network integration (optional)
- **Backend Container App**
  - Ingress enabled (external, port 8080)
  - Min/max replicas: 1/3
  - CPU: 0.5, Memory: 1.0Gi
- **Frontend Container App**
  - Ingress enabled (external, port 80)
  - Min/max replicas: 1/3
  - CPU: 0.25, Memory: 0.5Gi

**Note:** Initial deployment uses placeholder images. CI/CD pipeline updates with real images.

#### `04-database.sh`
**Purpose:** PostgreSQL database with vector extension

**Creates:**
- **PostgreSQL Flexible Server**
  - Version: 15
  - SKU: Burstable B1ms (1 vCore, 2GB RAM)
  - Storage: 32GB with auto-grow
  - High availability: Disabled (can enable for prod)
- **Database:** `narada_sessions`
- **pgvector extension** enabled
- **Firewall rules** for Azure services

**Post-creation:**
- Stores admin credentials in Key Vault
- Configures connection string

#### `05-redis.sh`
**Purpose:** Caching layer

**Creates:**
- **Azure Cache for Redis**
  - Basic C0 (250MB) for cost efficiency
  - Can upgrade to Standard for production
  - TLS 1.2 enforced
  - Non-clustered mode

**Post-creation:**
- Retrieves access keys
- Stores in Key Vault

#### `06-ai-services.sh`
**Purpose:** AI/ML services

**Creates:**
- **Azure OpenAI Service**
  - S0 SKU (standard)
  - GPT-4 deployment for chat
  - text-embedding-ada-002 for embeddings
- **Azure AI Content Safety** (optional)
  - Text moderation
  - S0 SKU

**Post-creation:**
- Stores API keys and endpoints in Key Vault
- Waits for deployment completion

**Note:** Requires OpenAI access in subscription. Request at portal.azure.com if needed.

#### `07-secrets.sh`
**Purpose:** Centralize secrets in Key Vault

**Stores:**
- PostgreSQL connection string
- Redis connection string and keys
- Azure OpenAI API keys and endpoints
- Storage account connection string
- Container Registry credentials
- Content Safety API keys

**Security:**
- All secrets encrypted at rest
- Access controlled via RBAC
- Audit logging enabled

#### `08-permissions.sh`
**Purpose:** Service principal for CI/CD

**Creates:**
- **Service Principal** for Azure DevOps
- **Role Assignments:**
  - Contributor on Resource Group
  - AcrPush on Container Registry
  - Key Vault Secrets User on Key Vault

**Outputs:**
- App ID (Client ID)
- Tenant ID
- Client Secret
- Instructions for Azure DevOps setup

**Important:** Save these credentials securely!

## 🔧 Individual Script Execution

Scripts are designed to run independently for debugging or partial setup:

```bash
# Source configuration first
source config/env.sh

# Then run individual scripts
bash scripts/00-validate.sh
bash scripts/01-resource-group.sh
bash scripts/04-database.sh
# ... etc
```

**Important:** Always source `config/env.sh` first to load environment variables.

### Use Cases

**Validate configuration without changes:**
```bash
source config/env.sh && bash scripts/00-validate.sh
```

**Re-create just the database:**
```bash
source config/env.sh
az postgres flexible-server delete --resource-group $RESOURCE_GROUP --name $POSTGRES_SERVER_NAME --yes
bash scripts/04-database.sh
```

**Update Key Vault secrets:**
```bash
source config/env.sh && bash scripts/07-secrets.sh
```

## 🐛 Troubleshooting

### Provider Not Registered

**Error:** `The subscription is not registered to use namespace 'Microsoft.App'`

**Solution:**
```bash
# Register required providers (requires Owner role)
az provider register --namespace Microsoft.App --wait
az provider register --namespace Microsoft.OperationalInsights --wait
az provider register --namespace Microsoft.CognitiveServices --wait

# Check registration status
az provider show --namespace Microsoft.App --query "registrationState"
```

### Key Vault Access Denied

**Error:** `The user does not have secrets management permissions`

**Solution:**
```bash
# Get your user ID
USER_ID=$(az ad signed-in-user show --query id -o tsv)

# Assign Key Vault Secrets Officer role
az role assignment create \
  --assignee $USER_ID \
  --role "Key Vault Secrets Officer" \
  --scope /subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.KeyVault/vaults/$KEYVAULT_NAME
```

### PostgreSQL Provisioning Timeout

**Error:** `Provisioning timed out`

**Solution:**
```bash
# Check PostgreSQL status in portal
az postgres flexible-server show \
  --resource-group $RESOURCE_GROUP \
  --name $POSTGRES_SERVER_NAME

# Delete and retry if in failed state
az postgres flexible-server delete \
  --resource-group $RESOURCE_GROUP \
  --name $POSTGRES_SERVER_NAME \
  --yes

bash scripts/04-database.sh
```

### Redis Creation Failed

**Error:** `Redis cache with name already exists`

**Solution:** Redis names are globally unique. Change `REDIS_CACHE_NAME` in `config/env.sh`.

### OpenAI Access Denied

**Error:** `Azure OpenAI is not available in your subscription`

**Solution:**
1. Request access at https://aka.ms/oai/access
2. Wait for approval (usually 1-2 business days)
3. Re-run `scripts/06-ai-services.sh`

### Service Principal Creation Failed

**Error:** `Insufficient privileges to complete the operation`

**Solution:** Requires Application Administrator role in Azure AD.

```bash
# Alternative: Create manually in Azure Portal
# 1. Azure Active Directory → App registrations → New registration
# 2. Certificates & secrets → New client secret
# 3. Copy App ID, Tenant ID, Secret
# 4. Assign roles via IAM in portal
```

### Resource Already Exists

**Error:** `ResourceExistsError`

**Solution:** Scripts are **idempotent** - they check existence before creation. Safe to re-run.

```bash
# To force recreation, delete resource first:
az <resource-type> delete --resource-group $RESOURCE_GROUP --name $RESOURCE_NAME --yes

# Then re-run the script
bash scripts/XX-script-name.sh
```

## 🧹 Clean Up

### Delete All Resources

**Warning:** This deletes **everything** including data. Cannot be undone.

```bash
# Delete entire resource group
az group delete --name $RESOURCE_GROUP --yes --no-wait

# Check deletion status
az group show --name $RESOURCE_GROUP
```

### Delete Specific Resources

```bash
# Source config first
source config/env.sh

# Delete PostgreSQL
az postgres flexible-server delete \
  --resource-group $RESOURCE_GROUP \
  --name $POSTGRES_SERVER_NAME \
  --yes

# Delete Redis
az redis delete \
  --resource-group $RESOURCE_GROUP \
  --name $REDIS_CACHE_NAME \
  --yes

# Delete Container Apps
az containerapp delete \
  --resource-group $RESOURCE_GROUP \
  --name $CONTAINER_APP_BACKEND_NAME \
  --yes
```

## 📋 Configuration Reference

### Environment Variables (`config/env.sh`)

| Variable | Default | Description |
|----------|---------|-------------|
| `SUBSCRIPTION_ID` | *Required* | Azure subscription ID |
| `RESOURCE_GROUP` | `rg-narada-prod-gwc` | Resource group name |
| `LOCATION` | `germanywestcentral` | Azure region |
| `CONTAINER_REGISTRY_NAME` | `acrnaradaprodgwc` | ACR name (globally unique) |
| `KEYVAULT_NAME` | `kv-narada-prod-gwc` | Key Vault name (globally unique) |
| `POSTGRES_SERVER_NAME` | `psql-narada-prod-gwc` | PostgreSQL server name (globally unique) |
| `REDIS_CACHE_NAME` | `redis-narada-prod-gwc` | Redis cache name (globally unique) |
| `OPENAI_ACCOUNT_NAME` | `oai-narada-prod-gwc` | Azure OpenAI account name |
| `STORAGE_ACCOUNT_NAME` | `stnaradaprodgwc` | Storage account name (globally unique) |
| `CONTAINER_APP_ENV_NAME` | `cae-narada-prod-gwc` | Container Apps environment |
| `CONTAINER_APP_BACKEND_NAME` | `ca-backend-narada-prod` | Backend app name |
| `CONTAINER_APP_FRONTEND_NAME` | `ca-frontend-narada-prod` | Frontend app name |

## 📚 Additional Resources

- [Main README](../README.md) - Overall project documentation
- [Backend README](../backend/README.md) - Backend API documentation

## ❓ FAQ

**Q: Can I use a different Azure region?**  
A: Yes, change `LOCATION` in `config/env.sh`. Check service availability: https://azure.microsoft.com/en-us/explore/global-infrastructure/products-by-region/

**Q: How do I enable high availability for PostgreSQL?**  
A: Edit `scripts/04-database.sh` and add `--high-availability Enabled --standby-availability-zone 2`

**Q: Can I use existing resources?**  
A: Yes, scripts check for existence. Set names in `config/env.sh` to match existing resources.

**Q: How long does setup take?**  
A: 15-20 minutes for full infrastructure provisioning.

**Q: What if I need to update configurations later?**  
A: Re-run specific scripts. Most resources support updates without recreation.

**Q: Is this production-ready?**  
A: The scripts create a solid foundation. For production, consider:
- Enable PostgreSQL High Availability
- Upgrade Redis to Standard tier
- Configure VNet integration
- Set up monitoring and alerts
- Implement backup strategies
- Review security settings
