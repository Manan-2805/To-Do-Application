from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import (
    InvalidTokenException,
    TodoSphereException,
    TokenExpiredException,
)
from src.core.logging_conf import correlation_id_ctx
from src.core.rate_limit import client_address, limit_requests
from src.dependencies.auth import get_current_user
from src.dependencies.database import get_db_session
from src.models.user import User
from src.schemas.response import APIResponse
from src.schemas.user import (
    TokenResponse,
    UserLoginRequest,
    UserResponse,
    UserSignUpRequest,
)
from src.services.auth import AuthService


router = APIRouter(prefix="/auth", tags=["Authentication"])
check_signup_limit = limit_requests("signup", 5)
check_login_limit = limit_requests("login", 10)


def set_session_cookies(response: Response, access: str, refresh: str) -> None:
    for key, value, max_age in (
        ("access_token", access, settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60),
        ("refresh_token", refresh, settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400),
    ):
        response.set_cookie(
            key,
            value,
            max_age=max_age,
            httponly=True,
            secure=settings.APP_ENV == "public",
            samesite="lax",
        )


def clear_session_cookies(response: Response) -> None:
    for key in ("access_token", "refresh_token"):
        response.delete_cookie(key, httponly=True, secure=settings.APP_ENV == "public")


def invalid_session(exc: InvalidTokenException | TokenExpiredException) -> Response:
    response = JSONResponse(
        status_code=401,
        content={
            "success": False,
            "data": None,
            "error": {"code": exc.code, "message": exc.message},
            "correlation_id": correlation_id_ctx.get(),
        },
    )
    clear_session_cookies(response)
    return response


async def authenticate(
    request: Request, response: Response, payload: UserLoginRequest, db: AsyncSession
) -> User:
    access, refresh, user = await AuthService(db).login_user(
        username=payload.username,
        password=payload.password,
        ip_address=client_address(request),
        user_agent=request.headers.get("user-agent", "unknown"),
    )
    set_session_cookies(response, access, refresh)
    return user


@router.post(
    "/signup",
    response_model=APIResponse[UserResponse],
    status_code=201,
    dependencies=[Depends(check_signup_limit)],
)
async def signup(
    payload: UserSignUpRequest,
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[UserResponse]:
    """Register a new user profile with credentials validation."""
    auth_service = AuthService(db)
    user = await auth_service.register_user(
        username=payload.username, password=payload.password
    )

    # Map to schema response
    user_data = UserResponse.model_validate(user)

    return APIResponse(
        success=True,
        data=user_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.post(
    "/login",
    response_model=APIResponse[UserResponse],
    dependencies=[Depends(check_login_limit)],
)
async def login(
    request: Request,
    response: Response,
    payload: UserLoginRequest,
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[UserResponse]:
    """Authenticate credentials and issue session tokens via HttpOnly cookies."""
    user = await authenticate(request, response, payload, db)
    user_data = UserResponse.model_validate(user)

    return APIResponse(
        success=True,
        data=user_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


def form_redirect(path: str) -> RedirectResponse:
    return RedirectResponse(
        path, status_code=303, headers={"Cache-Control": "no-store"}
    )


@router.post("/browser/login", include_in_schema=False)
async def browser_login(
    request: Request,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    db: AsyncSession = Depends(get_db_session),
) -> RedirectResponse:
    """Complete a native browser form submission with a document navigation."""
    try:
        await check_login_limit(request)
        payload = UserLoginRequest(username=username.strip(), password=password)
        response = form_redirect("/dashboard")
        await authenticate(request, response, payload, db)
    except ValidationError:
        return form_redirect("/login?error=INVALID_CREDENTIALS")
    except TodoSphereException as exc:
        return form_redirect(f"/login?error={exc.code}")
    return response


@router.post("/browser/signup", include_in_schema=False)
async def browser_signup(
    request: Request,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    confirm_password: Annotated[str, Form()] = "",
    db: AsyncSession = Depends(get_db_session),
) -> RedirectResponse:
    """Register the account and land on an authenticated page after the form POST."""
    try:
        await check_signup_limit(request)
        payload = UserSignUpRequest(
            username=username.strip(),
            password=password,
            confirm_password=confirm_password,
        )
        auth = AuthService(db)
        user = await auth.register_user(payload.username, payload.password)
        access, refresh = await auth.start_session(
            user, client_address(request), request.headers.get("user-agent", "unknown")
        )
        response = form_redirect("/dashboard")
        set_session_cookies(response, access, refresh)
    except ValidationError:
        return form_redirect("/signup?error=INVALID_SIGNUP")
    except TodoSphereException as exc:
        return form_redirect(f"/signup?error={exc.code}")
    return response


@router.post(
    "/refresh",
    response_model=APIResponse[TokenResponse],
    dependencies=[Depends(limit_requests("refresh", 30))],
)
async def refresh(
    request: Request, response: Response, db: AsyncSession = Depends(get_db_session)
) -> APIResponse[TokenResponse] | Response:
    """Rotate JWT session tokens using the HttpOnly refresh cookie."""
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        return invalid_session(InvalidTokenException("Refresh token missing"))

    auth_service = AuthService(db)
    client_ip = client_address(request)
    user_agent = request.headers.get("user-agent", "unknown")

    try:
        new_access_token, new_refresh_token = await auth_service.refresh_session(
            refresh_token=refresh_token, ip_address=client_ip, user_agent=user_agent
        )
    except (InvalidTokenException, TokenExpiredException) as exc:
        return invalid_session(exc)

    set_session_cookies(response, new_access_token, new_refresh_token)

    return APIResponse(
        success=True,
        data=TokenResponse(message="Tokens rotated successfully"),
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.post("/logout", response_model=APIResponse[TokenResponse])
async def logout(
    request: Request, response: Response, db: AsyncSession = Depends(get_db_session)
) -> APIResponse[TokenResponse]:
    """Revoke the database refresh token and clear user session cookies."""
    refresh_token = request.cookies.get("refresh_token")
    if refresh_token:
        auth_service = AuthService(db)
        await auth_service.logout_user(refresh_token)

    clear_session_cookies(response)

    return APIResponse(
        success=True,
        data=TokenResponse(message="Logged out successfully"),
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.get("/me", response_model=APIResponse[UserResponse])
async def get_me(
    current_user: User = Depends(get_current_user),
) -> APIResponse[UserResponse]:
    """Retrieve profile data for the authenticated user session."""
    user_data = UserResponse.model_validate(current_user)
    return APIResponse(
        success=True,
        data=user_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )
