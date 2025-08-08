#!/bin/bash

# Cleanup script pentru resursele duplicate create de pipeline-uri multiple
# Rulează acest script pentru a elimina resursele vechi și a păstra doar cele active

set -e

# Configurare
RESOURCE_GROUP="RG_ERDC_Gen_AI_Hackaton_Team2"
SUBSCRIPTION_ID="2d09387a-a754-4ceb-b018-f32815d117cc"

# Culori pentru output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${GREEN}🧹 Cleanup Azure Resources${NC}"
echo -e "${BLUE}Resource Group: $RESOURCE_GROUP${NC}"
echo "=================================================="

# Funcție pentru a afișa și confirma ștergerea
confirm_delete() {
    local resource_type=$1
    local resource_name=$2
    
    echo -e "${YELLOW}Found duplicate $resource_type:${NC} $resource_name"
    read -p "Delete this resource? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        return 0
    else
        return 1
    fi
}

# 1. Container Registries cleanup
echo -e "\n${BLUE}🐳 Checking Container Registries...${NC}"
REGISTRIES=$(az acr list --resource-group $RESOURCE_GROUP --query "[].name" --output tsv)

for registry in $REGISTRIES; do
    if [[ $registry =~ naradaregistry[0-9]+$ ]]; then
        # Nu șterge naradaregistry01 (cel curent)
        if [[ $registry != "naradaregistry01" ]]; then
            if confirm_delete "Container Registry" $registry; then
                echo "Deleting Container Registry: $registry"
                az acr delete --name $registry --resource-group $RESOURCE_GROUP --yes
                echo -e "${GREEN}✅ Deleted: $registry${NC}"
            fi
        else
            echo -e "${GREEN}✅ Keeping active registry: $registry${NC}"
        fi
    fi
done

# 2. Key Vaults cleanup
echo -e "\n${BLUE}🔐 Checking Key Vaults...${NC}"
KEY_VAULTS=$(az keyvault list --resource-group $RESOURCE_GROUP --query "[].name" --output tsv)

for vault in $KEY_VAULTS; do
    if [[ $vault =~ narada-kv-[0-9]+$ ]]; then
        # Nu șterge narada-kv-01 (cel curent)
        if [[ $vault != "narada-kv-01" ]]; then
            if confirm_delete "Key Vault" $vault; then
                echo "Deleting Key Vault: $vault"
                az keyvault delete --name $vault --resource-group $RESOURCE_GROUP
                # Purge din soft delete
                az keyvault purge --name $vault --location germanywestcentral
                echo -e "${GREEN}✅ Deleted and purged: $vault${NC}"
            fi
        else
            echo -e "${GREEN}✅ Keeping active Key Vault: $vault${NC}"
        fi
    fi
done

# 3. Container Apps Environments cleanup
echo -e "\n${BLUE}🌐 Checking Container Apps Environments...${NC}"
ENVIRONMENTS=$(az containerapp env list --resource-group $RESOURCE_GROUP --query "[].name" --output tsv)

for env in $ENVIRONMENTS; do
    if [[ $env =~ narada-env-[0-9]+$ ]]; then
        # Nu șterge narada-env-01 (cel curent)
        if [[ $env != "narada-env-01" ]]; then
            if confirm_delete "Container Apps Environment" $env; then
                echo "Deleting Container Apps Environment: $env"
                
                # Șterge mai întâi toate Container Apps din environment
                APPS=$(az containerapp list --resource-group $RESOURCE_GROUP --query "[?properties.managedEnvironmentId==\`/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.App/managedEnvironments/$env\`].name" --output tsv)
                
                for app in $APPS; do
                    echo "  Deleting Container App: $app"
                    az containerapp delete --name $app --resource-group $RESOURCE_GROUP --yes
                done
                
                # Șterge environment-ul
                az containerapp env delete --name $env --resource-group $RESOURCE_GROUP --yes
                echo -e "${GREEN}✅ Deleted environment: $env${NC}"
            fi
        else
            echo -e "${GREEN}✅ Keeping active environment: $env${NC}"
        fi
    fi
done

# 4. Log Analytics Workspaces cleanup
echo -e "\n${BLUE}📊 Checking Log Analytics Workspaces...${NC}"
WORKSPACES=$(az monitor log-analytics workspace list --resource-group $RESOURCE_GROUP --query "[].name" --output tsv)

for workspace in $WORKSPACES; do
    if [[ $workspace =~ workspace-enackatoneam2[a-zA-Z0-9]+$ ]]; then
        if confirm_delete "Log Analytics Workspace" $workspace; then
            echo "Deleting Log Analytics Workspace: $workspace"
            az monitor log-analytics workspace delete --name $workspace --resource-group $RESOURCE_GROUP --yes --force
            echo -e "${GREEN}✅ Deleted: $workspace${NC}"
        fi
    fi
done

# 5. Unused App Service Plans cleanup
echo -e "\n${BLUE}📋 Checking App Service Plans...${NC}"
APP_PLANS=$(az appservice plan list --resource-group $RESOURCE_GROUP --query "[].name" --output tsv)

for plan in $APP_PLANS; do
    if [[ $plan =~ ASP-RGERDCGenAIHackatonTeam2-[a-zA-Z0-9]+$ ]]; then
        # Verifică dacă planul este folosit
        APPS_COUNT=$(az webapp list --resource-group $RESOURCE_GROUP --query "[?appServicePlanId==\`/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.Web/serverfarms/$plan\`] | length(@)" --output tsv)
        
        if [[ $APPS_COUNT -eq 0 ]]; then
            if confirm_delete "Unused App Service Plan" $plan; then
                echo "Deleting App Service Plan: $plan"
                az appservice plan delete --name $plan --resource-group $RESOURCE_GROUP --yes
                echo -e "${GREEN}✅ Deleted unused plan: $plan${NC}"
            fi
        else
            echo -e "${YELLOW}⚠️  App Service Plan $plan is in use ($APPS_COUNT apps), skipping${NC}"
        fi
    fi
done

# 6. Afișare resurse active rămase
echo -e "\n${GREEN}📋 Active Resources Summary:${NC}"
echo "=================================================="

echo -e "${BLUE}Container Registries:${NC}"
az acr list --resource-group $RESOURCE_GROUP --query "[].name" --output table

echo -e "\n${BLUE}Key Vaults:${NC}"
az keyvault list --resource-group $RESOURCE_GROUP --query "[].name" --output table

echo -e "\n${BLUE}Container Apps Environments:${NC}"
az containerapp env list --resource-group $RESOURCE_GROUP --query "[].name" --output table

echo -e "\n${BLUE}Container Apps:${NC}"
az containerapp list --resource-group $RESOURCE_GROUP --query "[].name" --output table

echo -e "\n${GREEN}🎉 Cleanup completed!${NC}"
echo -e "${YELLOW}💡 Next steps:${NC}"
echo "1. Update your pipeline to use the fixed resource names (naradaregistry01, narada-kv-01, etc.)"
echo "2. Run a new pipeline deployment to verify everything works"
echo "3. Monitor costs to ensure duplicates are gone"
