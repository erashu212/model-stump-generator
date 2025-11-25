#!/bin/bash

# Rebuild and restart the problem generator application
# This script is useful when you've updated dependencies in pyproject.toml

echo "🛑 Stopping all containers..."
docker-compose down

echo "🔨 Building images (this may take a few minutes)..."
docker-compose build --no-cache

echo "🚀 Starting all services..."
docker-compose up



