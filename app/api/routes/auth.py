from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.session import get_db
from app.schemas.user import TokenRead, UserCreate, UserRead
from app.services.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
)
from app.services.user_service import authenticate_user, register_user
from app.api.dependencies import get_current_user
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    try:
        return register_user(data, db)
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(status_code=409, detail="Email déjà utilisé") from exc


@router.post("/login", response_model=TokenRead)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    try:
        user = authenticate_user(form.username, form.password, db)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=401,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return TokenRead(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserRead)
def read_me(current_user: User = Depends(get_current_user)):
    return current_user
