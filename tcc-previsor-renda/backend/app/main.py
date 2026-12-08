import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.api.predict import router as predict_router

app = FastAPI(
    title="TCC Previsor de Renda",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok"}

app.include_router(predict_router)

# Deploy em serviço único (Render): quando FRONTEND_DIST aponta para o build
# do Vite, a própria API serve o frontend na raiz. Montado por último para que
# /predict, /health, /docs e /openapi.json tenham precedência.
_frontend_dist = os.getenv("FRONTEND_DIST")
if _frontend_dist and Path(_frontend_dist).is_dir():
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")
