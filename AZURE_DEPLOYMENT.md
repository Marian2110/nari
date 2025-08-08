# Azure DevOps CI/CD Deployment pentru Narada Chatbot

Acest repository conține o aplicație completă cu frontend (Vue.js), backend (FastAPI), PostgreSQL și ChromaDB, deployată în Azure folosind Container Apps.

## 🏗️ Arhitectura Deployment-ului

- **Azure Container Apps**: Platformă de hosting pentru toate containerele
- **Azure Container Registry**: Pentru storage Docker images
- **Azure Key Vault**: Management securizat pentru secrets
- **Azure DevOps Pipelines**: CI/CD automat
- **Cost-effective**: Toate serviciile ruleaza ca containere (nu managed services)

## ✅ Ce este deja configurat

1. **Azure DevOps Project**: https://dev.azure.com/genAI-T2/narada-chatbot
2. **Variable Groups**:
   - `narada-secrets`: Pentru secrets din Key Vault
   - `azure-ai-config`: Configurații AI services
3. **Pipeline YAML**: `azure-pipelines.yml`
4. **Setup Script**: `setup-devops.sh`

## 🚀 Pașii pentru Deployment

### 1. Creează Service Connection (MANUAL - O SINGURĂ DATĂ)

**IMPORTANT**: Acest pas trebuie făcut manual în UI-ul Azure DevOps:

1. Mergi la: https://dev.azure.com/genAI-T2/narada-chatbot/_settings/adminservices
2. Click **"New service connection"** → **"Azure Resource Manager"**
3. **Authentication method**: Service principal (automatic)
4. **Scope level**: Subscription
5. **Subscription**: CEERDCACAZURE (2d09387a-a754-4ceb-b018-f32815d117cc)
6. **Resource group**: RG_ERDC_Gen_AI_Hackaton_Team2
7. **Service connection name**: `CEERDCACAZURE`
8. **Description**: Azure connection for Narada deployment
9. ✅ **Grant access permission to all pipelines**
10. ✅ **Grant access to all pipelines** (dacă este întrebat)

### 2. Creează Environment (MANUAL - O SINGURĂ DATĂ)

1. Mergi la: https://dev.azure.com/genAI-T2/narada-chatbot/_environments
2. Click **"New environment"**
3. **Name**: `narada-production`
4. **Description**: Production environment for Narada application
5. **Resource**: None (pentru început)
6. Click **"Create"**

### 3. Creează Pipeline (MANUAL - O SINGURĂ DATĂ)

1. Mergi la: https://dev.azure.com/genAI-T2/narada-chatbot/_build
2. Click **"New pipeline"**
3. **Where is your code?**: Azure Repos Git
4. **Select a repository**: narada-chatbot
5. **Configure your pipeline**: Existing Azure Pipelines YAML file
6. **Path**: `/azure-pipelines.yml`
7. Click **"Continue"**
8. Click **"Run"** pentru primul deployment

## 🤖 Ce face Pipeline-ul automat

### Build Stage:
- ✅ Creează Azure Container Registry
- ✅ Build Docker images pentru frontend și backend
- ✅ Push images în registry

### Deploy Stage:
- ✅ **Citește automat secrets din Azure AI Foundry/Cognitive Services**
- ✅ Creează Azure Key Vault și stochează secrets securizat
- ✅ Deployează PostgreSQL container
- ✅ Deployează ChromaDB container
- ✅ Deployează Backend API cu secrets injection
- ✅ Deployează Frontend
- ✅ Afișează URL-urile finale

## 🔐 Managementul Secrets-urilor

Pipeline-ul citește **AUTOMAT** din Azure:

### Cognitive Services (OpenAI):
```bash
# Pipeline găsește automat resursele OpenAI din resource group
az cognitiveservices account list --resource-group RG_ERDC_Gen_AI_Hackaton_Team2
```

### Secrets create automat în Key Vault:
- `azure-openai-api-key`: API key pentru chat completion
- `azure-openai-endpoint`: Endpoint pentru chat
- `azure-embedding-api-key`: API key pentru embeddings
- `azure-embedding-endpoint`: Endpoint pentru embeddings
- `azure-storage-connection`: Connection string pentru storage
- `postgres-user`, `postgres-password`, `postgres-db`: Database credentials

## 💰 Estimare Costuri (lunar)

- **Container Registry Basic**: ~$5
- **Container Apps Environment**: $0 (pay per use)
- **4 Container Apps (minimal resources)**:
  - PostgreSQL: 0.25 CPU, 0.5Gi RAM
  - ChromaDB: 0.25 CPU, 0.5Gi RAM  
  - Backend: 0.5 CPU, 1Gi RAM
  - Frontend: 0.25 CPU, 0.5Gi RAM
  - **Total**: ~$15-25/lună

**Cost total estimat: $20-30/lună**

## 🔄 Workflow de Development

1. **Faci modificări** în cod (frontend/backend)
2. **Push în repo**: `git push origin master`
3. **Pipeline se declanșează automat**
4. **Aplicația se updatează** în ~5-10 minute

## 📱 După Deployment

Pipeline-ul va afișa la final:
- **Frontend URL**: `https://narada-frontend.mangograss-4ae75c78.germanywestcentral.azurecontainerapps.io`
- **Backend API**: `https://narada-backend.mangograss-4ae75c78.germanywestcentral.azurecontainerapps.io`
- **Health check**: `https://narada-backend.mangograss-4ae75c78.germanywestcentral.azurecontainerapps.io/api/v1/health`

## 🛠️ Debugging și Logs

### Vezi logs pentru containers:
```bash
# Backend logs
az containerapp logs show --name narada-backend --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --follow

# Frontend logs  
az containerapp logs show --name narada-frontend --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --follow

# Database logs
az containerapp logs show --name narada-postgres --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --follow
```

### Vezi secrets din Key Vault:
```bash
# List all secrets (fără valori)
az keyvault secret list --vault-name narada-kv-XXXXX --output table

# Get specific secret (DOAR pentru debugging)
az keyvault secret show --vault-name narada-kv-XXXXX --name azure-openai-api-key --query value
```

## 🧹 Cleanup Resources

Pentru a șterge toate resursele create:
```bash
# Șterge Container Apps
az containerapp delete --name narada-frontend --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --yes
az containerapp delete --name narada-backend --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --yes
az containerapp delete --name narada-chroma --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --yes
az containerapp delete --name narada-postgres --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --yes

# Șterge Environment și Registry
az containerapp env delete --name narada-env-XXXXX --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --yes
az acr delete --name naradaregistryXXXXX --resource-group RG_ERDC_Gen_AI_Hackaton_Team2 --yes
az keyvault delete --name narada-kv-XXXXX --resource-group RG_ERDC_Gen_AI_Hackaton_Team2
```

## 📞 Support

Pentru probleme:
1. Verifică **Pipeline logs** în Azure DevOps
2. Verifică **Container logs** cu comenzile de mai sus
3. Verifică **Service Connection** și **Environment** în Azure DevOps UI
