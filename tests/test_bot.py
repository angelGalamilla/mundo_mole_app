import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import bot
from app.db import Base
from app.models import Conversacion, Pedido

TEL = "5217221234567"


@pytest.fixture()
def db():
    from app import models  # noqa: F401

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    yield s
    s.close()


def say(db, texto, tel=TEL, **extra):
    r = bot.procesar(db, tel, {"type": "text", "text": texto, **extra})
    db.commit()
    return r


def test_primer_mensaje_envia_menu_y_entregas(db):
    r = say(db, "hola")
    assert (
        "Enmoladas" in r.respuestas[0]
        and "Litro de mole con pechuga" in r.respuestas[0]
    )
    assert "transferencia" in r.respuestas[1]


def test_pedido_completo_con_detalle_y_pago(db):
    say(db, "hola")
    # 1 enmolada, mole rojo, con arroz
    say(db, "1")
    say(db, "1")
    say(db, "1")
    say(db, "1")
    say(db, "1")
    # 1 molaquiles, mole verde
    say(db, "2")
    say(db, "1")
    r = say(db, "2")
    assert "Total: $255" in r.respuestas[0]  # 120+15 + 120
    say(db, "1")  # agregar otro
    say(db, "5")
    say(db, "1")
    r = say(db, "1")  # 1 hojaldra rojo
    assert "Total: $305" in r.respuestas[0]
    say(db, "2")  # terminar
    r = say(db, "3")  # recoge
    assert "Pedido #1" in r.respuestas[0] and "Total: $305" in r.respuestas[0]

    pedido = db.query(Pedido).one()
    assert pedido.total == 305
    assert [
        (i.nombre.split()[0], i.cantidad, i.mole, i.arroz_extra) for i in pedido.items
    ] == [
        ("Enmoladas", 1, "rojo", True),
        ("Molaquiles,", 1, "verde", False),
        ("Hojaldra", 1, "rojo", False),
    ]
    assert pedido.pago.id_cliente == "4567" and pedido.pago.monto == 305
    assert pedido.pago.transferencia is False

    r = bot.procesar(db, TEL, {"type": "image", "media_id": "abc"})
    db.commit()
    assert pedido.pago.transferencia is True and pedido.pago.comprobante_id == "abc"


def test_domicilio_guarda_ubicacion(db):
    say(db, "hola")
    say(db, "8")
    say(db, "2")
    say(db, "2")
    say(db, "1")
    bot.procesar(db, TEL, {"type": "location", "lat": 19.25, "lon": -99.6})
    db.commit()
    p = db.query(Pedido).one()
    assert (p.tipo_entrega, p.latitud, p.total) == ("domicilio", 19.25, 170)


def test_hablar_con_persona_silencia_bot(db):
    say(db, "hola")
    r = say(db, "9")
    assert r.avisar_dueno and db.get(Conversacion, TEL).modo_humano
    assert say(db, "1").respuestas == []


def test_entrada_invalida_no_rompe(db):
    say(db, "hola")
    say(db, "1")
    assert "cantidad" in say(db, "abc").respuestas[0].lower()
