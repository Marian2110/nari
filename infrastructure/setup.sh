#!/bin/bash
set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
echo -e "${CYAN}           Narada Infrastructure Setup Script${NC}"
echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
echo ""

# Check if config exists
if [ ! -f "config/env.sh" ]; then
    echo -e "${YELLOW}Config file not found. Creating from template...${NC}"
    cp config/env.example.sh config/env.sh
    echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${RED}  IMPORTANT: Please edit config/env.sh with your values${NC}"
    echo -e "${RED}  Required: SUBSCRIPTION_ID${NC}"
    echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    exit 1
fi

# Load configuration
source config/env.sh

# Check if Azure CLI is installed
if ! command -v az &> /dev/null; then
    echo -e "${RED}Azure CLI is not installed. Please install it first.${NC}"
    echo "Visit: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
    exit 1
fi

# Check if logged in
if ! az account show &>/dev/null; then
    echo -e "${YELLOW}Not logged in to Azure. Starting login process...${NC}"
    az login
fi

# Display configuration
echo -e "${MAGENTA}┌─────────────────────────────────────────────────────────┐${NC}"
echo -e "${MAGENTA}│                    Configuration                        │${NC}"
echo -e "${MAGENTA}├─────────────────────────────────────────────────────────┤${NC}"
echo -e "${MAGENTA}│${NC} Subscription ID: ${BLUE}$SUBSCRIPTION_ID${NC}"
echo -e "${MAGENTA}│${NC} Resource Group:  ${BLUE}$RESOURCE_GROUP${NC}"
echo -e "${MAGENTA}│${NC} Location:        ${BLUE}$LOCATION${NC}"
echo -e "${MAGENTA}│${NC} Environment:     ${BLUE}$ENVIRONMENT${NC}"
echo -e "${MAGENTA}└─────────────────────────────────────────────────────────┘${NC}"
echo ""

# Ask for confirmation
read -p "$(echo -e ${YELLOW}Continue with setup? [y/N]: ${NC})" -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Setup cancelled."
    exit 1
fi

echo ""
echo -e "${GREEN}Starting infrastructure setup...${NC}"
echo ""

# Run setup scripts in order
SCRIPTS=(
    "00-validate.sh"
    "01-resource-group.sh"
    "02-core-resources.sh"
    "03-container-apps.sh"
    "04-database.sh"
    "05-redis.sh"
    "06-ai-services.sh"
    "07-secrets.sh"
    "08-permissions.sh"
)

TOTAL_SCRIPTS=${#SCRIPTS[@]}
CURRENT_SCRIPT=0

for script in "${SCRIPTS[@]}"; do
    CURRENT_SCRIPT=$((CURRENT_SCRIPT + 1))
    echo ""
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${CYAN}  [$CURRENT_SCRIPT/$TOTAL_SCRIPTS] Running: $script${NC}"
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    
    bash "scripts/$script"
    if [ $? -ne 0 ]; then
        echo ""
        echo -e "${RED}✗ Script $script failed. Fix the issue and run again.${NC}"
        exit 1
    fi
done

echo ""
echo -e "${GREEN}═══════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}     ✓ Infrastructure setup completed successfully!${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════${NC}"
echo ""
echo -e "${MAGENTA}Next steps:${NC}"
echo -e "  1. ${BLUE}Configure Self-Hosted Agent in Azure DevOps:${NC}"
echo -e "     - Follow instructions in: ${CYAN}docs/AZURE_DEVOPS_AGENT_SETUP.md${NC}"
echo -e "     - Create agent pool 'Default' in Azure DevOps"
echo -e "     - Install and configure agent on your machine"
echo -e "  2. ${BLUE}Setup Azure DevOps Service Connection:${NC}"
echo -e "     - Use the generated Service Principal credentials above"
echo -e "     - Configure 'narada-connection' service connection"
echo -e "  3. ${BLUE}Build and Deploy:${NC}"
echo -e "     - Push code to trigger Azure DevOps pipelines"
echo -e "     - Pipelines will build Docker images and deploy to Container Apps"
echo -e "  4. ${BLUE}Access your applications:${NC}"
echo -e "     ${CYAN}• Frontend: https://${FRONTEND_APP_NAME}.azurecontainerapps.io${NC}"
echo -e "     ${CYAN}• Backend:  https://${BACKEND_APP_NAME}.azurecontainerapps.io${NC}"
echo ""
