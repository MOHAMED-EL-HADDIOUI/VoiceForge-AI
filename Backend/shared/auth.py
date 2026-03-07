"""
Production-grade authentication and authorization
JWT-based auth with refresh tokens and RBAC
"""
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import secrets
import hashlib

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr
import redis.asyncio as redis


# Configuration
SECRET_KEY = secrets.token_urlsafe(32)  # In production, load from env
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security scheme
security = HTTPBearer()


class TokenData(BaseModel):
    """Token payload data"""
    user_id: str
    email: str
    roles: List[str] = []
    scopes: List[str] = []


class User(BaseModel):
    """User model"""
    user_id: str
    email: EmailStr
    full_name: str
    roles: List[str] = ["user"]
    is_active: bool = True
    is_verified: bool = False


class AuthService:
    """Authentication service with Redis for token blacklist"""
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.redis_url = redis_url
        self.redis_client: Optional[redis.Redis] = None
    
    async def connect(self):
        """Connect to Redis"""
        self.redis_client = redis.from_url(self.redis_url, decode_responses=True)
    
    async def close(self):
        """Close Redis connection"""
        if self.redis_client:
            await self.redis_client.close()
    
    def hash_password(self, password: str) -> str:
        """Hash password using bcrypt"""
        return pwd_context.hash(password)
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify password against hash"""
        return pwd_context.verify(plain_password, hashed_password)
    
    def create_access_token(
        self,
        user_id: str,
        email: str,
        roles: List[str],
        scopes: List[str] = None,
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create JWT access token"""
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode = {
            "sub": user_id,
            "email": email,
            "roles": roles,
            "scopes": scopes or [],
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "access"
        }
        
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    
    def create_refresh_token(self, user_id: str) -> str:
        """Create refresh token"""
        expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        
        to_encode = {
            "sub": user_id,
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "refresh",
            "jti": secrets.token_urlsafe(32)  # Unique token ID
        }
        
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    
    async def verify_token(self, token: str) -> TokenData:
        """Verify and decode JWT token"""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            
            user_id: str = payload.get("sub")
            email: str = payload.get("email")
            roles: List[str] = payload.get("roles", [])
            scopes: List[str] = payload.get("scopes", [])
            
            if user_id is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid authentication credentials",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            
            # Check if token is blacklisted
            if self.redis_client:
                is_blacklisted = await self.redis_client.get(f"blacklist:{token}")
                if is_blacklisted:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Token has been revoked",
                        headers={"WWW-Authenticate": "Bearer"},
                    )
            
            return TokenData(user_id=user_id, email=email, roles=roles, scopes=scopes)
        
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    async def blacklist_token(self, token: str, expires_in: int = 3600):
        """Add token to blacklist"""
        if self.redis_client:
            await self.redis_client.setex(
                f"blacklist:{token}",
                expires_in,
                "1"
            )
    
    def has_role(self, token_data: TokenData, required_role: str) -> bool:
        """Check if user has required role"""
        return required_role in token_data.roles or "admin" in token_data.roles
    
    def has_scope(self, token_data: TokenData, required_scope: str) -> bool:
        """Check if user has required scope"""
        return required_scope in token_data.scopes or "*" in token_data.scopes


# Global auth service instance
auth_service = AuthService()


# Dependency for protected routes
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> TokenData:
    """Get current authenticated user"""
    token = credentials.credentials
    return await auth_service.verify_token(token)


# Role-based access control
def require_role(required_role: str):
    """Decorator to require specific role"""
    async def role_checker(current_user: TokenData = Depends(get_current_user)) -> TokenData:
        if not auth_service.has_role(current_user, required_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{required_role}' required"
            )
        return current_user
    return role_checker


# Scope-based access control
def require_scope(required_scope: str):
    """Decorator to require specific scope"""
    async def scope_checker(current_user: TokenData = Depends(get_current_user)) -> TokenData:
        if not auth_service.has_scope(current_user, required_scope):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Scope '{required_scope}' required"
            )
        return current_user
    return scope_checker


# Rate limiting decorator
class RateLimiter:
    """Rate limiter using Redis"""
    
    def __init__(self, redis_client: redis.Redis, max_requests: int = 100, window_seconds: int = 60):
        self.redis_client = redis_client
        self.max_requests = max_requests
        self.window_seconds = window_seconds
    
    async def check_rate_limit(self, key: str) -> bool:
        """Check if rate limit is exceeded"""
        current = await self.redis_client.get(f"rate_limit:{key}")
        
        if current is None:
            await self.redis_client.setex(
                f"rate_limit:{key}",
                self.window_seconds,
                1
            )
            return True
        
        if int(current) >= self.max_requests:
            return False
        
        await self.redis_client.incr(f"rate_limit:{key}")
        return True


async def rate_limit_dependency(
    request: Request,
    current_user: TokenData = Depends(get_current_user)
):
    """Rate limiting dependency"""
    if not auth_service.redis_client:
        return  # Skip if Redis not available
    
    limiter = RateLimiter(auth_service.redis_client)
    key = f"{current_user.user_id}:{request.url.path}"
    
    if not await limiter.check_rate_limit(key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again later."
        )
