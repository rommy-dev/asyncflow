from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.user import UserCreate
from app.services.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
)


def get_user_by_email(email: str, db: Session) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def register_user(data: UserCreate, db: Session) -> User:
    email = data.email.lower()
    if get_user_by_email(email, db):
        raise EmailAlreadyRegisteredError

    user = User(email=email, hashed_password=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # deux inscriptions en même temps
        db.rollback()
        raise EmailAlreadyRegisteredError from exc
    db.refresh(user)
    return user


def authenticate_user(email: str, password: str, db: Session) -> User:
    user = get_user_by_email(email.lower(), db)
    if not user or not verify_password(password, user.hashed_password):
        raise InvalidCredentialsError
    return user
