from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.core.permissions import require_admin
from app.database.database import get_db
from app.database.models import User
from app.utils.logger import record_system_log

router = APIRouter(prefix="/users", tags=["User Management"])

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str  # ADMINISTRATOR, INVIGILATOR, AUTHORIZED_STAFF
    is_active: bool = True

class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None

class UserOut(BaseModel):
    user_id: int
    name: str
    email: str
    role: str
    is_active: bool

@router.get("", response_model=List[UserOut])
def get_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    users = db.query(User).all()
    return [
        UserOut(
            user_id=u.user_id,
            name=u.name,
            email=u.email,
            role=u.role,
            is_active=u.is_active
        )
        for u in users
    ]

@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="User with this email already exists")

    if data.role not in ["ADMINISTRATOR", "INVIGILATOR", "AUTHORIZED_STAFF"]:
        raise HTTPException(status_code=400, detail="Invalid role specified")

    user = User(
        name=data.name,
        email=data.email,
        password_hash=get_password_hash(data.password),
        role=data.role,
        is_active=data.is_active
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_system_log("USERS", "INFO", f"Admin {admin.email} created user {user.email} ({user.role})")
    return UserOut(
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        role=user.role,
        is_active=user.is_active
    )

@router.put("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if data.name is not None:
        user.name = data.name
    if data.email is not None:
        user.email = data.email
    if data.password:
        user.password_hash = get_password_hash(data.password)
    if data.role is not None:
        if data.role not in ["ADMINISTRATOR", "INVIGILATOR", "AUTHORIZED_STAFF"]:
            raise HTTPException(status_code=400, detail="Invalid role specified")
        user.role = data.role
    if data.is_active is not None:
        user.is_active = data.is_active

    db.commit()
    db.refresh(user)
    record_system_log("USERS", "INFO", f"Admin {admin.email} updated user #{user_id}")
    return UserOut(
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        role=user.role,
        is_active=user.is_active
    )

@router.delete("/{user_id}")
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if user_id == admin.user_id:
        raise HTTPException(status_code=400, detail="Administrators cannot delete their own account")
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    db.delete(user)
    db.commit()
    record_system_log("USERS", "WARNING", f"Admin {admin.email} deleted user #{user_id}")
    return {"message": "User deleted successfully"}
