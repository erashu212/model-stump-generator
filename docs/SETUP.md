# Setup Guide

## Quick Start with Docker

The easiest way to run the application is using Docker Compose:

### 1. Prerequisites

- Docker Desktop installed and running
- Gemini API key from [Google AI Studio](https://makersuite.google.com/app/apikey)
- Anthropic API key from [Anthropic Console](https://console.anthropic.com/)

### 2. Configuration

Create the environment file:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` with your API keys:

```env
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/problem_generator
REDIS_URL=redis://redis:6379/0
GEMINI_API_KEY=your_gemini_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
PROBLEMS_BASE_PATH=/app/problems
USERNAME=your-username
```

### 3. Start Services

```bash
docker-compose up -d
```

This will start:
- PostgreSQL (port 5432)
- Redis (port 6379)
- Backend API (port 8000)
- Celery Worker
- Frontend (port 5173)

### 4. Access the Application

- **Frontend**: http://localhost:5173
- **API Documentation**: http://localhost:8000/docs
- **API Health Check**: http://localhost:8000/health

### 5. Stop Services

```bash
docker-compose down
```

To also remove volumes (database data):

```bash
docker-compose down -v
```

---

## Local Development Setup

For development without Docker:

### Backend Setup

1. **Install UV** (if not already installed):

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

2. **Install Dependencies**:

```bash
cd backend
uv sync
```

3. **Setup PostgreSQL and Redis** (using Docker):

```bash
docker run -d --name postgres -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:16-alpine
docker run -d --name redis -p 6379:6379 redis:7-alpine
```

4. **Configure Environment**:

```bash
cp .env.example .env
# Edit .env with your settings
```

Update `DATABASE_URL` and `REDIS_URL` to point to localhost:

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/problem_generator
REDIS_URL=redis://localhost:6379/0
PROBLEMS_BASE_PATH=../problems
```

5. **Run Backend**:

```bash
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

6. **Run Celery Worker** (in a separate terminal):

```bash
cd backend
uv run celery -A app.tasks.celery_app worker --loglevel=info --concurrency=10
```

### Frontend Setup

1. **Install Dependencies**:

```bash
cd frontend
npm install
```

2. **Run Development Server**:

```bash
npm run dev
```

The frontend will be available at http://localhost:5173

---

## Testing the Application

### 1. Generate a Test Problem

1. Open http://localhost:5173
2. Set "Number of Problems" to 1
3. Click "Generate Problems"
4. You'll be redirected to the task monitor

### 2. Monitor Progress

The task monitor shows:
- Real-time progress
- Number of completed/failed problems
- Problem type breakdown

### 3. View Problems

1. Click "View Problems" or navigate to the Problems page
2. Filter by type or status
3. Click "View Details" to see:
   - Test results from Claude
   - Problem files
   - Metadata

### 4. Download Problem Files

From the problem details modal, you can download:
- `problem.txt` - Problem statement
- `src/main.py` - Solution
- `test.py` - Test cases
- `buggy.py` - (Self-repair only)
- `error.txt` - (Self-repair only)
- `metadata.json` - Problem metadata

---

## Troubleshooting

### Backend Issues

**Error: "Failed to connect to database"**
- Ensure PostgreSQL is running
- Check `DATABASE_URL` in `.env`
- Verify database credentials

**Error: "Failed to connect to Redis"**
- Ensure Redis is running
- Check `REDIS_URL` in `.env`

**Error: "Invalid API key"**
- Verify your Gemini and Anthropic API keys
- Ensure they're correctly set in `.env`

### Frontend Issues

**Error: "Network Error" or "Failed to fetch"**
- Ensure backend is running on port 8000
- Check CORS settings in backend
- Verify `VITE_API_URL` in frontend

### Celery Worker Issues

**Worker not processing tasks**
- Ensure Redis is running
- Check Celery logs for errors
- Verify worker is connected to Redis

**Tasks timing out**
- Increase `test_timeout_seconds` in config
- Check API rate limits
- Monitor worker logs

### Docker Issues

**Containers not starting**
```bash
docker-compose logs backend
docker-compose logs celery-worker
```

**Port conflicts**
- Ensure ports 5432, 6379, 8000, 5173 are available
- Modify port mappings in `docker-compose.yml` if needed

**Rebuild containers after code changes**
```bash
docker-compose up -d --build
```

---

## API Usage Examples

### Generate Problems

```bash
curl -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"count": 5, "code_gen_ratio": 0.5}'
```

### Check Task Status

```bash
curl http://localhost:8000/api/tasks/{task_id}
```

### List Problems

```bash
curl http://localhost:8000/api/problems
```

### Get Statistics

```bash
curl http://localhost:8000/api/stats
```

---

## Performance Tuning

### Increase Concurrent Workers

Edit `docker-compose.yml`:

```yaml
celery-worker:
  command: celery -A app.tasks.celery_app worker --loglevel=info --concurrency=20
```

### Adjust Test Timeout

Edit `backend/app/config.py`:

```python
test_timeout_seconds: int = 60  # Increase from 30 to 60 seconds
```

### Database Connection Pool

Edit `backend/app/database.py`:

```python
engine = create_engine(
    settings.database_url,
    pool_size=20,
    max_overflow=40
)
```

---

## Production Deployment

### Security Considerations

1. **Change default passwords** in `docker-compose.yml`
2. **Use environment variables** for sensitive data
3. **Enable HTTPS** with a reverse proxy (nginx/traefik)
4. **Set up firewall rules** to restrict access
5. **Use secrets management** (e.g., Docker secrets, Vault)

### Scaling

1. **Horizontal scaling**: Run multiple Celery workers
2. **Database**: Use managed PostgreSQL (AWS RDS, Google Cloud SQL)
3. **Redis**: Use managed Redis (AWS ElastiCache, Redis Cloud)
4. **Load balancing**: Use nginx or cloud load balancers

### Monitoring

1. **Celery Flower** for task monitoring:
```bash
uv run celery -A app.tasks.celery_app flower
```

2. **Application logs**: Configure structured logging
3. **Database monitoring**: Use pgAdmin or cloud monitoring
4. **API monitoring**: Use tools like Prometheus + Grafana

---

## Next Steps

1. **Customize problem generation**: Modify prompts in `gemini_service.py`
2. **Add more models**: Extend validation to test against multiple models
3. **Implement webhooks**: Get notified when tasks complete
4. **Add authentication**: Secure the API with JWT tokens
5. **Export problems**: Add bulk export functionality

For more information, see the main [README.md](README.md)

