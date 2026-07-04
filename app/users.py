import uuid
from typing import Optional
from fastapi import Depends,Request
from fastapi_users import BaseUserManager,FastAPIUsers,UUIDIDMixin,models
from fastapi_users.authentication import (AuthenticationBackend,BearerTransport,JWTStrategy)
from fastapi_users.db import SQLAlchemyUserDatabase

from app.db import User,get_user_db

SECRET = "H2fCEfl9vpNLjllXC9VVBzWlN7Wamm2gh3SXgQdJmjr"

class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    """
    Central place for user-related business logic.
    fastapi-users calls the methods below at specific points in the
    auth lifecycle (registration, password reset, email verification, etc).
    Override them to add your own side effects (sending emails, logging, etc).
    """

    # Secret keys used to sign the tokens used for password reset
    # and email verification links. In production, load these from
    # environment variables, not hardcoded.
    reset_password_token_secret = SECRET
    verification_token_secret = SECRET

    async def on_after_register(self, user: User, request=None):
        """
        Called right after a new user successfully registers.
        Good place to: send a welcome email, log the signup event,
        create related records (e.g. a default profile), etc.
        """
        print(f"User {user.id} has registered.")
        return await super().on_after_register(user, request)

    async def on_after_forgot_password(
        self, user: User, token: str, request=None
    ):
        """
        Called when a user requests a password reset.
        `token` is the reset token embed in an email link,
        e.g. https://app.com/reset-password?token={token}
        """
        print(f"User {user.id} has requested a password reset. Token: {token}")
        return await super().on_after_forgot_password(user, token, request)

    async def on_after_reset_password(self, user: User, request=None):
        """
        Called after a user successfully resets their password
        (i.e. after they used the token from the email above).
        Good place to notify the user their password was changed.
        """
        print(f"User {user.id} has reset their password.")
        return await super().on_after_reset_password(user, request)

    async def on_after_request_verify(
        self, user: User, token: str, request=None
    ):
        """
        Called when a verification email is requested (e.g. right after
        registration if verification is required, or on manual re-request).
        `token` goes into a verification link you email to the user.
        """
        print(f"Verification requested for user {user.id}. Token: {token}")
        return await super().on_after_request_verify(user, token, request)

    async def on_after_verify(self, user: User, request=None):
        """
        Called after a user successfully verifies their email
        (clicked the link containing the token from above).
        """
        print(f"User {user.id} has been verified.")
        return await super().on_after_verify(user, request)

    async def on_after_update(
        self, user: User, update_dict: dict, request=None
    ):
        """
        Called after a user updates their own profile
        (e.g. via PATCH /users/me). update_dict shows what changed.
        """
        print(f"User {user.id} has updated their profile: {update_dict}")
        return await super().on_after_update(user, update_dict, request)

    async def on_after_login(
        self, user: User, request=None, response=None
    ):
        """
        Called every time a user successfully logs in.
        Good for updating a `last_login` timestamp or logging activity.
        """
        print(f"User {user.id} logged in.")
        return await super().on_after_login(user, request, response)
    

async def get_user_manager(user_db:SQLAlchemyUserDatabase=Depends(get_user_db)):
    yield UserManager(user_db)

bearer_transport = BearerTransport(tokenUrl="auth/jwt/login")

def get_jwt_strategy():
    return JWTStrategy(secret=SECRET,lifetime_seconds=3600)

auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)

fastapi_user = FastAPIUsers[User,uuid.UUID](get_user_manager,[auth_backend])
current_active_user = fastapi_user.current_user(active=True)