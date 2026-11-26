from fastapi import FastAPI

from app.api.routes import auth, files, health, jobs

app = FastAPI(title="AsyncFlow")

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(files.router)
app.include_router(jobs.router)
