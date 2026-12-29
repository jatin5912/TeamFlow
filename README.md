# TeamFlow — HTML/CSS + FastAPI + MySQL

TeamFlow is a server-rendered team collaboration and project management application. The browser UI uses **HTML and CSS only**: there is no JavaScript, WebSocket, React, or Bootstrap.

## Features

- Team-code registration and login
- JWT authentication stored in an HttpOnly cookie
- Scrypt password hashing
- Create projects and tasks
- Assign tasks to team members
- Update task status (To do / In progress / Done)
- Project completion progress
- Database-backed notifications
- Optional Claude AI task breakdown and project status report

Notifications are saved in MySQL and appear when the user loads or refreshes the dashboard. They are not pushed live; this is the trade-off for removing JavaScript and WebSocket.

## Requirements

- Python 3.10+
- MySQL Server 8.0+ (or compatible MySQL)
- VS Code (optional)

## 1. Create the MySQL database

Open MySQL Workbench or the MySQL command line and execute:

```sql
CREATE DATABASE teamflow_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Create/use a MySQL account that has privileges on `teamflow_db`. The default local connection in `database.py` is:

```text
mysql+pymysql://root:password@127.0.0.1:3306/teamflow_db
```

Change `password` to your actual MySQL root password. Alternatively, set `DATABASE_URL` to your own connection string.

## 2. Windows PowerShell — run locally

Open PowerShell in this folder (the folder containing `main.py`) and run one command at a time:

```powershell
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Set the database connection for the current terminal. Replace `YOUR_MYSQL_PASSWORD`:

```powershell
$env:DATABASE_URL="mysql+pymysql://root:YOUR_MYSQL_PASSWORD@127.0.0.1:3306/teamflow_db"
$env:SECRET_KEY="replace-this-with-a-long-random-secret"
$env:TEAM_CODE="team123"
```

Start the server:

```powershell
uvicorn main:app --reload
```

Open:

- App: http://127.0.0.1:8000
- API docs: http://127.0.0.1:8000/docs

Register the first user with team code `team123` (or the value you set in `TEAM_CODE`). Additional team members use the same team code.

## 3. Optional AI setup

AI features need an Anthropic API key. Without it, normal project/task features continue to work, but AI actions show a configuration error.

In the same PowerShell terminal, before starting Uvicorn:

```powershell
$env:ANTHROPIC_API_KEY="your-anthropic-api-key"
$env:AI_MODEL="claude-haiku-4-5-20251001"
```

Restart Uvicorn after changing environment variables.

## 4. Stop the server

Press `Ctrl + C` in the terminal.

## Deployment note (Render)

Render does not provide a built-in managed MySQL database in this project configuration. To deploy with MySQL, create a MySQL database with an external provider, then set these environment variables in the Render web service:

- `DATABASE_URL` — `mysql+pymysql://USER:PASSWORD@HOST:PORT/DATABASE`
- `SECRET_KEY` — a long random secret
- `TEAM_CODE` — your private registration code
- `ANTHROPIC_API_KEY` — optional, only needed for AI features
- `AI_MODEL` — optional; defaults to `claude-haiku-4-5-20251001`
- `COOKIE_SECURE` — set to `true` when served over HTTPS

Build command:

```bash
pip install -r requirements.txt
```

Start command:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

## Project structure

```text
teamflow/
├── main.py
├── database.py
├── ai.py
├── requirements.txt
├── render.yaml
├── templates/
│   ├── base.html
│   ├── auth.html
│   ├── dashboard.html
│   └── report.html
└── static/
    └── style.css
```

## Important limitations

- The frontend contains no JavaScript.
- WebSocket has been removed.
- Notifications are checked on page load/refresh, not instantly pushed.
- Claude AI features are optional and require a valid Anthropic API key.
- This starter keeps the original project's shared-team model: registered team users can see the same project/task workspace. It does not implement per-project role permissions.
