from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

try:
    from .database import Database
    from .routers import auth, products
except ImportError:
    from database import Database
    from routers import auth, products

app = FastAPI(title="ShopEase API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(auth.router)
app.include_router(products.router)


@app.get("/health/db")
def database_health(db: Database):
    with db.cursor() as cursor:
        cursor.execute("SELECT DATABASE()")
        (database_name,) = cursor.fetchone()
    return {"database": database_name, "status": "DB Connected"}


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.method == "POST" and request.url.path == "/auth/register":
        # Return validation messages without echoing submitted values
        detail = [
            {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detail})
    return await request_validation_exception_handler(request, exc)


@app.get("/test-db")
def test_db(db: Database):
    with db.cursor() as cursor:
        cursor.execute("SELECT 1")
        result = cursor.fetchone()
    return {"status": "Connected to MYSQL", "result": result}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, port=8005)