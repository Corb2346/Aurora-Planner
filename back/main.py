from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from database import engine, Base, get_db
import models
from security import get_password_hash, verify_password, encrypt_text, decrypt_text

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Aurora Planner API", description="Backend API for Aurora Planner")

# Configure CORS for the Vite frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/auth/register/", status_code=201)
async def register_user(user: models.UserCreate, db: Session = Depends(get_db)):
    """
    Registra un nuevo usuario en la base de datos con contraseña hasheada.
    """
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="El correo electrónico ya está registrado.")
    
    hashed_pwd = get_password_hash(user.password)
    new_user = models.User(email=user.email, password_hash=hashed_pwd)
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return {"message": "Usuario registrado exitosamente", "user_id": new_user.id}

@app.post("/auth/login/", status_code=200)
async def login_user(user: models.UserLogin, db: Session = Depends(get_db)):
    """
    Autentica un usuario verificando sus credenciales.
    """
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if not db_user or not verify_password(user.password, db_user.password_hash):
        raise HTTPException(status_code=401, detail="Correo electrónico o contraseña incorrectos.")
    
    # In a real app, you would return a JWT token here
    return {"message": "Login exitoso", "user_id": db_user.id, "email": db_user.email}

@app.post("/tasks/", response_model=models.TaskResponse, status_code=201)
async def create_task(task: models.TaskCreate, user_id: str = "default_user", db: Session = Depends(get_db)):
    """
    Creates a new encrypted task in the database.
    (Note: user_id should come from auth token, mocking it for now if not provided).
    """
    # Create default user if doesn't exist for ease of testing
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not db_user:
        db_user = models.User(id=user_id, email="default@example.com", password_hash="dummy")
        db.add(db_user)
        db.commit()

    encrypted_title = encrypt_text(task.title)
    encrypted_notes = encrypt_text(task.notes) if task.notes else None
    
    new_activity = models.Activity(
        user_id=user_id,
        title=encrypted_title,
        description=encrypted_notes,
        start_time=task.start_time,
        end_time=task.end_time,
        prep_time_mins=task.prep_time_mins,
        wrap_up_time_mins=task.wrap_up_time_mins,
        is_fixed=task.is_fixed,
        priority=task.priority
    )
    
    db.add(new_activity)
    db.commit()
    db.refresh(new_activity)
    
    # Return decrypted data to the user
    return models.TaskResponse(
        id=new_activity.id,
        title=task.title,
        notes=task.notes,
        start_time=new_activity.start_time,
        end_time=new_activity.end_time,
        prep_time_mins=new_activity.prep_time_mins,
        wrap_up_time_mins=new_activity.wrap_up_time_mins,
        is_fixed=new_activity.is_fixed,
        priority=new_activity.priority,
        created_at=new_activity.created_at
    )

@app.get("/tasks/", response_model=List[models.TaskResponse])
async def get_tasks(user_id: str = "default_user", db: Session = Depends(get_db)):
    """
    Retrieves all decrypted tasks for a user.
    """
    activities = db.query(models.Activity).filter(models.Activity.user_id == user_id).all()
    
    response_tasks = []
    for activity in activities:
        decrypted_title = decrypt_text(activity.title)
        decrypted_notes = decrypt_text(activity.description) if activity.description else None
        
        response_tasks.append(
            models.TaskResponse(
                id=activity.id,
                title=decrypted_title,
                notes=decrypted_notes,
                start_time=activity.start_time,
                end_time=activity.end_time,
                prep_time_mins=activity.prep_time_mins,
                wrap_up_time_mins=activity.wrap_up_time_mins,
                is_fixed=activity.is_fixed,
                priority=activity.priority,
                created_at=activity.created_at
            )
        )
    return response_tasks

@app.get("/tasks/{task_id}", response_model=models.TaskResponse)
async def get_task(task_id: str, db: Session = Depends(get_db)):
    """
    Retrieves a single task by ID.
    """
    activity = db.query(models.Activity).filter(models.Activity.id == task_id).first()
    if not activity:
        raise HTTPException(status_code=404, detail="Task not found")
        
    decrypted_title = decrypt_text(activity.title)
    decrypted_notes = decrypt_text(activity.description) if activity.description else None
    
    return models.TaskResponse(
        id=activity.id,
        title=decrypted_title,
        notes=decrypted_notes,
        start_time=activity.start_time,
        end_time=activity.end_time,
        prep_time_mins=activity.prep_time_mins,
        wrap_up_time_mins=activity.wrap_up_time_mins,
        is_fixed=activity.is_fixed,
        priority=activity.priority,
        created_at=activity.created_at
    )

@app.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: str, db: Session = Depends(get_db)):
    """
    Deletes a task by ID.
    """
    activity = db.query(models.Activity).filter(models.Activity.id == task_id).first()
    if not activity:
        raise HTTPException(status_code=404, detail="Task not found")
    
    db.delete(activity)
    db.commit()
    return None

class AIPromptInput(models.BaseModel):
    prompt: str

@app.post("/tasks/ai/", response_model=models.TaskResponse, status_code=201)
async def create_task_from_ai(input_data: AIPromptInput, user_id: str = "default_user", db: Session = Depends(get_db)):
    """
    Recibe un prompt de texto, lo procesa con Gemini y crea la tarea cifrada.
    """
    from agent import parse_task_prompt
    try:
        parsed_data = parse_task_prompt(input_data.prompt)
        
        # Create default user if doesn't exist for ease of testing
        db_user = db.query(models.User).filter(models.User.id == user_id).first()
        if not db_user:
            db_user = models.User(id=user_id, email="default@example.com", password_hash="dummy")
            db.add(db_user)
            db.commit()

        # Validación de fecha pasada
        now_naive = datetime.now()
        
        # Parse ISO format string from the agent
        # The agent returns ISO 8601 strings (e.g. "2026-04-30T15:00:00")
        task_start_str = parsed_data['start_time']
        if task_start_str.endswith('Z'):
            task_start_str = task_start_str[:-1] + '+00:00'
        task_start = datetime.fromisoformat(task_start_str)
        
        task_end_str = parsed_data['end_time']
        if task_end_str.endswith('Z'):
            task_end_str = task_end_str[:-1] + '+00:00'
        task_end = datetime.fromisoformat(task_end_str)
        
        task_start_naive = task_start.replace(tzinfo=None) if task_start.tzinfo else task_start
        
        if task_start_naive < now_naive:
            raise ValueError("No es posible programar una actividad en una fecha o hora pasada.")
            
        encrypted_title = encrypt_text(parsed_data['title'])
        encrypted_notes = encrypt_text(parsed_data.get('notes', '')) if parsed_data.get('notes') else None
        
        new_activity = models.Activity(
            user_id=user_id,
            title=encrypted_title,
            description=encrypted_notes,
            start_time=task_start,
            end_time=task_end,
            prep_time_mins=parsed_data.get('prep_time_mins', 0),
            wrap_up_time_mins=parsed_data.get('wrap_up_time_mins', 0),
            is_fixed=parsed_data.get('is_fixed', False),
            priority=parsed_data.get('priority', 3)
        )
        
        db.add(new_activity)
        db.commit()
        db.refresh(new_activity)
        
        return models.TaskResponse(
            id=new_activity.id,
            title=parsed_data['title'],
            notes=parsed_data.get('notes'),
            start_time=new_activity.start_time,
            end_time=new_activity.end_time,
            prep_time_mins=new_activity.prep_time_mins,
            wrap_up_time_mins=new_activity.wrap_up_time_mins,
            is_fixed=new_activity.is_fixed,
            priority=new_activity.priority,
            created_at=new_activity.created_at
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
