import os, time, secrets, hashlib, hmac
from typing import Literal
import jwt
from fastapi import FastAPI, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession
import ai
from database import Base, engine, SessionLocal, User, Project, Task, Notification

Base.metadata.create_all(bind=engine)

SECRET = os.getenv("SECRET_KEY", "change-this-secret-key-before-deployment")
TEAM_CODE = os.getenv("TEAM_CODE", "team123")
COOKIE_NAME = "teamflow_token"

app = FastAPI(title="TeamFlow")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

def db():
    with SessionLocal() as s:
        yield s

def hash_pw(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=2**14, r=8, p=1).hex()
    return salt + "$" + digest

def verify_pw(password: str, stored: str) -> bool:
    try:
        salt = stored.split("$", 1)[0]
        return hmac.compare_digest(stored, hash_pw(password, salt))
    except Exception:
        return False

def get_current_user(request: Request, s: DBSession = Depends(db)):
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        user_id = int(payload["sub"])
        return s.get(User, user_id)
    except Exception:
        return None

def require_user(user=Depends(get_current_user)):
    if not user:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user

def make_token(user: User) -> str:
    return jwt.encode({"sub": str(user.id), "exp": time.time() + 7 * 86400}, SECRET, algorithm="HS256")

def page(request: Request, name: str, **context):
    return templates.TemplateResponse(
        request=request,
        name=name,
        context={"request": request, **context}
    )

@app.get("/", response_class=HTMLResponse)
def home(request: Request, user=Depends(get_current_user), s: DBSession = Depends(db)):
    if not user:
        return RedirectResponse("/login", status_code=303)
    projects = list(s.scalars(select(Project).order_by(Project.id.desc())))
    users = list(s.scalars(select(User).order_by(User.name)))
    tasks = list(s.scalars(select(Task).order_by(Task.id.desc())))
    notes = list(s.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(20)))
    selected = request.query_params.get("project")
    selected_id = int(selected) if selected and selected.isdigit() else (projects[0].id if projects else None)
    selected_project = s.get(Project, selected_id) if selected_id else None
    project_tasks = [t for t in tasks if t.project_id == selected_id]
    done_count = sum(1 for t in project_tasks if t.status == "done")
    progress = int(done_count * 100 / len(project_tasks)) if project_tasks else 0
    return page(request, "dashboard.html", user=user, projects=projects, users=users,
                tasks=project_tasks, notes=notes, selected_project=selected_project,
                progress=progress, error=request.query_params.get("error"),
                message=request.query_params.get("message"))

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return page(request, "auth.html", mode="login", error=None)

@app.post("/login")
def login(request: Request, name: str = Form(...), password: str = Form(...), s: DBSession = Depends(db)):
    user = s.scalar(select(User).where(User.name == name.strip()))
    if not user or not verify_pw(password, user.password):
        return page(request, "auth.html", mode="login", error="Incorrect name or password.")
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(COOKIE_NAME, make_token(user), httponly=True, samesite="lax",
                        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true", max_age=7*86400)
    return response

@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return page(request, "auth.html", mode="register", error=None)

@app.post("/register")
def register(request: Request, name: str = Form(...), password: str = Form(...),
             code: str = Form(""), s: DBSession = Depends(db)):
    name = name.strip()
    if len(name) < 2 or len(name) > 50:
        return page(request, "auth.html", mode="register", error="Name must be 2 to 50 characters.")
    if len(password) < 6:
        return page(request, "auth.html", mode="register", error="Password must be at least 6 characters.")
    if code != TEAM_CODE:
        return page(request, "auth.html", mode="register", error="Incorrect team code.")
    if s.scalar(select(User).where(User.name == name)):
        return page(request, "auth.html", mode="register", error="That name is already registered.")
    user = User(name=name, password=hash_pw(password))
    s.add(user); s.commit(); s.refresh(user)
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(COOKIE_NAME, make_token(user), httponly=True, samesite="lax",
                        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true", max_age=7*86400)
    return response

@app.post("/logout")
def logout():
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response

@app.post("/projects")
def add_project(name: str = Form(...), user=Depends(require_user), s: DBSession = Depends(db)):
    name = name.strip()
    if name:
        s.add(Project(name=name[:100])); s.commit()
    return RedirectResponse("/", status_code=303)

@app.post("/projects/{pid}/tasks")
def add_task(pid: int, title: str = Form(...), description: str = Form(""),
             assignee_id: str = Form(""), due: str = Form(""),
             user=Depends(require_user), s: DBSession = Depends(db)):
    project = s.get(Project, pid)
    if not project:
        raise HTTPException(404, "Project not found")
    assignee = int(assignee_id) if assignee_id.isdigit() else None
    if assignee and not s.get(User, assignee):
        assignee = None
    title = title.strip()
    if title:
        task = Task(project_id=pid, title=title[:200], description=description[:2000],
                    assignee_id=assignee, due=due[:10])
        s.add(task); s.commit()
        if assignee:
            s.add(Notification(user_id=assignee, text=f"{user.name} assigned you: {task.title}"))
            s.commit()
    return RedirectResponse(f"/?project={pid}", status_code=303)

@app.post("/tasks/{tid}/update")
def update_task(tid: int, status: Literal["todo", "doing", "done"] = Form(...),
                assignee_id: str = Form(""), user=Depends(require_user), s: DBSession = Depends(db)):
    task = s.get(Task, tid)
    if not task:
        raise HTTPException(404, "Task not found")
    new_assignee = int(assignee_id) if assignee_id.isdigit() else None
    if new_assignee and not s.get(User, new_assignee):
        new_assignee = None
    old_assignee = task.assignee_id
    task.status = status
    task.assignee_id = new_assignee
    s.commit()
    if new_assignee and new_assignee != old_assignee:
        s.add(Notification(user_id=new_assignee, text=f"{user.name} assigned you: {task.title}"))
        s.commit()
    elif new_assignee and new_assignee != user.id and status:
        s.add(Notification(user_id=new_assignee, text=f"{user.name} moved '{task.title}' to {status}"))
        s.commit()
    return RedirectResponse(f"/?project={task.project_id}", status_code=303)

@app.post("/projects/{pid}/ai/tasks")
def create_ai_tasks(pid: int, goal: str = Form(...), user=Depends(require_user), s: DBSession = Depends(db)):
    project = s.get(Project, pid)
    if not project:
        raise HTTPException(404, "Project not found")
    items = ai.break_down(goal)
    for item in items:
        s.add(Task(project_id=pid, title=item["title"], description=item.get("description", "")))
    s.commit()
    return RedirectResponse(f"/?project={pid}&message=AI+tasks+created", status_code=303)

@app.get("/projects/{pid}/ai/report", response_class=HTMLResponse)
def show_ai_report(pid: int, request: Request, user=Depends(require_user), s: DBSession = Depends(db)):
    project = s.get(Project, pid)
    if not project:
        raise HTTPException(404, "Project not found")
    names = {u.id: u.name for u in s.scalars(select(User))}
    lines = [f"- {t.title} | {t.status} | {names.get(t.assignee_id, 'unassigned')} | due {t.due or 'none'}"
             for t in s.scalars(select(Task).where(Task.project_id == pid))]
    report = ai.summarize(project.name, lines)
    return page(request, "report.html", user=user, project=project, report=report)
