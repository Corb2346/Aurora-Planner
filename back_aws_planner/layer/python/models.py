from pydantic import BaseModel, Field
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4
import uuid

from sqlalchemy import Column, String, DateTime, Boolean, Integer, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as pgUUID
from sqlalchemy.orm import relationship
from database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    activities = relationship("Activity", back_populates="owner", cascade="all, delete-orphan")

class Activity(Base):
    __tablename__ = "activities"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    
    # Encrypted fields
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=False)
    
    prep_time_mins = Column(Integer, default=0)
    wrap_up_time_mins = Column(Integer, default=0)
    actual_duration = Column(Integer, nullable=True)
    
    is_fixed = Column(Boolean, default=False)
    priority = Column(Integer, default=3)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    owner = relationship("User", back_populates="activities")
class TaskCreate(BaseModel):
    title: str
    start_time: datetime
    end_time: datetime
    notes: Optional[str] = None
    is_fixed: bool = False
    priority: int = Field(default=3, ge=1, le=5)
    
    # --- Nuevos campos para "Tiempos de Vida" ---
    prep_time_mins: int = Field(default=0, description="Minutos antes de la actividad (ej. traslado)")
    wrap_up_time_mins: int = Field(default=0, description="Minutos después (ej. regaderas, feedback)")

class TaskResponse(TaskCreate):
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=datetime.now)
    
    # Propiedades calculadas útiles para el motor de colisiones
    @property
    def total_start(self) -> datetime:
        from datetime import timedelta
        return self.start_time - timedelta(minutes=self.prep_time_mins)
        
    @property
    def total_end(self) -> datetime:
        from datetime import timedelta
        return self.end_time + timedelta(minutes=self.wrap_up_time_mins)

class UserCreate(BaseModel):
    email: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str
