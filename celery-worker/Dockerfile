FROM python:3.11-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy project files (context is already ./backend from docker-compose)
COPY pyproject.toml ./

# Install dependencies using uv
RUN uv pip install --system -r pyproject.toml

# Copy application code
COPY . .

# Create problems directory
RUN mkdir -p /app/problems

CMD ["celery", "-A", "app.tasks.celery_app", "worker", "--loglevel=info", "--concurrency=10"]

