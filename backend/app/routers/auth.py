from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..security import create_token, get_current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

LANDING = {"customer": "/customer/dashboard", "merchant": "/merchant/dashboard", "admin": "/admin/dashboard"}


class LoginIn(BaseModel):
    role: Literal["customer", "merchant", "admin"]
    identifier: str = Field(min_length=1, max_length=64)
    secret: str = Field(min_length=1, max_length=128)


def user_out(u: User) -> dict:
    data = {
        "id": u.id,
        "role": u.role,
        "name": u.full_name,
        "username": u.username,
        "landing": LANDING[u.role],
    }
    if u.customer:
        data["customer"] = {"mobile": u.customer.mobile, "wallet_number": u.customer.wallet.wallet_number}
    if u.merchant:
        data["merchant"] = {"code": u.merchant.merchant_code}
    return data


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    ident = body.identifier.strip().replace(" ", "")
    user = db.scalar(select(User).where(User.username == ident))
    # Same message for unknown user / wrong pin / wrong portal: do not reveal which part failed.
    if (
        user is None
        or not user.is_active
        or user.role != body.role
        or not verify_password(body.secret, user.password_hash)
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials for the selected portal")
    user.last_login_at = datetime.now(UTC)
    db.commit()
    token, exp = create_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": exp.isoformat(),
        "user": user_out(user),
    }


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.post("/logout")
def logout(user: User = Depends(get_current_user)):
    # Tokens are stateless, so the client simply forgets its token.
    # Keeping this endpoint makes logout an explicit, authenticated action.
    return {"detail": "Logged out"}
