# Infrastructure & Deployment Guide

This document describes the two-phase approach for managing the Narada application: **Infrastructure Management** and **Application Deployment**.

## 🏗️ Phase 1: Infrastructure Setup

Infrastructure is managed **separately** from application deployment using dedicated scripts.

### Quick Start

```bash
cd infrastructure
./setup.sh
```

This creates all Azure resources needed:
- Resource Group
- Container Registry
- Key Vault with secrets
- Container Apps Environment
- Container Apps (backend & frontend)
- PostgreSQL with pgvector
- Azure Cache for Redis
- Azure OpenAI with models
- Storage Account
- Service Principal for Azure DevOps

### What Gets Created

The infrastructure scripts create a complete environment:

| Resource | Name Pattern | Example |
|----------|--------------|---------|
| Resource Group | `rg-narada-prod-weu` | rg-narada-prod-weu |
| Container Registry | `acrnaradaprodweu` | acrnaradaprodweu |
| Key Vault | `kv-narada-prod-weu` | kv-narada-prod-weu |
| Container Apps Env | `caenv-narada-prod-weu` | caenv-narada-prod-weu |
| Backend App | `ca-narada-backend-prod-weu` | ca-narada-backend-prod-weu |
| Frontend App | `ca-narada-frontend-prod-weu` | ca-narada-frontend-prod-weu |
| PostgreSQL | `pg-narada-prod-weu` | pg-narada-prod-weu |
| Redis | `redis-narada-prod-weu` | redis-narada-prod-weu |
| OpenAI | `oai-narada-prod-weu` | oai-narada-prod-weu |
| Storage Account | `stnaradaprodweu` | stnaradaprodweu |

### Environment Agnostic Setup

The scripts are designed to be environment-agnostic:

1. **Configure** your environment in `infrastructure/config/env.sh`
2. **Run** `./setup.sh` - it creates everything needed
3. **Service Principal** is created automatically for Azure DevOps
4. **Credentials** are stored in Key Vault for pipeline access

### Running Individual Scripts

```bash
cd infrastructure

# Run individual scripts if needed
bash scripts/00-validate.sh         # Validate prerequisites
bash scripts/01-resource-group.sh   # Create resource group
bash scripts/02-core-resources.sh   # ACR, Key Vault, Storage
bash scripts/03-container-apps.sh   # Container Apps environment
bash scripts/04-database.sh         # PostgreSQL setup
bash scripts/05-redis.sh            # Redis cache
bash scripts/06-ai-services.sh      # Azure OpenAI
bash scripts/07-secrets.sh          # Populate Key Vault
bash scripts/08-permissions.sh      # Role assignments
```

## 🚀 Phase 2: Application Deployment

Application deployment is handled by **Azure DevOps Pipeline** that focuses purely on:
- Building Docker images
- Pushing to Container Registry
- Updating Container Apps
- Health checks

### Pipeline Configuration

The pipeline (`azure-pipelines.yml`) reads configuration from:

1. **Key Vault secrets** (created by infrastructure scripts)
2. **Azure resources** (created by infrastructure scripts)
3. **Pipeline variables** (should match infrastructure config)

### Key Pipeline Variables

Update these in `azure-pipelines.yml` to match your setup:

```yaml
variables:
  azureSubscription: 'your-service-connection-name'
  resourceGroupName: 'rg-narada-prod-weu'
  containerRegistryName: 'acrnaradaprodweu'
  keyVaultName: 'kv-narada-prod-weu'
  backendAppName: 'ca-narada-backend-prod-weu'
  frontendAppName: 'ca-narada-frontend-prod-weu'
```

### Service Connection Setup

Create an Azure DevOps Service Connection using the Service Principal created by infrastructure scripts:

1. Go to **Project Settings** → **Service connections**
2. Create **Azure Resource Manager** connection
3. Use **Service principal (manual)**
4. Use credentials from Key Vault:
   - App ID: From secret `sp-app-id`
   - Password: From secret `sp-password` (if available)
   - Tenant: From secret `sp-tenant` (if available)

## 🔄 Workflow Summary

### For New Environments

```bash
# 1. Setup infrastructure
cd infrastructure
cp config/env.example.sh config/env.sh
# Edit config/env.sh with your values
./setup.sh

# 2. Configure Azure DevOps
# - Create Service Connection with SP credentials
# - Update pipeline variables
# - Run pipeline

# 3. Access your application
# URLs will be displayed after deployment
```

### For Development

```bash
# Infrastructure changes
cd infrastructure
./setup.sh  # Idempotent - safe to run anytime

# Application changes
git push    # Triggers Azure DevOps pipeline automatically
```

## 🔧 Key Benefits

### Separation of Concerns
- **Infrastructure** = Long-lived, changes rarely
- **Application** = Changes frequently, fast deployment

### Environment Agnostic
- Run `./setup.sh` in any subscription/region
- Pipeline automatically adapts to infrastructure

### Security
- Service Principal with minimal required permissions
- Secrets managed in Key Vault
- No hardcoded credentials

### Reliability
- Idempotent infrastructure scripts
- Health checks in deployment
- Rollback capabilities

## 🛠️ Troubleshooting

### Infrastructure Issues

```bash
# Check resource status
az resource list --resource-group "rg-narada-prod-weu" -o table

# Re-run specific scripts
bash scripts/08-permissions.sh  # Fix permission issues

# Check Key Vault secrets
az keyvault secret list --vault-name "kv-narada-prod-weu" -o table
```

### Pipeline Issues

1. **Service Connection**: Verify SP credentials in Key Vault
2. **Resource Names**: Ensure pipeline variables match actual resources
3. **Permissions**: Run `scripts/08-permissions.sh` to fix role assignments

### Application Issues

```bash
# Check Container App logs
az containerapp logs show \
  --name "ca-narada-backend-prod-weu" \
  --resource-group "rg-narada-prod-weu" \
  --follow

# Check health endpoint
curl https://ca-narada-backend-prod-weu.azurecontainerapps.io/health
```

## 📚 Next Steps

1. **Customize** `infrastructure/config/env.sh` for your environment
2. **Run** infrastructure setup: `./setup.sh`
3. **Configure** Azure DevOps Service Connection
4. **Update** pipeline variables to match your resources
5. **Deploy** by pushing code to trigger the pipeline