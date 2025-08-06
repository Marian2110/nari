# 🎓 Narada Chatbot

Asistent educațional inteligent cu suport pentru RAG (Retrieval-Augmented Generation) și chat interactiv.

## 🚀 Stack Tehnologic

### Backend
- **FastAPI** - API REST modern
- **PostgreSQL** - Baza de date principală  
- **ChromaDB** - Vector database pentru RAG
- **LangChain** - Framework pentru LLM
- **Azure OpenAI** - Model de limbaj

### Frontend
- **Vue 3** + **TypeScript** - Framework reactive
- **Tailwind CSS** - Styling
- **Vite** - Build tool rapid
- **nginx** - Web server pentru producție

### Infrastructure
- **Docker** + **Docker Compose** - Containerizare
- **nginx** - Reverse proxy
- **PostgreSQL** - Persistență date
- **ChromaDB** - Vector storage

## 🛠️ Instalare și Rulare

### Prerequizite
- Docker & Docker Compose
- Git

### 1. Clonare și Setup

```bash
git clone <repository-url>
cd narada-monorepo
```

### 2. Configurare Environment Variables

Copiază și configurează fișierul `.env` în directorul `backend/`:

```bash
cp backend/.env.example backend/.env
# Editează backend/.env cu valorile tale Azure OpenAI
```

### 3. Rulare Completă

```bash
# Pornește toate serviciile
docker-compose up -d

# Verifică statusul
docker-compose ps

# Vezi logurile
docker-compose logs -f
```

### 4. Accesare Aplicația

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8080
- **API Docs**: http://localhost:8080/docs
- **PostgreSQL**: localhost:5433
- **ChromaDB**: http://localhost:8001

## 📋 Comenzi Utile

```bash
# Pornire servicii
docker-compose up -d

# Oprire servicii
docker-compose down

# Rebuild complet
docker-compose down && docker-compose build --no-cache && docker-compose up -d

# Urmărire loguri
docker-compose logs -f [service_name]

# Restart serviciu specific
docker-compose restart [service_name]

# Curățare completă (inclusiv volume)
docker-compose down -v
```

## 🏥 Health Checks

Toate serviciile au health checks configurate:

- **postgres**: Verificare conexiune DB
- **chroma**: Verificare API heartbeat  
- **backend**: Verificare endpoint `/api/v1/health`
- **frontend**: Verificare nginx `/health`

## 📊 Servicii și Porturi

| Serviciu  | Port Intern | Port Extern | Descriere |
|-----------|-------------|-------------|-----------|
| postgres  | 5432        | 5433        | PostgreSQL Database |
| chroma    | 8000        | 8001        | ChromaDB Vector DB |
| backend   | 8080        | 8080        | FastAPI Backend |
| frontend  | 80          | 3000        | Vue.js + nginx |

## 🔧 Dezvoltare

### Backend Development
```bash
cd backend
python -m venv venv
source venv/bin/activate  # sau `venv\Scripts\activate` pe Windows
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

### Frontend Development
```bash
cd frontend
npm install
npm run dev
```

## 🐳 Docker Services

### Service Dependencies
```
frontend → backend → (postgres, chroma)
```

Serviciile sunt configurate cu `depends_on` și `condition: service_healthy` pentru startup orchestrat.

## 📝 Logs și Debugging

```bash
# Toate serviciile
docker-compose logs -f

# Backend specific
docker-compose logs -f backend

# Ultimele 50 linii
docker-compose logs --tail=50 backend

# Follow specific service
docker-compose logs -f postgres chroma
```

## 🔒 Securitate

- Credentiale în `.env` files
- Network isolation prin Docker networks
- Health checks pentru toate serviciile
- Volume mounting pentru persistență

## 🚀 Deployment

Pentru production, actualizează:
1. Environment variables în `.env`
2. SSL/TLS în nginx config
3. Resource limits în docker-compose
4. Backup strategy pentru volumes

## 📚 Documentație API

Accesează documentația interactivă:
- **Swagger UI**: http://localhost:8080/docs
- **ReDoc**: http://localhost:8080/redoc
