from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mysql.connector import Error, IntegrityError, errorcode
from pydantic import BaseModel, Field, ConfigDict, EmailStr, StringConstraints
from pwdlib import PasswordHash  # pip install pwdlib
try:
    from ..database import Database
except ImportError:
    from database import Database
import base64
import hashlib
import hmac
import json
import secrets
import logging
import os
import smtplib
import ssl
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
#Registration endpoint...
router = APIRouter(prefix="/auth",tags=["Auth"])
password_hasher = PasswordHash.recommended()
logger = logging.getLogger("uvicorn.error")
#now otp validations
OTP_LIFETIME = timedelta(minutes=5)
OTP_RESEND_DELAY = timedelta(seconds=60)
OTP_MAX_ATTEMPTS = 5
SEND_OTP_RESPONSE = {
    "message":"If the account needs verification,a code will be sent"
}
class RegisterInput(BaseModel):
    model_config = ConfigDict(extra = "forbid")
    name: Annotated[str,
                    StringConstraints(
                        strip_whitespace=True,min_length=2,
                        max_length=50
                    ),]
    email:Annotated[EmailStr,Field(max_length=254)]
    password:str = Field(min_length=8,max_length=50)

class RegisteredUser(BaseModel):
    id:int
    name : str
    email : EmailStr
    is_verified : bool

class SendOTPInput(BaseModel):
    email : EmailStr
class VerifyOTPInput(BaseModel):
    email:EmailStr
    otp :str=Field(pattern=r"^[0-9]{6}$")
class UserOutput(BaseModel):
    id: int
    name: str
    email: EmailStr
    is_verified: bool


class LoginOutput(UserOutput):
    access_token: str
    token_type: str = "bearer"


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=100)


ACCESS_TOKEN_TTL_SECONDS = 60 * 60 * 24  # 24 hours
bearer_scheme = HTTPBearer(auto_error=False)


def _get_auth_secret() -> str:
    secret = (os.getenv("AUTH_SECRET") or os.getenv("OTP_SECRET") or "").strip()
    if not secret:
        logger.error("AUTH_SECRET / OTP_SECRET is missing")
        raise HTTPException(
            status_code=503,
            detail="Authentication is not available",
        )
    return secret


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user_id: int, email: str) -> str:
    secret = _get_auth_secret()
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": str(user_id),
                "email": email,
                "exp": int(time.time()) + ACCESS_TOKEN_TTL_SECONDS,
            }
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    signature = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(signature)}"


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Database,
) -> UserOutput:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    parts = credentials.credentials.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=401, detail="Invalid authentication token")

    header_b64, payload_b64, sig_b64 = parts
    secret = _get_auth_secret()
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        f"{header_b64}.{payload_b64}".encode("ascii"),
        hashlib.sha256,
    ).digest()

    try:
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise HTTPException(status_code=401, detail="Invalid authentication token")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid authentication token") from exc

    if int(payload.get("exp", 0)) <= int(time.time()):
        raise HTTPException(status_code=401, detail="Authentication token expired")

    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid authentication token") from exc

    with db.cursor(dictionary=True) as cursor:
        cursor.execute(
            "SELECT id, name, email, is_verified FROM users WHERE id = %s",
            (user_id,),
        )
        user = cursor.fetchone()

    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    if not user["is_verified"]:
        raise HTTPException(status_code=403, detail="Verify your email before continuing")

    return UserOutput(
        id=user["id"],
        name=user["name"],
        email=user["email"],
        is_verified=bool(user["is_verified"]),
    )

#Database and OTP helpers
@contextmanager
def transaction(db):
    db.start_transaction()
    try:
        with db.cursor(dictionary=True) as cursor:
            yield cursor
        db.commit()
    except Exception:
        db.rollback()
        raise
def utc_now():
    #The OTP columns store UTC in MySQL Datetime fields
    return datetime.now(timezone.utc).replace(tzinfo=None,
                                              microsecond=0)
#We will define otpfunction
def hash_otp(user_id:int,otp:str)->str:
    secret = os.getenv("OTP_SECRET","").strip()
    if not secret:
        logger.error("OTP_SECRET is missing")
        raise HTTPException(
            status_code=503,
            detail="Email Verification is not available"
        )
    return hmac.digest(
        secret.encode("utf-8"),
        f"{user_id}:{otp}".encode("utf-8"),
        "sha256",
    ).hex()

#Define Send OTP function
def send_otp_email(email:str,otp:str):
    host = os.getenv("SMTP_HOST","").strip()
    port = os.getenv("SMTP_PORT","").strip()
    username = os.getenv("SMTP_USER","").strip()
    password = "".join(os.getenv("SMTP_APP_PASSWORD","").split())
    settings = {
        "SMTP_HOST":host,
        "SMTP_PORT":port,
        "SMTP_USER":username,
        "SMTP_APP_PASSWORD":password
    }
    #below list comprehension will validate the settings
    missing = [name for name ,value in settings.items()
               if not value]
    print(missing)
    if missing:
        raise ValueError(f'Missing SMTP Settings: {", ".join(missing)}')
    message= EmailMessage()
    message["From"] = username
    message["To"] = email
    message["Subject"] = "ShopEase Email Verification"
    #set the body of the mail
    message.set_content(
        f"Your ShopEase Verification code is {otp}.\n\n"
        "This OTP is secure and make sure to login early. "
        "Expires in 5 minutes."
    )
    with smtplib.SMTP(host,int(port),timeout=15) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(username,password)
        smtp.send_message(message)

