# Narada Deployment Guide

This document provides instructions for deploying the Narada application using either Docker Compose for local development or Azure DevOps for production deployment.

> **⚠️ IMPORTANT:** The current Azure DevOps pipeline configuration is **NOT ENVIRONMENT-AGNOSTIC**. It contains hardcoded resource names, organization names, and subscription details that are specific to the original deployment environment. You will need to modify these values for your own deployment, as detailed in the [Customizing Azure Pipeline](#customizing-azure-pipeline) section.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Deployment Options](#deployment-options)
  - [Option 1: Local Deployment with Docker Compose](#option-1-local-deployment-with-docker-compose)
  - [Option 2: Azure DevOps Pipeline Deployment](#option-2-azure-devops-pipeline-deployment)
- [Customizing Azure Pipeline](#customizing-azure-pipeline)
- [Manual Configuration Steps](#manual-configuration-steps)
- [Troubleshooting](#troubleshooting)
- [Environment Variables](#environment-variables)

## Prerequisites

Before deploying Narada, ensure you have the following:

### For Local Deployment
- Docker and Docker Compose installed
- At least 4GB of RAM available for containers
- Ports 3000, 5433, 6379, and 8080 available on your machine

### For Azure DevOps Deployment
- An Azure subscription
- Azure CLI installed and configured
- Access to Azure DevOps
- Permissions to create resources in the target Azure subscription
- Service Principal with appropriate permissions

## Deployment Options

### Option 1: Local Deployment with Docker Compose

Docker Compose provides a quick way to start all components locally for development or testing.

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd narada-monorepo
   ```

2. **Create environment file**:
   Create a `.env` file in the `backend` directory with the necessary environment variables. Use `.env.example` as a template if available.

3. **Start the application**:
   ```bash
   docker-compose up -d
   ```

4. **Verify deployment**:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8080/api/v1/health
   - Redis: localhost:6379
   - PostgreSQL: localhost:5433 (username: narada_user, password: narada_password)

5. **Stop the application**:
   ```bash
   docker-compose down
   ```

   To remove volumes (will delete all data):
   ```bash
   docker-compose down -v
   ```

### Option 2: Azure DevOps Pipeline Deployment

The Azure DevOps pipeline provides a more robust deployment method for production environments.

#### Step 1: Initial Setup

1. **Customize the pipeline for your environment**:
   Before proceeding, make sure to review and modify the `azure-pipelines.yml` file and `setup-devops.sh` script as described in the [Customizing Azure Pipeline](#customizing-azure-pipeline) section below.

2. **Configure Azure DevOps environment**:
   Run the setup script to create the necessary variable groups and environment:
   ```bash
   chmod +x setup-devops.sh
   ./setup-devops.sh
   ```

   > **Note**: This script will create variable groups, environments, and check for service connections, but some manual steps may still be required.

3. **Create Service Connection (if prompted)**:
   If the script indicates that the service connection is missing:
   - Go to your Azure DevOps project settings
   - Navigate to Service connections
   - Click 'New service connection' → 'Azure Resource Manager'
   - Authentication method: Service principal (automatic)
   - Scope level: Subscription
   - Select your subscription
   - Resource group: Your resource group name
   - Service connection name: Should match the name in your pipeline
   - Description: Azure connection for Narada deployment
   - ✓ Grant access permission to all pipelines

#### Step 2: Azure Resources Preparation

> **IMPORTANT**: Before running the pipeline, ensure these resources exist or the pipeline will attempt to create them:

1. **Resource Group**: Create or use an existing resource group in your preferred region
2. **Container Registry**: Create an Azure Container Registry or use an existing one
3. **Key Vault**: Create a Key Vault to store secrets
   - The Service Principal must have access to this Key Vault
4. **Container App Environment**: Set up a Container App Environment
5. **Database and Cache**: PostgreSQL and Redis should be provisioned

#### Step 3: Configure Pipeline

1. **Push code to your Azure DevOps Repos**:
   ```bash
   git remote add origin https://<your-org>@dev.azure.com/<your-org>/<your-project>/_git/<your-repo>
   git add .
   git commit -m 'Add Azure DevOps CI/CD pipeline'
   git push origin main
   ```

2. **Create Pipeline in Azure DevOps**:
   - Go to your Azure DevOps project
   - Click 'Pipelines' → 'New pipeline'
   - Select your Git repository
   - Select 'Existing Azure Pipelines YAML file'
   - Path: /azure-pipelines.yml
   - Click 'Continue' → 'Run'

3. **Monitor Deployment**:
   - The pipeline will:
     - Build Docker images for frontend and backend
     - Push images to the Azure Container Registry
     - Deploy container apps with the new images
     - Connect to existing PostgreSQL and Redis services

## Customizing Azure Pipeline

The current Azure DevOps pipeline configuration (`azure-pipelines.yml`) and setup script (`setup-devops.sh`) contain hardcoded values that need to be modified for your own environment. To make this easier, we've provided commented versions of these files:

- `azure-pipelines-commented.yml` - Pipeline with customization instructions
- `setup-devops-commented.sh` - Setup script with customization instructions

### How to use the commented files:

1. Copy the commented files to the main files:
   ```bash
   cp azure-pipelines-commented.yml azure-pipelines.yml
   cp setup-devops-commented.sh setup-devops.sh
   chmod +x setup-devops.sh
   ```

2. Edit both files and replace all values marked with `# CUSTOMIZE:` comments.

### Key values to change in `azure-pipelines.yml`:

```yaml
variables:
  # Azure Configuration
  azureSubscription: 'CEERDCACAZURE' # CUSTOMIZE: your service connection name
  resourceGroupName: 'RG_ERDC_Gen_AI_Hackaton_Team2' # CUSTOMIZE: your resource group
  location: 'germanywestcentral'  # CUSTOMIZE: your preferred Azure region
  
  # Container Apps Configuration
  containerRegistryName: 'naradaregistry4'  # CUSTOMIZE: your registry name
  containerAppEnvironment: 'narada-env-2'   # CUSTOMIZE: your environment name
  keyVaultName: 'narada-kv-5'              # CUSTOMIZE: your key vault name
```

### Key values to change in `setup-devops.sh`:

```bash
# Azure DevOps Configuration
DEVOPS_ORG_URL="https://dev.azure.com/genAI-T2" # CUSTOMIZE: your org URL
DEVOPS_PROJECT="narada-chatbot" # CUSTOMIZE: your project name
AZURE_SUBSCRIPTION_ID="2d09387a-a754-4ceb-b018-f32815d117cc" # CUSTOMIZE: your subscription ID
AZURE_SUBSCRIPTION_NAME="CEERDCACAZURE" # CUSTOMIZE: your subscription name
RESOURCE_GROUP="RG_ERDC_Gen_AI_Hackaton_Team2" # CUSTOMIZE: your resource group
KEYVAULT_NAME="narada-kv-5" # CUSTOMIZE: your key vault name
```

### 3. Key Vault Configuration:

Your Key Vault should contain the following secrets:
- `POSTGRES-CONNECTION-STRING` - PostgreSQL connection string
- `REDIS-CONNECTION-STRING` - Redis connection string 
- `AZURE-OPENAI-API-KEY` - Your Azure OpenAI API key
- `AZURE-OPENAI-ENDPOINT` - Your Azure OpenAI endpoint URL

### 4. Variable Groups:

Make sure to create these variable groups in your Azure DevOps project:
- `narada-secrets` - Will be linked to Key Vault
- `azure-ai-config` - For AI service configuration parameters

## Manual Configuration Steps

Several steps may need to be performed manually if the automated deployment encounters issues:

### 1. Key Vault Access

The Service Principal used by the Azure DevOps pipeline needs access to the Key Vault. Run:

```bash
az login
az role assignment create --assignee-object-id "<service-principal-object-id>" --assignee-principal-type ServicePrincipal --role "Key Vault Secrets User" --scope "/subscriptions/<your-subscription-id>/resourceGroups/<your-resource-group>/providers/Microsoft.KeyVault/vaults/<your-key-vault-name>"
az role assignment create --assignee-object-id "<service-principal-object-id>" --assignee-principal-type ServicePrincipal --role "Key Vault Reader" --scope "/subscriptions/<your-subscription-id>/resourceGroups/<your-resource-group>/providers/Microsoft.KeyVault/vaults/<your-key-vault-name>"
```

Replace the placeholders:
- `<your-subscription-id>` with your Azure subscription ID
- `<your-resource-group>` with your resource group name
- `<your-key-vault-name>` with your Key Vault name
- `<service-principal-object-id>` with the Object ID of your service principal (find this in Azure AD)

### 2. Network Connectivity

Ensure Container Apps can connect to PostgreSQL and Redis:

1. **PostgreSQL**: Enable "Allow Azure services" in the networking settings
2. **Redis**: Add the Container App Environment subnet to the allowed networks

### 3. Container Registry Access

Ensure the Container Registry allows pull access from Container Apps:

```bash
az role assignment create --assignee-object-id "<container-apps-managed-identity>" --assignee-principal-type ServicePrincipal --role "AcrPull" --scope "/subscriptions/<your-subscription-id>/resourceGroups/<your-resource-group>/providers/Microsoft.ContainerRegistry/registries/<your-registry-name>"
```

Replace the placeholders:
- `<your-subscription-id>` with your Azure subscription ID
- `<your-resource-group>` with your resource group name
- `<your-registry-name>` with your Container Registry name
- `<container-apps-managed-identity>` with the Object ID of your Container App's managed identity

## Troubleshooting

### Pipeline Issues

1. **Image Build Failures**
   - Check Docker build logs in the pipeline
   - Verify Docker files are valid

2. **Resource Access Issues**
   - Review service principal permissions
   - Check network configurations for PostgreSQL and Redis

3. **Container App Deployment Failures**
   - Validate environment variables
   - Check container health probes
   - Review container logs in Azure Portal

### Docker Compose Issues

1. **Container Start Failures**
   - Check container logs: `docker-compose logs <service-name>`
   - Verify port availability

2. **Database Connection Issues**
   - Ensure PostgreSQL is healthy: `docker-compose ps postgres`
   - Check connection strings in environment variables

## Environment Variables

The application requires environment variables to be set in a `.env` file in the backend directory. You can use the `.env.template` as a starting point.

### Core Application Settings
```
APP_NAME
DEBUG
UVICORN_RELOAD
```

### Azure OpenAI Settings
These can be configured to use any Azure OpenAI model deployment:
```
AZURE_OPENAI_API_KEY
AZURE_OPENAI_ENDPOINT
AZURE_OPENAI_API_VERSION
AZURE_OPENAI_DEPLOYMENT_NAME
```

### Azure OpenAI Embeddings Settings
```
AZURE_OPENAI_EMBEDDINGS_API_KEY
AZURE_OPENAI_EMBEDDINGS_ENDPOINT
AZURE_OPENAI_EMBEDDINGS_API_VERSION
AZURE_OPENAI_EMBEDDINGS_MODEL_NAME
AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME
```

### Database Configuration
For PostgreSQL configuration, only the DATABASE_URL is required:
```
DATABASE_URL
```

### Redis Cache Settings
For local development with Docker Compose:
```
REDIS_HOST
REDIS_PORT
REDIS_PASSWORD
REDIS_SSL
REDIS_DB
CACHE_TTL_SECONDS
```

For Azure Cache for Redis:
```
REDIS_HOST
REDIS_PORT
REDIS_PASSWORD
REDIS_SSL
REDIS_USERNAME
REDIS_DB
```

### Azure Storage Settings
```
AZURE_STORAGE_CONNECTION_STRING
AZURE_STORAGE_CONTAINER_NAME
```

### Query Rewriter Settings
```
QUERY_REWRITE_ENABLED
QUERY_REWRITE_MAX_HISTORY_TURNS
QUERY_REWRITE_TEMPERATURE
```

---

## Making Your Pipeline Environment-Agnostic

For a truly environment-agnostic pipeline, consider these best practices:

1. **Use Variable Groups for All Environment-Specific Values**:
   - Create separate variable groups for each environment (dev, staging, prod)
   - Reference these variables in your pipeline rather than hardcoding values

2. **Use Infrastructure as Code (IaC)**:
   - Create ARM templates or Terraform configs for your Azure resources
   - Store these in your repository and reference them in your pipeline
   - This allows consistent resource creation across environments

3. **Parameterize Your Pipeline**:
   - Use Azure DevOps pipeline parameters to select environments
   - Create a pipeline template that accepts these parameters
   - This allows reusing the same pipeline for different environments

4. **Use Azure Key Vault for Secrets Management**:
   - Store all secrets in Key Vault
   - Reference them in your pipeline using Key Vault tasks
   - This keeps sensitive information secure and separate from your code

## Notes for Future Improvements

1. Fully automate the Azure resource creation in the pipeline using ARM templates or Terraform
2. Add infrastructure-as-code templates for all Azure resources
3. Implement proper CI/CD environments (dev, staging, prod) with separate variable groups
4. Add automated testing in the pipeline before deployment
5. Implement database migration steps as part of the deployment
6. Create a truly environment-agnostic pipeline using the practices above
