# Azure DevOps Pipelines

This project uses **separated pipelines** for backend and frontend deployments, allowing independent deployment when only specific parts of the application change.

## 📋 **Pipeline Overview**

### **🔧 Backend Pipeline**: `azure-pipelines-backend.yml`
- **Triggers on**: Changes in `backend/` folder
- **Builds**: Backend Docker image with database connectivity
- **Deploys**: Backend Container App with all configurations
- **Health checks**: Verifies backend API is responding

### **🌐 Frontend Pipeline**: `azure-pipelines-frontend.yml`  
- **Triggers on**: Changes in `frontend/` folder
- **Requires**: Backend must be deployed and healthy first
- **Builds**: Frontend with correct backend URL injected at build-time
- **Deploys**: Frontend Container App
- **Integration tests**: Verifies frontend-backend connectivity

## 🚀 **Deployment Workflow**

### **First Time Setup**
1. **Deploy Infrastructure**: Run `./infrastructure/setup.sh`
2. **Deploy Backend**: Commit changes to `backend/` folder → triggers backend pipeline
3. **Deploy Frontend**: Commit changes to `frontend/` folder → triggers frontend pipeline

### **Daily Development**
- **Backend changes**: Only backend pipeline runs → Fast deployment
- **Frontend changes**: Only frontend pipeline runs → Frontend gets current backend URL
- **Both changes**: Both pipelines run independently

## 🔍 **Pipeline Features**

### **Backend Pipeline**
```yaml
# Triggers only on backend changes
paths:
  include:
    - backend/*
    - azure-pipelines-backend.yml
```

**Key stages:**
1. **Build**: Creates backend Docker image
2. **Deploy**: Updates Container App with new image + environment variables
3. **Health Check**: Verifies `/api/v1/health` endpoint
4. **Summary**: Provides deployment URLs

### **Frontend Pipeline** 
```yaml  
# Triggers only on frontend changes
paths:
  include:
    - frontend/*
    - azure-pipelines-frontend.yml
```

**Key stages:**
1. **Check Backend**: Verifies backend is deployed and healthy
2. **Build**: Creates frontend with `VITE_API_BASE_URL` injected at build-time
3. **Deploy**: Updates Container App with new frontend image
4. **Integration Test**: Verifies frontend can reach backend
5. **Summary**: Provides application URLs

## ⚡ **Benefits**

### **Performance**
- ✅ **Faster builds** - Only affected components rebuild
- ✅ **Parallel deployment** - Independent pipeline execution
- ✅ **Reduced resource usage** - No unnecessary builds

### **Reliability**  
- ✅ **Backend dependency check** - Frontend fails if backend not available
- ✅ **Integration testing** - Verifies frontend-backend connectivity
- ✅ **Build-time URL injection** - No runtime configuration needed

### **Development Experience**
- ✅ **Clear separation** - Backend and frontend teams can work independently
- ✅ **Predictable deployments** - Know exactly what will deploy
- ✅ **Better debugging** - Isolated pipeline failures

## 🔧 **Configuration**

Both pipelines use the same Azure DevOps Service Connection and infrastructure:

```yaml
variables:
  azureSubscription: 'narada-connection'
  resourceGroupName: 'rg-narada-prod-weu'  
  backendAppName: 'ca-narada-backend-prod-weu'
  frontendAppName: 'ca-narada-frontend-prod-weu'
```

## 📋 **Pipeline Management in Azure DevOps**

### **Setup New Pipelines**
1. **Azure DevOps** → **Pipelines** → **New pipeline**
2. **Choose**: Azure Repos Git
3. **Select**: Your repository
4. **Configure**: Existing Azure Pipelines YAML file
5. **Select**: `azure-pipelines-backend.yml` (then repeat for frontend)

### **Naming Convention**
- **Backend Pipeline**: `Narada - Backend`
- **Frontend Pipeline**: `Narada - Frontend`

## 🔄 **Migration from Combined Pipeline**

The original combined pipeline has been renamed to `azure-pipelines-combined-legacy.yml` for reference.

### **What Changed**
- ❌ **Old**: Single pipeline deployed both backend + frontend together
- ✅ **New**: Separate pipelines with path-based triggers
- ✅ **New**: Frontend gets backend URL at build-time (not runtime)
- ✅ **New**: Backend dependency validation for frontend

### **Legacy Pipeline**
The old combined pipeline is kept as `azure-pipelines-combined-legacy.yml` but should not be used for new deployments.

## 🚨 **Important Notes**

1. **First deployment**: Deploy backend before frontend
2. **Environment variables**: All configuration comes from Key Vault (created by infrastructure)
3. **Service Connection**: Must be named `narada-connection` in Azure DevOps
4. **Self-hosted agent**: Both pipelines use `pool: name: 'Default'`

## 🐛 **Troubleshooting**

### **Frontend Pipeline Fails with "Backend not found"**
- **Solution**: Deploy backend first using backend pipeline
- **Check**: Backend Container App exists and is healthy

### **Frontend shows "localhost:8080" in production**
- **Solution**: Verify frontend pipeline uses `--build-arg VITE_API_BASE_URL`
- **Check**: Frontend build logs show correct backend URL injection

### **Integration test fails**
- **Solution**: Verify backend health endpoint `/api/v1/health` is responding
- **Check**: Backend and frontend are in same Azure region

---

**📚 For more details, see:**
- Infrastructure setup: `INFRASTRUCTURE.md`
- Development guide: `WARP.md`