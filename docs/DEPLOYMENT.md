# Deployment Guide

This guide covers deploying the HumanitarianGIS platform to production environments.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Local Development](#local-development)
- [Docker Deployment](#docker-deployment)
- [Manual Server Deployment](#manual-server-deployment)
- [Cloud Deployments](#cloud-deployments)
- [Database Setup](#database-setup)
- [Environment Configuration](#environment-configuration)
- [Reverse Proxy Setup](#reverse-proxy-setup)
- [SSL/TLS Configuration](#ssltls-configuration)
- [Monitoring and Logging](#monitoring-and-logging)
- [Backup and Recovery](#backup-and-recovery)
- [Performance Tuning](#performance-tuning)
- [Security Checklist](#security-checklist)

## Prerequisites

- Python 3.10+
- PostgreSQL 14+ with PostGIS 3.0+
- Nginx (for reverse proxy)
- SSL certificate (Let's Encrypt recommended)
- Minimum 2GB RAM, 2 CPU cores
- 20GB storage (more for large datasets)

## Local Development

### Quick Start

```bash
# Clone repository
git clone <repository-url>
cd humanitarian-gis/python-backend

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your settings

# Initialize database
psql -U postgres -d humanitarian_gis -f scripts/init_db.sql

# Run development server
uvicorn app.main:app --reload --port 8000
```

## Docker Deployment

### Dockerfile

Create `Dockerfile` in the project root:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libpq-dev \
    libgdal-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY app/ ./app/
COPY scripts/ ./scripts/

# Set environment
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Docker Compose

Create `docker-compose.yml`:

```yaml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://postgres:password@db:5432/humanitarian_gis
    depends_on:
      - db
    volumes:
      - ./data:/app/data
      - ./exports:/app/exports
    restart: unless-stopped

  db:
    image: postgis/postgis:14-3.2
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=password
      - POSTGRES_DB=humanitarian_gis
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./scripts/init_db.sql:/docker-entrypoint-initdb.d/init.sql
    ports:
      - "5432:5432"
    restart: unless-stopped

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    depends_on:
      - api
    restart: unless-stopped

volumes:
  pgdata:
```

### Run Docker Deployment

```bash
# Build and start
docker-compose up -d --build

# View logs
docker-compose logs -f api

# Stop services
docker-compose down
```

## Manual Server Deployment

### 1. System Setup (Ubuntu 22.04)

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install dependencies
sudo apt install -y python3.11 python3.11-venv python3-pip \
    postgresql postgresql-contrib postgis \
    nginx certbot python3-certbot-nginx \
    supervisor

# Create application user
sudo useradd -m -s /bin/bash humanitarian
```

### 2. Application Setup

```bash
# Switch to app user
sudo su - humanitarian

# Clone repository
git clone <repository-url> ~/app
cd ~/app/python-backend

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install gunicorn

# Configure environment
cp .env.example .env
nano .env  # Edit settings
```

### 3. Database Setup

```bash
# Switch to postgres user
sudo -u postgres psql

# Create database and user
CREATE USER humanitarian WITH PASSWORD 'secure-password';
CREATE DATABASE humanitarian_gis OWNER humanitarian;
\c humanitarian_gis
CREATE EXTENSION postgis;
CREATE EXTENSION postgis_topology;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO humanitarian;
\q

# Initialize schema
psql -U humanitarian -d humanitarian_gis -f scripts/init_db.sql
```

### 4. Supervisor Configuration

Create `/etc/supervisor/conf.d/humanitarian.conf`:

```ini
[program:humanitarian]
command=/home/humanitarian/app/python-backend/venv/bin/gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 127.0.0.1:8000
directory=/home/humanitarian/app/python-backend
user=humanitarian
autostart=true
autorestart=true
stderr_logfile=/var/log/humanitarian/error.log
stdout_logfile=/var/log/humanitarian/access.log
environment=PATH="/home/humanitarian/app/python-backend/venv/bin"
```

```bash
# Create log directory
sudo mkdir -p /var/log/humanitarian
sudo chown humanitarian:humanitarian /var/log/humanitarian

# Start supervisor
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start humanitarian
```

## Cloud Deployments

### AWS EC2

1. Launch EC2 instance (t3.medium or larger)
2. Configure security groups (ports 22, 80, 443)
3. Install dependencies and follow manual deployment steps
4. Use RDS for PostgreSQL with PostGIS
5. Configure Application Load Balancer for SSL termination

### Google Cloud Platform

1. Create Compute Engine VM
2. Use Cloud SQL for PostgreSQL
3. Configure Cloud Load Balancing
4. Use Cloud Armor for security

### DigitalOcean

1. Create Droplet (2GB RAM minimum)
2. Use Managed PostgreSQL with PostGIS
3. Configure Load Balancer
4. Use Spaces for file storage

## Reverse Proxy Setup

### Nginx Configuration

Create `/etc/nginx/sites-available/humanitarian`:

```nginx
upstream humanitarian_api {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256;
    ssl_prefer_server_ciphers off;

    client_max_body_size 100M;

    location / {
        proxy_pass http://humanitarian_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
    }

    location /static/ {
        alias /home/humanitarian/app/python-backend/static/;
        expires 30d;
    }
}
```

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/humanitarian /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

## SSL/TLS Configuration

### Let's Encrypt with Certbot

```bash
# Install certbot
sudo apt install certbot python3-certbot-nginx

# Obtain certificate
sudo certbot --nginx -d your-domain.com

# Auto-renewal
sudo systemctl enable certbot.timer
```

## Monitoring and Logging

### Application Logging

Configure logging in `app/main.py`:

```python
import logging
from logging.handlers import RotatingFileHandler

logging.basicConfig(
    handlers=[
        RotatingFileHandler(
            '/var/log/humanitarian/app.log',
            maxBytes=10000000,
            backupCount=5
        )
    ],
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

### Health Monitoring

Set up health checks:

```bash
# Create health check script
#!/bin/bash
response=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health)
if [ $response -ne 200 ]; then
    echo "Health check failed" | mail -s "HumanitarianGIS Alert" admin@example.com
fi
```

### Prometheus Metrics (Optional)

Add prometheus-client for metrics:

```python
from prometheus_client import Counter, Histogram, generate_latest

REQUEST_COUNT = Counter('request_count', 'Total requests')
REQUEST_LATENCY = Histogram('request_latency_seconds', 'Request latency')
```

## Backup and Recovery

### Database Backup

Create `/home/humanitarian/backup.sh`:

```bash
#!/bin/bash
BACKUP_DIR="/home/humanitarian/backups"
DATE=$(date +%Y%m%d_%H%M%S)
FILENAME="humanitarian_gis_${DATE}.sql.gz"

pg_dump -U humanitarian humanitarian_gis | gzip > "${BACKUP_DIR}/${FILENAME}"

# Keep only last 7 days
find ${BACKUP_DIR} -name "*.sql.gz" -mtime +7 -delete

# Sync to remote storage (optional)
# aws s3 sync ${BACKUP_DIR} s3://your-bucket/backups/
```

```bash
# Schedule daily backups
crontab -e
# Add: 0 2 * * * /home/humanitarian/backup.sh
```

### Recovery

```bash
# Restore from backup
gunzip -c humanitarian_gis_20240115.sql.gz | psql -U humanitarian humanitarian_gis
```

## Performance Tuning

### PostgreSQL Configuration

Edit `/etc/postgresql/14/main/postgresql.conf`:

```ini
# Memory
shared_buffers = 512MB
work_mem = 64MB
maintenance_work_mem = 256MB
effective_cache_size = 1536MB

# Connections
max_connections = 100

# WAL
wal_buffers = 16MB
checkpoint_completion_target = 0.9
```

### Application Tuning

```python
# Connection pooling
SQLALCHEMY_POOL_SIZE = 10
SQLALCHEMY_MAX_OVERFLOW = 20
SQLALCHEMY_POOL_TIMEOUT = 30
```

### Gunicorn Workers

```bash
# Calculate optimal workers
# workers = (2 * cpu_cores) + 1
gunicorn app.main:app -w 5 -k uvicorn.workers.UvicornWorker
```

## Security Checklist

- [ ] Strong database passwords
- [ ] SSL/TLS enabled
- [ ] Firewall configured (ufw)
- [ ] Rate limiting enabled
- [ ] CORS properly configured
- [ ] API authentication implemented
- [ ] Security headers added
- [ ] Input validation on all endpoints
- [ ] SQL injection prevention (parameterized queries)
- [ ] Regular security updates
- [ ] Backup encryption
- [ ] Access logging enabled
- [ ] Intrusion detection (fail2ban)

### Firewall Setup

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### Security Headers (Nginx)

```nginx
add_header X-Frame-Options "SAMEORIGIN" always;
add_header X-Content-Type-Options "nosniff" always;
add_header X-XSS-Protection "1; mode=block" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Content-Security-Policy "default-src 'self';" always;
```
