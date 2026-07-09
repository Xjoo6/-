# Docker Deployment

This project can run with Docker Compose:

```powershell
cd D:\Aizl\检查软件
.\scripts\start-docker.ps1
```

Or run manually:

```powershell
docker compose up -d --build
```

Default services:

- Frontend: http://127.0.0.1:8080
- Backend internal service: http://backend:5000
- MySQL exposed port: 3306

Default admin account:

```text
username: admin
password: admin123
```

Environment variables can be overridden by creating a `.env` file in the project root:

```text
MYSQL_ROOT_PASSWORD=change-this-password
MYSQL_DATABASE=campus_schedule_system
WEB_PORT=8080
MYSQL_PORT=3306
SECRET_KEY=change-this-secret
JWT_EXPIRES_HOURS=8
GUNICORN_WORKERS=2
AI_API_KEY=
AI_API_BASE=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_OCR_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=60
```

Useful commands:

```powershell
docker compose ps
docker compose logs -f backend
docker compose logs -f frontend
docker compose restart backend
docker compose down
```

Data volumes:

- `mysql_data`: MySQL data
- `backend_uploads`: uploaded class schedule and inspection images

To remove all container data:

```powershell
docker compose down -v
```
