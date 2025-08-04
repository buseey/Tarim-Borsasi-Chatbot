# PostgreSQL Installation Guide

## macOS (using Homebrew)

### 1. Install PostgreSQL
```bash
# Install Homebrew if not installed
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install PostgreSQL
brew install postgresql@15

# Start PostgreSQL service
brew services start postgresql@15
```

### 2. Create Database and User
```bash
# Access PostgreSQL console
psql postgres

# In PostgreSQL console, run:
CREATE USER postgres WITH PASSWORD 'database-password';
CREATE DATABASE dbchatbot;
GRANT ALL PRIVILEGES ON DATABASE dbchatbot TO postgres;
\q
```

### 3. Verify Connection
```bash
# Test connection
psql -h localhost -p 5432 -U postgres -d dbchatbot
```

## Alternative: Use Docker

### 1. Install Docker Desktop
Download from: https://www.docker.com/products/docker-desktop/

### 2. Run PostgreSQL Container
```bash
# Create and run PostgreSQL container
docker run --name turib-postgres \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=database-password \
  -e POSTGRES_DB=dbchatbot \
  -p 5432:5432 \
  -d postgres:15

# Check if container is running
docker ps

# View logs
docker logs turib-postgres
```

### 3. Stop/Start Container
```bash
# Stop container
docker stop turib-postgres

# Start container
docker start turib-postgres

# Remove container (if needed)
docker rm turib-postgres
```

## Update .env File

Make sure your `root/.env` file has the correct credentials:
```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=dbchatbot
DB_USER=postgres
DB_PASSWORD=database-password
```

## Test Database Setup

After installation, run:
```bash
./setup_database.sh
```

This will:
1. Test the connection
2. Create necessary tables
3. Verify everything is working