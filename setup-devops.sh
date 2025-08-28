#!/bin/bash

# Script pentru configurarea Azure DevOps prerequisites
# CUSTOMIZATION REQUIRED: This script has environment-specific hardcoded values.
# Look for comments with "# CUSTOMIZE:" to find values you need to change.

set -e

# Azure DevOps Configuration
# CUSTOMIZE: Replace with your own Azure DevOps organization URL
DEVOPS_ORG_URL="https://dev.azure.com/genAI-T2"

# CUSTOMIZE: Replace with your own Azure DevOps project name
DEVOPS_PROJECT="narada-chatbot"

# CUSTOMIZE: Replace with your own Azure subscription ID
AZURE_SUBSCRIPTION_ID="2d09387a-a754-4ceb-b018-f32815d117cc"

# CUSTOMIZE: Replace with your own Azure subscription name
AZURE_SUBSCRIPTION_NAME="CEERDCACAZURE"

# CUSTOMIZE: Replace with your own resource group name
RESOURCE_GROUP="RG_ERDC_Gen_AI_Hackaton_Team2"

# CUSTOMIZE: Replace with your own Key Vault name
KEYVAULT_NAME="narada-kv-5"

# Colors for console output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}Setting up Azure DevOps CI/CD for ${DEVOPS_PROJECT}...${NC}"

# 1. Configure Azure DevOps CLI
echo -e "${YELLOW}Configuring Azure DevOps CLI...${NC}"
az devops configure --defaults organization=$DEVOPS_ORG_URL project=$DEVOPS_PROJECT

# 2. Login to Azure DevOps (if not already logged in)
echo -e "${YELLOW}Checking Azure DevOps login...${NC}"
if ! az devops project show --project $DEVOPS_PROJECT >/dev/null 2>&1; then
    echo "Please login to Azure DevOps:"
    az devops login
fi

# 3. Create Variable Groups
echo -e "${YELLOW}Creating Variable Groups...${NC}"

# Variable group for secrets (empty - will be populated from Key Vault)
echo "Creating narada-secrets variable group..."
if az pipelines variable-group list --group-name "narada-secrets" >/dev/null 2>&1; then
    echo "Variable group 'narada-secrets' already exists"
else
    az pipelines variable-group create \
      --name "narada-secrets" \
      --description "Narada application secrets managed from Key Vault" \
      --variables placeholder="will-be-replaced-from-keyvault" \
      --authorize true
fi

# Variable group for AI configuration
echo "Creating azure-ai-config variable group..."
if az pipelines variable-group list --group-name "azure-ai-config" >/dev/null 2>&1; then
    echo "Variable group 'azure-ai-config' already exists"
else
    az pipelines variable-group create \
      --name "azure-ai-config" \
      --description "Azure AI services configuration" \
      --variables \
        # CUSTOMIZE: Update these values with your own AI service configurations
        azureOpenAIApiVersion="2024-12-01-preview" \
        azureOpenAIDeploymentName="gpt-4.1-mini" \
        azureEmbeddingApiVersion="2024-02-01" \
        azureEmbeddingModelName="text-embedding-ada-002" \
        azureEmbeddingDeploymentName="text-embedding-ada-002" \
        azureStorageContainerName="documents" \
      --authorize true
fi

echo -e "${GREEN}Variable Groups created/verified${NC}"

# 4. Create Environment
echo -e "${YELLOW}Creating Deployment Environment...${NC}"
if az pipelines environment list --name "narada-production" >/dev/null 2>&1; then
    echo "Environment 'narada-production' already exists"
else
    az pipelines environment create \
      --name "narada-production" \
      --description "Production environment for Narada application"
fi

echo -e "${GREEN}Environment created/verified${NC}"

# 5. Check if Service Connection exists
echo -e "${YELLOW}Checking Service Connection...${NC}"
# CUSTOMIZE: Replace 'CEERDCACAZURE' with your desired service connection name
SERVICE_CONNECTIONS=$(az devops service-endpoint list --query "[?name=='CEERDCACAZURE']" --output json)
if [ "$(echo $SERVICE_CONNECTIONS | jq length)" -eq 0 ]; then
    echo -e "${RED} Service Connection 'CEERDCACAZURE' not found!${NC}"
    echo -e "\n${YELLOW}CREATE SERVICE CONNECTION MANUALLY:${NC}"
    echo "1. Go to: $DEVOPS_ORG_URL/$DEVOPS_PROJECT/_settings/adminservices"
    echo "2. Click 'New service connection' → 'Azure Resource Manager'"
    echo "3. Authentication method: Service principal (automatic)"
    echo "4. Scope level: Subscription"
    echo "5. Subscription: $AZURE_SUBSCRIPTION_NAME"
    echo "6. Resource group: $RESOURCE_GROUP"
    echo "7. Service connection name: CEERDCACAZURE"  # CUSTOMIZE: Match this with your pipeline config
    echo "8. Description: Azure connection for Narada deployment"
    echo "9. ✓ Grant access permission to all pipelines"
    echo "10. ✓ Grant access to all pipelines (if asked)"