@router.post("/register",response_model=RegisteredUser,
             status_code=201)
def register(user:RegisterInput,db:Database):
    email = user.email.lower()
    hashed_password = password_hasher.hash(user.password)
    try:
        with db.cursor() as cursor:
            cursor.execute(
                """INSERT INTO USERS(name,email,password_hash)
                VALUES (%s,%s,%s)
                """,(user.name,email,hashed_password),
            )
            result = RegisteredUser(
                id=cursor.lastrowid,
                name=user.name,
                email=email,is_verified=False,
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.errno == errorcode.ER_DUP_ENTRY:
            raise HTTPException(
                status_code=409,
                detail="An account with this mail already exists",
            ) from exc
        raise
    except Error:
        db.rollback()
        raise
    return result
#Validateinput -->hashpassword-->insertinto MYSQL -->commit
#-->return the public user fields -->React can receive

#Send OTP
@router.post("/send-otp")
def send_otp(payload:SendOTPInput,db:Database):
    email = str(payload.email).lower()
    with transaction(db) as cursor:
        cursor.execute(
            """SELECT id,is_verified,otp_sent_at
            FROM users where email =%s FOR UPDATE""",
            (email,),
        )
        user= cursor.fetchone()
        if user is None or user["is_verified"]:
            return SEND_OTP_RESPONSE
        now = utc_now()
        sent_at=user["otp_sent_at"]
        if sent_at is not None and now < sent_at + OTP_RESEND_DELAY:
            return SEND_OTP_RESPONSE
        otp = f"{secrets.randbelow(1_000_000):06d}"
        cursor.execute(
            """UPDATE USERS
            SET otp_hash=%s,
            otp_sent_at=%s,
            otp_expires_at=%s,
            otp_attempts=0 where id=%s""",
            (hash_otp(user["id"],otp),now,
             now+OTP_LIFETIME,user["id"]),
        )
        try:
            send_otp_email(email,otp)
        except (OSError, ValueError, smtplib.SMTPException) as error:
            logger.exception("OTP Mail delivery failed for user ID %s", user["id"])
            raise HTTPException(
                status_code=502,
                detail="Could not send Verification mail"
            )from error
    return SEND_OTP_RESPONSE

@router.post('/verify-otp')
def verify_otp(payload:VerifyOTPInput,db:Database):
    email = str(payload.email).lower()
    with transaction(db) as cursor:
        cursor.execute(
            """SELECT id,is_verified,otp_hash,otp_attempts,
            otp_expires_at
            FROM USERS where email = %s FOR UPDATE
            """,(email,),
        )
        user= cursor.fetchone()
        if user is None or user["is_verified"] or not user["otp_hash"]:
            raise HTTPException(status_code=400,
                                detail="Invalid or Expired verification code")
        print(user)
        expires_at = user["otp_expires_at"]
        if expires_at is None or utc_now() >= expires_at:
            raise HTTPException(status_code=400,
                                detail="Code Expired,request a new one")
        if user["otp_attempts"] >= OTP_MAX_ATTEMPTS:
            raise HTTPException(status_code=429,
                                detail="Too many attempts.")
        matches = hmac.compare_digest(
            user['otp_hash'],
            hash_otp(user["id"],payload.otp)
        )
        if matches:
            cursor.execute(
                """UPDATE USERS
                SET IS_VERIFIED = 1,otp_hash=NULL,
                otp_expires_at=NULL,otp_attempts=0
                where id=%s""",(user["id"],),
            )
        else:
            cursor.execute(
                """UPDATE USERS SET 
                otp_attempts = otp_attempts+1 where
                id = %s""",(user["id"],),
            )
    #Raise the transaction commits so failed attempt is saved
    if not matches:
        raise HTTPException(status_code=400,
                            detail="Incorrect Verification code")
    return {"message":"Email Verified Successfully",
            "is_verified":True}    
#Once a user is verified you will not receive OTP again and also
#check with invalid mail id

@router.post("/login", response_model=LoginOutput)
def login(payload: LoginInput, db: Database):
    email = str(payload.email).lower()
    with db.cursor(dictionary=True) as cursor:
        cursor.execute(
            """SELECT id,name,email,password_hash,is_verified
            from users where email = %s""",
            (email,),
        )
        user = cursor.fetchone()
    if user is None or not password_hasher.verify(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user["is_verified"]:
        raise HTTPException(status_code=403, detail="Verify your email before login")
    token = create_access_token(user["id"], user["email"])
    return LoginOutput(
        id=user["id"],
        name=user["name"],
        email=user["email"],
        is_verified=True,
        access_token=token,
    )
    
        
        



        