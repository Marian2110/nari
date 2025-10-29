# Azure DevOps Self-Hosted Agent Setup

## Overview

Narada pipelines require a **self-hosted Azure DevOps agent** to run CI/CD operations. This agent must be configured locally on a machine that has access to the Azure subscription and can perform Docker operations.

## Why Self-Hosted Agent?

The pipelines use `pool: name: 'Default'` which requires:
- Access to Docker for building and pushing container images
- Ability to connect to Azure resources
- Persistent environment for caching and performance

## Prerequisites

### System Requirements
- **OS**: Windows, macOS, or Linux
- **RAM**: Minimum 8GB (recommended 16GB)
- **Storage**: Minimum 50GB free space
- **Network**: Stable internet connection to Azure

### Required Software
- **Docker Desktop** (or Docker Engine on Linux)
- **Azure CLI** (`az`)
- **Git**
- **.NET Core Runtime** (for the agent)

## Step-by-Step Setup

### 1. Install Prerequisites

#### On Windows:
```powershell
# Install Chocolatey (if not installed)
Set-ExecutionPolicy Bypass -Scope Process -Force; [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor 3072; iex ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))

# Install required software
choco install docker-desktop azure-cli git dotnet-runtime -y
```

#### On macOS:
```bash
# Install Homebrew (if not installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install required software
brew install docker azure-cli git dotnet
```

#### On Linux (Ubuntu/Debian):
```bash
# Update package index
sudo apt update

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Install Azure CLI
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Install Git and .NET
sudo apt install git-all dotnet-runtime-8.0 -y
```

### 2. Create Agent Pool in Azure DevOps

1. **Navigate to your Azure DevOps organization**: `https://dev.azure.com/genAI-T2`

2. **Go to Organization Settings**:
   - Click on "Organization settings" (bottom left)
   - Under "Pipelines" → "Agent pools"

3. **Create or Configure 'Default' Pool**:
   - If 'Default' pool exists, click on it
   - If not, click "Add pool" → "Self-hosted" → Name: "Default"

### 3. Download and Configure Agent

1. **In the 'Default' agent pool**:
   - Click "New agent"
   - Select your OS (Windows/macOS/Linux)
   - Download the agent package

2. **Extract and Configure** (example for Linux/macOS):
```bash
# Create agent directory
mkdir ~/azure-agent && cd ~/azure-agent

# Extract downloaded package
tar zxvf ~/Downloads/vsts-agent-*.tar.gz

# Configure the agent
./config.sh
```

3. **Agent Configuration Prompts**:
```
Server URL: https://dev.azure.com/genAI-T2
Authentication type: PAT (Personal Access Token)
Personal access token: [YOUR_PAT_TOKEN]
Agent pool: Default
Agent name: [YOUR_MACHINE_NAME]-agent
Work folder: _work
```

### 4. Create Personal Access Token (PAT)

1. **In Azure DevOps**:
   - Click your profile picture → "Personal access tokens"
   - Click "New Token"

2. **Token Configuration**:
   - **Name**: "Narada Self-Hosted Agent"
   - **Organization**: genAI-T2
   - **Scopes**: 
     - ✅ Agent Pools (read, manage)
     - ✅ Build (read, execute)
     - ✅ Release (read, write, execute, manage)
     - ✅ Service Connections (read, query, manage)

3. **Copy the token** and use it during agent configuration

### 5. Start the Agent

#### Interactive Mode (for testing):
```bash
./run.sh
```

#### As a Service (for production):

**Linux/macOS:**
```bash
sudo ./svc.sh install
sudo ./svc.sh start
```

**Windows (as Administrator):**
```powershell
.\config.cmd --service
```

### 6. Verify Agent is Running

1. **In Azure DevOps**:
   - Go to Organization Settings → Agent pools → Default
   - Your agent should appear as "Online"

2. **Test with a simple pipeline run**

## Azure Authentication

The agent needs access to your Azure subscription.

### Option 1: Service Principal (Recommended)

1. **Create Service Principal**:
```bash
az login
az account set --subscription <YOUR_SUBSCRIPTION_ID>

# Create service principal
az ad sp create-for-rbac --name "narada-pipeline-sp" \
  --role contributor \
  --scopes "/subscriptions/<YOUR_SUBSCRIPTION_ID>"
```

2. **Configure Service Connection in Azure DevOps**:
   - Project Settings → Service connections
   - New service connection → Azure Resource Manager
   - Service principal (manual)
   - Use the output from the previous command

### Option 2: Managed Identity (for Azure VMs)

If running the agent on an Azure VM, enable managed identity:
```bash
# Enable system managed identity
az vm identity assign --name <vm-name> --resource-group <rg-name>

# Assign contributor role
az role assignment create \
  --assignee <principal-id> \
  --role contributor \
  --scope "/subscriptions/<YOUR_SUBSCRIPTION_ID>"
```

## Agent Maintenance

### Update Agent
```bash
cd ~/azure-agent
./run.sh --once --update
```

### View Agent Logs
```bash
cd ~/azure-agent
tail -f _diag/Agent_*.log
```

### Restart Agent Service
```bash
# Linux/macOS
sudo ./svc.sh restart

# Windows
Restart-Service vstsagent.*
```

## Troubleshooting

### Common Issues

1. **Docker permission denied**:
```bash
sudo usermod -aG docker $USER
# Log out and log back in
```

2. **Agent offline**:
   - Check network connectivity
   - Verify PAT token hasn't expired
   - Check agent service status

3. **Pipeline fails with "No agent found"**:
   - Verify agent pool name is "Default"
   - Check agent is online in Azure DevOps
   - Ensure agent has required capabilities

### Required Agent Capabilities

The agent should automatically detect these capabilities:
- `docker` - Docker installation
- `azurecli` - Azure CLI
- `git` - Git version control
- `dotnet` - .NET runtime

### Verify Capabilities
```bash
# Check Docker
docker --version

# Check Azure CLI
az --version

# Check Git
git --version
```

## Security Considerations

1. **Run agent as dedicated user** (not root/administrator)
2. **Keep agent updated** regularly
3. **Monitor agent logs** for suspicious activity
4. **Use least-privilege service principal**
5. **Secure the PAT token** (store in secure location)

## Multiple Agents

For high availability, consider running multiple agents:

1. **Same machine**: Multiple agent instances
```bash
# Agent 1
mkdir ~/azure-agent-1 && cd ~/azure-agent-1
# Configure as "machine-agent-1"

# Agent 2  
mkdir ~/azure-agent-2 && cd ~/azure-agent-2
# Configure as "machine-agent-2"
```

2. **Different machines**: Distribute across multiple hosts

## Next Steps

After agent setup:
1. ✅ Agent running and online
2. ✅ Azure authentication configured
3. 🔄 Push code and run pipelines

---

For issues or questions, check the [Azure DevOps Agent documentation](https://docs.microsoft.com/en-us/azure/devops/pipelines/agents/v2-linux).