# 💰 Narada – Azure Cost Analysis (EUR/Month)

## 📊 Cost Estimates

| Component                             | 50 Users | 100 Users | 1,000 Users |
|---------------------------------------|----------|-----------|-------------|
| **Usage Cost**                        | €68      | €118      | €218        |
| **Data Maintenance & Storage**        | €26      | €65       | €250        |
| **Components & Interconnectivity**    | €15      | €19       | €33         |
| **Data Flow Maintenance**             | €2       | €4        | €48         |
| **Chat GPT-4 Cost (gpt-4.1-mini)**    | €0.12    | €1        | €5          |
| **TOTAL MONTHLY COST**                | **€112** | **€207**  | **€563**    |

***

## 🎯 Component Details

### Azure Container Apps
- Scales based on concurrent active users (not total user count)
- Free tier allowances significantly reduce costs

### PostgreSQL Flexible Server
- Stores both vector embeddings (pgvector) and user conversations

### Azure Cache for Redis
- Caching for improved RAG performance

### Azure OpenAI (gpt-4.1-mini)
- Input: $0.15 per 1 M tokens
- Output: $0.60 per 1 M tokens
- Embeddings: $0.10 per 1 M tokens (admin-only, periodic updates)
- Estimated usage:
  - 15–25 questions/user/month
  - Chat completion cost < €5/month at 1,000 users

### Azure Blob Storage
- Hot tier: €0.018 per GB/month
- 50 GB → €1; 1,000 GB → €9

### Azure Key Vault
- Typical cost: €1/month

### Azure Container Registry
- Basic tier: €5/month

### Azure DevOps
- Up to 5 users free

### Networking & Miscellaneous
- 2–4% of infrastructure costs
- €2 for 50 users; €10 for 1,000 users

***

## 💡 Cost Optimization Strategies

1. **Container Apps Free Tier:** Utilize 180 k vCPU-seconds and 360 k GiB-seconds free monthly  
2. **GPT-4.1-mini Model:** 60% cost reduction vs GPT-4 Turbo  
3. **Admin-Only Embedding Updates:** Embedding cost negligible (~€0.02/month)  
4. **Bursty Database Tier:** Start on burstable SKU, scale up as needed  
5. **Response Caching & Batching:** Reduce token usage by 30–50%  
6. **Reserved Instances:** 15–20% discount on long-term database use  

***

## 🚀 Recommendations

- Begin with minimal viable infrastructure and monitor usage  
- Scale database and compute only as real concurrency increases  
- Implement caching, batching, and off-peak job scheduling  
- Track cost metrics daily: token usage, compute hours, storage growth  
