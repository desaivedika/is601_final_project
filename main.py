"""FastAPI application: user accounts, calculation BREAD routes, and the calculator page."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError

from app import operations
from app.database import Base, engine
from app.routes import calculations, users

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create database tables on startup. The calculator still works if the DB is down."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables are ready")
    except OperationalError as exc:  # pragma: no cover
        logger.warning("Database not reachable at startup: %s", exc)
    yield


app = FastAPI(title="FastAPI Calculator with Users and Calculations", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")

# API routers. They are registered before the calculator's catch-all "/{operation}"
# route below, so paths like /calculations are matched by the right router.
app.include_router(users.router)
app.include_router(calculations.router)


class OperationRequest(BaseModel):
    """Two operands for a calculator operation."""

    a: float
    b: float


class OperationResponse(BaseModel):
    """Result of a calculator operation."""

    result: float


@app.get("/", include_in_schema=False)
def index(request: Request):
    """Serve the calculator web page."""
    return templates.TemplateResponse(request, "index.html")

@app.get("/register", include_in_schema=False)
def register_page(request: Request):
    """Serve the registration page."""
    return templates.TemplateResponse(request, "register.html")


@app.get("/login", include_in_schema=False)
def login_page(request: Request):
    """Serve the login page."""
    return templates.TemplateResponse(request, "login.html")
@app.get("/dashboard", include_in_schema=False)
def dashboard_page(request: Request):
    """Serve the calculations dashboard (Browse, Read, Edit, Add, Delete)."""
    return templates.TemplateResponse(request, "dashboard.html")
@app.get("/profile", include_in_schema=False)
def profile_page(request: Request):
    """Serve the profile page (update username/email, change password)."""
    return templates.TemplateResponse(request, "profile.html")

@app.get("/health", tags=["Health"])
def health():
    """Simple health check used by Docker."""
    return {"status": "ok"}


OPERATIONS = {
    "add": operations.add,
    "subtract": operations.subtract,
    "multiply": operations.multiply,
    "divide": operations.divide,
}


@app.post("/{operation}", response_model=OperationResponse, tags=["Quick calculator"])
def calculate(operation: str, payload: OperationRequest):
    """Run add, subtract, multiply or divide without saving (used by the web page)."""
    func = OPERATIONS.get(operation)
    if func is None:
        raise HTTPException(status_code=404, detail=f"Unknown operation: {operation}")
    try:
        result = func(payload.a, payload.b)
    except ValueError as exc:
        logger.error("%s failed: %s", operation, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    logger.info("%s(%s, %s) = %s", operation, payload.a, payload.b, result)
    return OperationResponse(result=result)


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)