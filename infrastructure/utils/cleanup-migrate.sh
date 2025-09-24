#!/bin/bash

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${YELLOW}═══════════════════════════════════════════════════════════${NC}"
echo -e "${YELLOW}     Cleanup and Migration Script${NC}"
echo -e "${YELLOW}═══════════════════════════════════════════════════════════${NC}"
echo ""

# Option 1: Delete old resources (Germany West Central)
echo -e "${RED}Option 1: Delete resources from Germany West Central${NC}"
echo "This will delete the resource group 'rg-narada-prod-gwc' and all its resources"
read -p "Do you want to delete the old resources? (y/n): " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Deleting resource group 'rg-narada-prod-gwc'..."
    az group delete --name "rg-narada-prod-gwc" --yes --no-wait
    echo -e "${GREEN}✓ Deletion initiated (running in background)${NC}"
fi