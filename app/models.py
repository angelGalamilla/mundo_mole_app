from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Cliente(Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    telefono: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    id_corto: Mapped[str] = mapped_column(String(4))  # últimos 4 dígitos
    nombre: Mapped[str | None] = mapped_column(String(100))
    creado: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Pedido(Base):
    __tablename__ = "pedidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    # nuevo | pagado | entregado | cancelado
    estado: Mapped[str] = mapped_column(String(20), default="nuevo")
    # domicilio | punto_medio | recoge
    tipo_entrega: Mapped[str | None] = mapped_column(String(20))
    latitud: Mapped[float | None] = mapped_column(Float)
    longitud: Mapped[float | None] = mapped_column(Float)
    notas: Mapped[str | None] = mapped_column(String(300))

    cliente: Mapped[Cliente] = relationship()
    items: Mapped[list["PedidoItem"]] = relationship(
        back_populates="pedido", cascade="all, delete-orphan"
    )
    pago: Mapped["Pago | None"] = relationship(back_populates="pedido", uselist=False)


class PedidoItem(Base):
    __tablename__ = "pedido_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"))
    producto_id: Mapped[int] = mapped_column(Integer)
    nombre: Mapped[str] = mapped_column(String(100))
    mole: Mapped[str | None] = mapped_column(String(10))
    cantidad: Mapped[int] = mapped_column(Integer)
    arroz_extra: Mapped[bool] = mapped_column(Boolean, default=False)
    precio_unit: Mapped[int] = mapped_column(Integer)
    subtotal: Mapped[int] = mapped_column(Integer)

    pedido: Mapped[Pedido] = relationship(back_populates="items")


class Pago(Base):
    __tablename__ = "pagos"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), unique=True)
    id_cliente: Mapped[str] = mapped_column(String(4))  # últimos 4 dígitos del teléfono
    monto: Mapped[int] = mapped_column(Integer)
    fecha_pedido: Mapped[datetime] = mapped_column(DateTime)
    transferencia: Mapped[bool] = mapped_column(Boolean, default=False)
    comprobante_id: Mapped[str | None] = mapped_column(String(200))

    pedido: Mapped[Pedido] = relationship(back_populates="pago")


class Conversacion(Base):
    __tablename__ = "conversaciones"

    telefono: Mapped[str] = mapped_column(String(32), primary_key=True)
    estado: Mapped[str] = mapped_column(String(20), default="inicio")
    datos: Mapped[dict] = mapped_column(JSON, default=dict)
    modo_humano: Mapped[bool] = mapped_column(Boolean, default=False)
    actualizado: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )
