import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from sqlalchemy.orm import Session

from . import bot, whatsapp
from .config import settings
from .dashboard import router as dashboard_router
from .db import get_db, init_db

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Mundo Mole", lifespan=lifespan)
app.include_router(dashboard_router)


@app.get("/")
def raiz():
    return RedirectResponse("/admin")


@app.get("/webhook")
def verificar(
    mode: str = Query(alias="hub.mode", default=""),
    token: str = Query(alias="hub.verify_token", default=""),
    challenge: str = Query(alias="hub.challenge", default=""),
):
    if mode == "subscribe" and token == settings.verify_token:
        return PlainTextResponse(challenge)
    raise HTTPException(403, "Token inválido")


@app.post("/webhook")
async def recibir(request: Request, db: Session = Depends(get_db)):
    payload = await request.json()
    for telefono, msg in whatsapp.extraer_mensajes(payload):
        resultado = bot.procesar(db, telefono, msg)
        db.commit()
        for texto in resultado.respuestas:
            whatsapp.enviar_texto(telefono, texto)
        if resultado.avisar_dueno and settings.owner_phone:
            whatsapp.enviar_texto(settings.owner_phone, resultado.avisar_dueno)
    return {"ok": True}
