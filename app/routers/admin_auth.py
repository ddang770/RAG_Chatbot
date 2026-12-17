import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import APIRouter, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app import config

bearer_scheme = HTTPBearer(auto_error=False)

router = APIRouter(
    prefix="/api/admin/auth",
    tags=["Admin - Auth"],
)


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    expires_in: int


class AdminMeResponse(BaseModel):
    username: str
    authenticated: bool = True


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_admin_token(username: str) -> tuple[str, int]:
    """Create a signed HMAC-SHA256 bearer token with expiry."""
    ttl = max(60, int(config.ADMIN_TOKEN_TTL_SECONDS))
    payload = {
        "sub": username,
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    sig = hmac.new(
        config.ADMIN_TOKEN_SECRET.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    sig_b64 = _b64url_encode(sig)
    return f"{payload_b64}.{sig_b64}", ttl


def verify_admin_token(token: str) -> dict | None:
    """Verify token signature and expiration; return payload dict or None."""
    if not token or "." not in token:
        return None
    parts = token.split(".", 1)
    if len(parts) != 2:
        return None
    payload_b64, sig_b64 = parts

    expected_sig = hmac.new(
        config.ADMIN_TOKEN_SECRET.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    expected_b64 = _b64url_encode(expected_sig)
    if not secrets.compare_digest(sig_b64, expected_b64):
        return None

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception:
        return None

    if not isinstance(payload, dict) or int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload


@router.post("/login", response_model=AdminLoginResponse)
def admin_login(body: AdminLoginRequest):
    """Authenticate an admin user and return a signed bearer token."""
    username_ok = secrets.compare_digest(body.username.strip(), config.ADMIN_USERNAME)
    password_ok = secrets.compare_digest(body.password, config.ADMIN_PASSWORD)
    if not (username_ok and password_ok):
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu")

    token, ttl = create_admin_token(config.ADMIN_USERNAME)
    return AdminLoginResponse(
        access_token=token,
        token_type="bearer",
        username=config.ADMIN_USERNAME,
        expires_in=ttl,
    )


@router.get("/me", response_model=AdminMeResponse)
def admin_me(credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme)):
    """Verify the current admin bearer token."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Chưa đăng nhập admin")
    payload = verify_admin_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn")
    return AdminMeResponse(username=str(payload.get("sub", config.ADMIN_USERNAME)))


@router.post("/logout")
def admin_logout():
    """Stateless logout endpoint for client convenience."""
    return {"message": "Đã đăng xuất thành công"}
