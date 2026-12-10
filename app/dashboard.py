import secrets
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from .config import settings
from .db import get_db
from .models import Conversacion, Pedido, PedidoItem

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
security = HTTPBasic()
ESTADOS = ["nuevo", "pagado", "entregado", "cancelado"]


def auth(cred: HTTPBasicCredentials = Depends(security)) -> None:
    ok_user = secrets.compare_digest(
        cred.username.encode(), settings.admin_user.encode()
    )
    ok_pass = secrets.compare_digest(
        cred.password.encode(), settings.admin_password.encode()
    )
    if not (ok_user and ok_pass):
        raise HTTPException(401, "No autorizado", headers={"WWW-Authenticate": "Basic"})


router = APIRouter(prefix="/admin", dependencies=[Depends(auth)])


def ventas_desde(db: Session, desde: datetime) -> tuple[int, int]:
    """(total vendido, número de pedidos) sin contar cancelados."""
    total, n = (
        db.query(func.coalesce(func.sum(Pedido.total), 0), func.count(Pedido.id))
        .filter(Pedido.fecha >= desde, Pedido.estado != "cancelado")
        .one()
    )
    return int(total), int(n)


def ventas_por_dia(db: Session, dias: int = 14) -> list[tuple[str, int]]:
    desde = (datetime.now() - timedelta(days=dias - 1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    filas = (
        db.query(func.date(Pedido.fecha), func.sum(Pedido.total))
        .filter(Pedido.fecha >= desde, Pedido.estado != "cancelado")
        .group_by(func.date(Pedido.fecha))
        .all()
    )
    mapa = {str(d): int(t) for d, t in filas}
    return [
        (
            (desde + timedelta(days=i)).strftime("%Y-%m-%d"),
            mapa.get((desde + timedelta(days=i)).strftime("%Y-%m-%d"), 0),
        )
        for i in range(dias)
    ]


def ventas_por_producto(db: Session) -> list[tuple[str, int, int]]:
    filas = (
        db.query(
            PedidoItem.nombre,
            func.sum(PedidoItem.cantidad),
            func.sum(PedidoItem.subtotal),
        )
        .join(Pedido, Pedido.id == PedidoItem.pedido_id)
        .filter(Pedido.estado != "cancelado")
        .group_by(PedidoItem.nombre)
        .order_by(func.sum(PedidoItem.subtotal).desc())
        .all()
    )
    return [(n, int(c), int(s)) for n, c, s in filas]


@router.get("")
def dashboard(request: Request, db: Session = Depends(get_db)):
    ahora = datetime.now()
    hoy = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    kpis = {
        "hoy": ventas_desde(db, hoy),
        "semana": ventas_desde(db, hoy - timedelta(days=6)),
        "mes": ventas_desde(db, hoy.replace(day=1)),
    }
    pedidos = (
        db.query(Pedido)
        .options(
            joinedload(Pedido.items),
            joinedload(Pedido.pago),
            joinedload(Pedido.cliente),
        )
        .order_by(Pedido.fecha.desc())
        .limit(100)
        .all()
    )
    humanos = db.query(Conversacion).filter_by(modo_humano=True).all()
    por_dia = ventas_por_dia(db)
    por_producto = ventas_por_producto(db)
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "kpis": kpis,
            "pedidos": pedidos,
            "humanos": humanos,
            "estados": ESTADOS,
            "dias": [d for d, _ in por_dia],
            "montos": [m for _, m in por_dia],
            "por_producto": por_producto,
            "pendientes_pago": sum(1 for p in pedidos if p.estado == "nuevo"),
        },
    )


@router.post("/pedido/{pedido_id}/estado")
def cambiar_estado(
    pedido_id: int, estado: str = Form(...), db: Session = Depends(get_db)
):
    pedido = db.get(Pedido, pedido_id)
    if not pedido or estado not in ESTADOS:
        raise HTTPException(400, "Pedido o estado inválido")
    pedido.estado = estado
    if estado == "pagado" and pedido.pago:
        pedido.pago.transferencia = True
    db.commit()
    return RedirectResponse("/admin", status_code=303)


@router.post("/conversacion/{telefono}/reactivar")
def reactivar_bot(telefono: str, db: Session = Depends(get_db)):
    conv = db.get(Conversacion, telefono)
    if conv:
        conv.modo_humano = False
        conv.estado, conv.datos = "menu", {}
        db.commit()
    return RedirectResponse("/admin", status_code=303)