else
    echo -e "${GREEN}Service Connection 'CEERDCACAZURE' found${NC}"  # CUSTOMIZE: Match this name
fi

# 5.1 Grant Key Vault RBAC to the service principal used by the Azure DevOps service connection
echo -e "${YELLOW}Granting Key Vault RBAC to service principal...${NC}"

# Ensure Azure CLI is logged in; if not, instruct the user
if ! az account show >/dev/null 2>&1; then
  echo -e "${YELLOW}Please login to Azure (az login) in this shell and re-run the script to grant RBAC.${NC}"
else
  # Try to read the service principal appId (clientId) from the service connection
  # CUSTOMIZE: Replace 'CEERDCACAZURE' with your service connection name
  SP_APP_ID=$(az devops service-endpoint list --query "[?name=='$AZURE_SUBSCRIPTION_NAME' || name=='CEERDCACAZURE'] | [0].authorization.parameters.serviceprincipalid" -o tsv 2>/dev/null || echo "")
  if [ -z "$SP_APP_ID" ]; then
    echo -e "${YELLOW}Could not determine service principal appId from service connection. Skipping RBAC grant.${NC}"
  else
    SP_OBJECT_ID=$(az ad sp show --id "$SP_APP_ID" --query id -o tsv 2>/dev/null || echo "")
    # CUSTOMIZE: This path contains your subscription ID, resource group, and Key Vault name
    VAULT_SCOPE="/subscriptions/$AZURE_SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.KeyVault/vaults/$KEYVAULT_NAME"

    if az keyvault show --name "$KEYVAULT_NAME" --resource-group "$RESOURCE_GROUP" >/dev/null 2>&1; then
      echo "Granting 'Key Vault Secrets User' and 'Key Vault Reader' on $VAULT_SCOPE to $SP_OBJECT_ID ($SP_APP_ID)"
      if [ -n "$SP_OBJECT_ID" ]; then
        az role assignment create --assignee-object-id "$SP_OBJECT_ID" --assignee-principal-type ServicePrincipal --role "Key Vault Secrets User" --scope "$VAULT_SCOPE" >/dev/null 2>&1 || true
        az role assignment create --assignee-object-id "$SP_OBJECT_ID" --assignee-principal-type ServicePrincipal --role "Key Vault Reader"       --scope "$VAULT_SCOPE" >/dev/null 2>&1 || true
      else
        az role assignment create --assignee "$SP_APP_ID" --role "Key Vault Secrets User" --scope "$VAULT_SCOPE" >/dev/null 2>&1 || true
        az role assignment create --assignee "$SP_APP_ID" --role "Key Vault Reader"       --scope "$VAULT_SCOPE" >/dev/null 2>&1 || true
      fi
      echo -e "${GREEN}RBAC granted (or already present).${NC}"
    else
      echo -e "${YELLOW}Key Vault $KEYVAULT_NAME not found in $RESOURCE_GROUP; skipping RBAC grant. Run this step after the vault exists.${NC}"
    fi
  fi
fi

# 6. Display summary
echo -e "\n${GREEN}Azure DevOps setup completed!${NC}"
echo -e "\n${YELLOW}Summary:${NC}"
echo -e "Organization: $DEVOPS_ORG_URL"
echo -e "Project: $DEVOPS_PROJECT"
echo -e "Variable Groups: narada-secrets, azure-ai-config"
echo -e "Environment: narada-production"
echo -e "Pipeline file: azure-pipelines.yml"

echo -e "\n${YELLOW}Next Steps:${NC}"
echo -e "1. Ensure Service Connection exists (see instructions above if needed)"
echo -e "2. Push code to Azure DevOps Repos:"
# CUSTOMIZE: Replace with your actual repository path
echo -e "   cd /your/local/path/to/narada-monorepo"
# CUSTOMIZE: Replace with your actual repository URL
echo -e "   git remote add origin $DEVOPS_ORG_URL/_git/$DEVOPS_PROJECT"
echo -e "   git add ."
echo -e "   git commit -m 'Add Azure DevOps CI/CD pipeline'"
echo -e "   git push origin main"

echo -e "\n3. Create Pipeline in Azure DevOps:"
# CUSTOMIZE: Replace with your actual Azure DevOps URL
echo -e "   • Go to: $DEVOPS_ORG_URL/$DEVOPS_PROJECT/_build"
echo -e "   • Click 'New pipeline'"
echo -e "   • Select 'Azure Repos Git' → $DEVOPS_PROJECT"
echo -e "   • Select 'Existing Azure Pipelines YAML file'"
echo -e "   • Path: /azure-pipelines.yml"
echo -e "   • Click 'Continue' → 'Run'"

echo -e "\n${GREEN}💡 Pipeline Features:${NC}"
echo -e "Auto-reads secrets from Azure AI Foundry"
echo -e "Builds Docker images"
echo -e "Deploys to Azure Container Apps"
echo -e "Cost-effective (containers only)"
echo -e "Secure secrets management"
