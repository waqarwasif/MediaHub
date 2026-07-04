# MediaHub (Simple Social)

MediaHub is a lightweight, full-stack social media application. It allows users to create accounts, log in, upload media (images and videos) with captions, and view a feed of all users' posts. 

## 🏗️ Architecture

The project is built using a modern Python stack, divided into a FastAPI backend and a Streamlit frontend.

### Tech Stack
- **Backend Framework**: FastAPI
- **Frontend Framework**: Streamlit
- **Database**: SQLite (Async via `aiosqlite`)
- **ORM**: SQLAlchemy
- **Authentication**: `fastapi-users` (JWT-based authentication)
- **Media Storage**: ImageKit (for image/video hosting and on-the-fly transformations)

---

## 📂 Project Structure

```text
MediaHub/
├── app/
│   ├── app.py          # FastAPI application entry point, route definitions (/upload, /feed, /posts)
│   ├── db.py           # Database configuration, SQLAlchemy models (User, Post)
│   ├── images.py       # ImageKit configuration and initialization
│   ├── schemas.py      # Pydantic models for request/response validation
│   └── users.py        # User management, authentication strategies (fastapi-users)
├── .env                # Environment variables (ImageKit keys, Database URL, etc.)
├── frontend.py         # Streamlit frontend application
├── main.py             # Uvicorn server runner script
├── pyproject.toml      # Project metadata and dependencies (uv/pip)
└── README.md           # Project documentation
```

---

## 🔐 Authentication Flow

The application uses **JWT (JSON Web Tokens)** for stateless authentication.
1. Users register through the Streamlit UI, calling the FastAPI `/auth/register` endpoint.
2. Users log in via `/auth/jwt/login`, receiving an `access_token`.
3. The Streamlit frontend stores this token in the `st.session_state` and attaches it as a `Bearer` token in the `Authorization` header for subsequent API requests to protected endpoints (`/upload`, `/feed`, `/users/me`).

---

## 💾 Database Schema

The database relies on two primary SQLAlchemy models:

### `User` Table
Handles user identity and authentication credentials.
- `id`: UUID (Primary Key)
- `email`: String (Unique)
- `hashed_password`: String
- `is_active`, `is_superuser`, `is_verified`: Booleans for access control.

### `Post` Table
Represents media uploads shared by users.
- `id`: UUID (Primary Key)
- `user_id`: UUID (Foreign Key linking to `User`)
- `caption`: Text (Optional message)
- `url`: String (Direct URL to the ImageKit asset)
- `file_type`: String (e.g., `image` or `video`)
- `file_name`: String (Original or assigned filename)
- `created_at`: DateTime (Time of upload)

---

## 📸 Media Handling (ImageKit)

Media uploads are handled efficiently:
1. The user uploads a file through Streamlit (`frontend.py`).
2. The FastAPI endpoint (`/upload`) receives the file, saves it to a temporary location, and uploads it directly to **ImageKit** via the Python SDK.
3. ImageKit returns a public CDN URL, which is saved in the SQLite database alongside the post metadata.
4. When rendering the feed, ImageKit's URL-based transformation features are utilized:
   - **Images**: Dynamically overlays the caption text on the image.
   - **Videos**: Pads and resizes videos to maintain a consistent feed layout (e.g., `w-400,h-200,cm-pad_resize,bg-blurred`).

---

## 🚀 Running the Project locally

### 1. Prerequisites
- Python 3.14+
- `uv` or `pip` for dependency management

### 2. Environment Setup
Create a `.env` file in the root directory. You will need ImageKit credentials:
```env
IMAGEKIT_PUBLIC_KEY=your_public_key
IMAGEKIT_PRIVATE_KEY=your_private_key
IMAGEKIT_URL_ENDPOINT=your_url_endpoint
```

### 3. Install Dependencies
```bash
# If using uv
uv sync
```

### 4. Start the Application
You need to run both the FastAPI backend server and the Streamlit frontend.

**Start the Backend:**
```bash
python main.py
# Server runs at http://localhost:8000
```

**Start the Frontend:**
Open a new terminal window and run:
```bash
streamlit run frontend.py
# Frontend runs at http://localhost:8501
```

---

## 📡 API Endpoints Summary

### Authentication Routes
- `POST /auth/register`: Register a new user
- `POST /auth/jwt/login`: Authenticate and receive a JWT
- `POST /auth/jwt/logout`: Invalidate the current session
- `POST /auth/forgot-password`: Request a password reset
- `POST /auth/reset-password`: Complete a password reset
- `POST /auth/request-verify-token`: Request an email verification token
- `POST /auth/verify`: Verify an email

### User Routes
- `GET /users/me`: Fetch current user info
- `PATCH /users/me`: Update current user
- `GET /users/{id}`: Fetch user by ID
- `PATCH /users/{id}`: Update user
- `DELETE /users/{id}`: Delete user

### Application Routes
- `POST /upload`: Upload an image or video with a caption
- `GET /feed`: Retrieve all posts sorted by newest first
- `DELETE /posts/{post_id}`: Delete a specific post (must be the owner)
