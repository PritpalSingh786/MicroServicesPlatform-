# alembic revision --autogenerate -m "Initial migration"

# alembic upgrade head

# uvicorn app.main:app --reload

# nano alembic.ini
'''
Please ensure that sqlalchemy.url is left blank 
in alembic.ini, because we have configured env.py 
to set the database URL dynamically from the 
environment variables.
'''

# docker compose exec web alembic revision --autogenerate -m "Initial migration"

# docker compose exec web alembic upgrade head

# docker compose logs -f web    
# Show live logs (prints, API requests, errors) of the web container in real-time.

# docker stop quote_video_web-web-1
# docker ps
# docker rm -f pgadmin

# Find what's using port 8000
sudo lsof -i :8000


# Kill process on port 8000
sudo kill -9 $(sudo lsof -t -i:8000)



# Go to project directory - where your docker-compose.yml is located
cd ~/Desktop/microservices-graphql

# Start all services in background (detached mode)
docker compose up -d

# Rebuild images first then start services (use after code changes)
docker compose up -d --build

# Stop all services (containers removed, data volume remains)
docker compose down

# Stop all services AND delete volumes (database data will be deleted - careful!)
docker compose down -v

# Show status of running services
docker compose ps

# Restart all services
docker compose restart

# Stop only auth service
docker compose stop auth_service

# Start stopped auth service again
docker compose start auth_service

# Show last 50 lines of logs from all services
docker compose logs --tail=50

# Show live logs from all services (real-time follow, press Ctrl+C to stop)
docker compose logs -f

# Show last 50 lines of logs from auth service only
docker compose logs auth_service --tail=50

# Show last 50 lines of logs from blog service only
docker compose logs blog_service --tail=50

# Show last 50 lines of logs from API gateway only
docker compose logs api_gateway --tail=50

# Create migration files for users app in auth service (detects database schema changes)
docker compose exec auth_service python manage.py makemigrations users

# Apply all pending migrations in auth service (creates/updates database tables)
docker compose exec auth_service python manage.py migrate

# Create migration files for celery beat (for scheduled tasks)
docker compose exec auth_service python manage.py makemigrations django_celery_beat

# Apply celery beat migrations
docker compose exec auth_service python manage.py migrate

# Create migration files for blogs app in blog service
docker compose exec blog_service python manage.py makemigrations blogs

# Apply all pending migrations in blog service
docker compose exec blog_service python manage.py migrate

# Show which migrations have been applied in auth service
docker compose exec auth_service python manage.py showmigrations

# Login to PostgreSQL database (interactive shell)
docker compose exec postgres_auth psql -U postgres -d auth_db

# Show list of all tables in PostgreSQL
docker compose exec postgres_auth psql -U postgres -d auth_db -c "\dt"

# Show all data from users table
docker compose exec postgres_auth psql -U postgres -d auth_db -c "SELECT * FROM users_user;"

# Login to MongoDB (interactive shell)
docker compose exec mongo_blog mongosh

# Show all uploads from blog database
docker compose exec mongo_blog mongosh --eval "use blog_db; db.uploads.find().pretty()"

# Search for "error" keyword in logs of all services
docker compose logs 2>&1 | grep -i error

# Search for "traceback" in auth service logs (for Python errors)
docker compose logs auth_service 2>&1 | grep -i traceback

# Show which application is using port 5432 (PostgreSQL)
sudo lsof -i :5432

# Show which application is using port 8000 (API Gateway)
sudo lsof -i :8000

# Delete unused Docker resources (images, containers, networks) - frees disk space
docker system prune -a

# Full reset - stop everything, delete volumes, rebuild and start
docker compose down -v && docker compose up -d --build

# Create Django superuser (for admin panel access)
docker compose exec auth_service python manage.py createsuperuser

# Open Django interactive shell (to run Python code)
docker compose exec auth_service python manage.py shell

# Open blog service Django interactive shell
docker compose exec blog_service python manage.py shell

# Take PostgreSQL database backup (saves to backup.sql file)
docker compose exec postgres_auth pg_dump -U postgres auth_db > backup.sql

# Show total count of uploads in blog database
docker compose exec mongo_blog mongosh --eval "use blog_db; db.uploads.countDocuments()"

# Ping Redis server - should return "PONG" if running
docker compose exec redis redis-cli ping

# Check if PostgreSQL server is ready
docker compose exec postgres_auth pg_isready -U postgres

# Ping MongoDB server - should return "ok: 1" if running
docker compose exec mongo_blog mongosh --eval "db.adminCommand('ping')"

# Show Docker compose services status in table format (name, status, ports)
docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"

# Search all containers for auth or blog related ones
docker ps -a | grep -E "auth|blog"

# Show last 30 lines of auth service container logs (auto-detects container ID)
docker logs $(docker ps -aq --filter "name=auth_service") --tail=30 2>/dev/null

# Show list of defined services in docker-compose.yml
docker compose config --services

# Start only databases (without app services)
docker compose up -d postgres_auth redis mongo_blog

# Run auth service once for migration (not in background)
docker compose run --rm auth_service python manage.py migrate

# Restart all services, wait 10 seconds, then show status
docker compose restart && sleep 10 && docker compose ps

# Monitor service status every 2 seconds (live)
watch -n 2 'docker compose ps'

# Show last 20 lines of live logs
docker compose logs -f --tail=20


#!/bin/bash

echo "========================================="
echo "🧪 Running All Tests"
echo "========================================="

echo ""
echo "📦 Auth Service Tests..."
docker compose exec auth_service python manage.py test users.tests --verbosity=2

echo ""
echo "📦 Blog Service Tests..."
docker compose exec blog_service python manage.py test blogs.tests --verbosity=2

echo ""
echo "📦 API Gateway Tests..."
docker compose exec api_gateway python manage.py test --verbosity=2

echo ""
echo "📦 Integration Tests..."
python tests/test_integration.py

echo ""
echo "========================================="
echo "✅ All tests completed!"
echo "========================================="



# Start Redis on port 6381
redis-server --port 6381 --daemonize yes

# Verify
redis-cli -p 6381 ping
# ✅ Should return: PONG


sudo find autovideocraft-backend/jobs/ -mindepth 1 ! -name '.gitkeep' -exec rm -rf {} +


# ** Docker Concepts**

### **1. Docker Commands**

1. `docker version`
2. `docker info`
3. `docker images`
4. `docker ps -a`
5. `docker run`
6. `docker exec -it`
7. `docker logs -f`
8. `docker inspect`
9. `docker stats`
10. `docker build`
11. `docker pull`
12. `docker push`
13. `docker stop`
14. `docker rm`
15. `docker rmi`
16. `docker network ls`
17. `docker volume ls`
18. `docker system prune`

### **2. Docker Compose**

1. `docker compose up -d`
2. `docker compose down`
3. `docker compose build`
4. `docker compose logs -f`
5. `docker compose ps`
6. `docker compose exec`
7. `docker compose config`

### **3. Docker Internals**

1. Docker Architecture
2. Docker Engine
3. Docker Daemon
4. Docker Client
5. Images vs Containers
6. Image Layers
7. OverlayFS
8. Dockerfile
9. Build Context
10. Multi-stage Builds
11. Docker Volumes
12. Bind Mounts
13. Container Networking
14. Bridge, Host, None Networks
15. Port Mapping
16. Docker Registry
17. Container Lifecycle
18. Resource Limits
19. Container Isolation
20. Namespaces
21. cgroups
22. OCI Runtime
23. Container Security