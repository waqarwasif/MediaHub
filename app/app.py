from fastapi import FastAPI, HTTPException, File, UploadFile, Depends, Form
from app.schemas import PostCreate, PostResponse,UserCreate,UserRead,UserUpdate
from app.db import Post, create_db_and_tables, get_async_session,User
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager
from sqlalchemy import select
from app.images import imagekit  # pre-configured ImageKit client instance

# from imagekitio.models.UploadFileRequestOptions import UploadFileRequestOptions
import shutil
import os
import uuid
import tempfile
from app.users import auth_backend,current_active_user,fastapi_user


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan hook — runs once on startup (before yield) and once
    on shutdown (after yield, if there were cleanup code there).
    Here it's just used to ensure DB tables exist before serving requests.
    """
    await create_db_and_tables()
    yield  # app runs and serves requests here; code after yield would run on shutdown


app = FastAPI(lifespan=lifespan)

# --- Auth (login/logout via JWT) ---
app.include_router(
    fastapi_user.get_auth_router(auth_backend),
    prefix="/auth/jwt",
    tags=["auth"],
)

# --- Registration ---
app.include_router(
    fastapi_user.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"],
)

# --- Forgot / reset password ---
app.include_router(
    fastapi_user.get_reset_password_router(),
    prefix="/auth",
    tags=["auth"],
)

# --- Email verification ---
app.include_router(
    fastapi_user.get_verify_router(UserRead),
    prefix="/auth",
    tags=["auth"],
)

# --- Current user management (read/update/delete "me", and admin user management) ---
app.include_router(
    fastapi_user.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["users"],
)

@app.post("/upload")
async def upload_post(
    file: UploadFile = File(...),  # the uploaded file (multipart/form-data)
    caption: str = Form(""),  # optional text field, defaults to empty string
    user:User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),  # injected DB session
):
    temp_file_path = None  # tracked so we can clean it up in `finally` even on error

    try:
        # Write the uploaded file to a temporary file on disk.
        # delete=False because we need the file to still exist after this
        # block closes, so we can reopen and read it below.
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=os.path.splitext(file.filename)[1]
        ) as temp_file:
            shutil.copyfileobj(
                file.file, temp_file
            )  # stream copy, avoids loading whole file into memory at once
            temp_file_path = temp_file.name

        # Reopen the temp file and read its full contents as bytes,
        # since imagekit's upload() expects raw bytes here.
        with open(temp_file_path, "rb") as f:
            file_data = f.read()

        # Upload the file bytes to ImageKit (external CDN/storage service).
        upload_result = imagekit.files.upload(
            file=file_data,
            file_name=file.filename,
            use_unique_file_name=True,  # avoids filename collisions on ImageKit's end
            tags=["backend upload"],
        )

        # Only proceed if ImageKit actually gave back a usable URL.
        if hasattr(upload_result, "url") and upload_result.url:
            post = Post(
                user_id=user.id,
                caption=caption,
                url=upload_result.url,
                # Classify as "video" or "image" based on the MIME type
                # the client sent (e.g. "video/mp4" -> "video").
                file_type=(
                    "video" if file.content_type.startswith("video/") else "image"
                ),
                # Prefer the name ImageKit assigned (since use_unique_file_name=True
                # means it may differ from the original), fall back to original name.
                file_name=(
                    upload_result.name
                    if hasattr(upload_result, "name")
                    else file.filename
                ),
            )
            session.add(post)
            await session.commit()
            await session.refresh(
                post
            )  # reload post from DB to get generated fields (id, created_at)
            return post  # FastAPI will serialize the SQLAlchemy object's attributes to JSON

        # If ImageKit didn't return a URL, treat it as a failed upload.
        raise HTTPException(
            status_code=500, detail="Failed to upload asset to ImageKit"
        )

    except Exception as e:
        # Catch-all: log the real error server-side, but return a generic
        # message to the client (avoids leaking internals).
        print(f"Upload execution failed: {str(e)}")
        raise HTTPException(
            status_code=500, detail="Error occurred while processing the file"
        )

    finally:
        # Always clean up the temp file and close the upload stream,
        # whether the request succeeded or failed.
        if temp_file_path and os.path.exists(temp_file_path):
            os.unlink(temp_file_path)
        file.file.close()


@app.get("/feed")
async def get_feed(
    session: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
):
    # SELECT * FROM posts ORDER BY created_at DESC
    result = await session.execute(select(Post).order_by(Post.created_at.desc()))

    # result.all() returns a list of Row objects (tuples), even for a
    # single-entity select — row[0] pulls out the actual Post instance.
    posts = [row[0] for row in result.all()]

    result =await session.execute(select(User))
    users = [row[0] for row in result.all()]
    user_dict = {u.id:u.email for u in users}

    # Manually convert each ORM object into a plain JSON-safe dict,
    # since UUID and datetime objects aren't natively JSON serializable.
    post_data = []
    for post in posts:
        post_data.append(
            {
                "id": str(post.id),  # UUID -> string
                "user_id":str(post.user_id),
                "caption": post.caption,
                "url": post.url,
                "file_type": post.file_type,
                "file_name": post.file_name,
                "created_at": post.created_at.isoformat(),  # datetime -> ISO 8601 string
                "is_owner":post.user_id == user.id,
                "email":user_dict.get(post.user_id,"Unknown"),
            }
        )
    return {"posts": post_data}


# delete
@app.delete("/posts/{post_id}")
async def delete_post(
    post_id: str,
    session: AsyncSession = Depends(get_async_session),
    user: User = Depends(current_active_user),
):
    try:
        post_uuid = uuid.UUID(post_id)  # Convert string to UUID

        result = await session.execute(select(Post).where(Post.id == post_uuid))

        post = result.scalars().first()

        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        if post.user_id != user.id:
            raise HTTPException(status_code=403,detail="You don't have access to delete this post")
        await session.delete(post)
        await session.commit()

        return {"message": "Post deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500,detail=str(e))
