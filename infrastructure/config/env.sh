#!/bin/bash
# Naming convention: all resources will have this prefix
export PROJECT="narada"
export ENVIRONMENT="prod"
export LOCATION_SHORT="weu"

# Azure Subscription & Resource Group
export SUBSCRIPTION_ID="4930ab8c-19c9-456c-937f-e652e5af0b75"
export RESOURCE_GROUP="rg-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"
export LOCATION="westeurope"

# Core Resources
export ACR_NAME="acr${PROJECT}${ENVIRONMENT}${LOCATION_SHORT}"
export KEYVAULT_NAME="kv-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"

# Container Apps
export CONTAINER_APP_ENV="caenv-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"
export BACKEND_APP_NAME="ca-${PROJECT}-backend-${ENVIRONMENT}-${LOCATION_SHORT}"
export FRONTEND_APP_NAME="ca-${PROJECT}-frontend-${ENVIRONMENT}-${LOCATION_SHORT}"

# Database
export POSTGRES_SERVER_NAME="pg-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"
export POSTGRES_ADMIN_USER="naradaadmin"
export POSTGRES_DB_NAME="naradadb"
export POSTGRES_SKU="Standard_B2ms"  # Burstable, 2 vCores

# Redis
export REDIS_NAME="redis-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"
export REDIS_SKU="Basic"  # Basic C0

# AI Services
export OPENAI_NAME="oai-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"
export OPENAI_DEPLOYMENT_NAME="gpt-4.1-mini"
export OPENAI_MODEL="gpt-4.1-mini"
export OPENAI_MODEL_VERSION="2025-04-14"
export OPENAI_SKU="S0"

# Content Safety Service
export CONTENT_SAFETY_NAME="cs-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"
export CONTENT_SAFETY_SKU="F0"  # Free tier

# Azure Translator Service
export TRANSLATOR_NAME="tr-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"
export TRANSLATOR_SKU="F0"  # Free tier (2M characters/month)

# Embeddings Model
export OPENAI_EMBEDDINGS_DEPLOYMENT_NAME="text-embedding-ada-002"
export OPENAI_EMBEDDINGS_MODEL="text-embedding-ada-002"
export OPENAI_EMBEDDINGS_MODEL_VERSION="2"

# Storage Account (for embeddings and files)
export STORAGE_ACCOUNT_NAME="st${PROJECT}${ENVIRONMENT}${LOCATION_SHORT}"

# Tags for all resources
export COMMON_TAGS="project=${PROJECT} environment=${ENVIRONMENT} managed-by=scripts"

# User-assigned Managed Identity (for Azure DevOps pipeline)
export MANAGED_IDENTITY_NAME="mi-${PROJECT}-${ENVIRONMENT}-${LOCATION_SHORT}"

# Azure DevOps Configuration
export AZURE_DEVOPS_ORG="org-narada"
export AZURE_DEVOPS_PROJECT="nari"
