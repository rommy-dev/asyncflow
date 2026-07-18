from fastapi import FastAPI

from app.api.routes import health, files

app = FastAPI(title="AsyncFlow")

app.include_router(health.router)
app.include_router(files.router)
