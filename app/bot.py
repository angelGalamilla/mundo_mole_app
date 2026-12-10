"""Máquina de estados de la conversación. Función pura sobre la BD: no envía nada."""

import copy
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from . import menu
from .models import Cliente, Conversacion, Pago, Pedido, PedidoItem

PALABRAS_HUMANO = {"persona", "humano", "asesor", "agente", "hablar con una persona"}
PALABRAS_MENU = {
    "menu",
    "menú",
    "hola",
    "buenas",
    "buenos dias",
    "buenas tardes",
    "buenas noches",
}


@dataclass
class Resultado:
    respuestas: list[str] = field(default_factory=list)
    avisar_dueno: str | None = None


def subtotal(item: dict) -> int:
    p = menu.PRODUCTOS[item["producto_id"]]
    unit = p["precio"] + (menu.ARROZ_EXTRA if item.get("arroz") else 0)
    return unit * item["cantidad"]


def total_carrito(carrito: list[dict]) -> int:
    return sum(subtotal(i) for i in carrito)


def describe_item(item: dict) -> str:
    p = menu.PRODUCTOS[item["producto_id"]]
    extra = ""
    if item.get("mole"):
        extra += f" ({item['mole']})"
    if item.get("arroz"):
        extra += f" + arroz (+${menu.ARROZ_EXTRA} c/u)"
    return f"{item['cantidad']} x {p['nombre']}{extra} = ${subtotal(item)}"


def resumen(carrito: list[dict]) -> str:
    lineas = [describe_item(i) for i in carrito]
    lineas.append(f"*Total: ${total_carrito(carrito)}*")
    return "\n".join(lineas)


def _conversacion(db: Session, telefono: str) -> Conversacion:
    conv = db.get(Conversacion, telefono)
    if conv is None:
        conv = Conversacion(
            telefono=telefono, estado="inicio", datos={}, modo_humano=False
        )
        db.add(conv)
    return conv


def _cliente(db: Session, telefono: str) -> Cliente:
    cli = db.query(Cliente).filter_by(telefono=telefono).one_or_none()
    if cli is None:
        cli = Cliente(telefono=telefono, id_corto=telefono[-4:])
        db.add(cli)
        db.flush()
    return cli


def _pasar_a_humano(conv: Conversacion, telefono: str, motivo: str) -> Resultado:
    conv.modo_humano = True
    conv.estado = "humano"
    return Resultado(
        ["Con gusto, en un momento te atiende una persona 🙌"],
        avisar_dueno=f"{motivo}: https://wa.me/{telefono}",
    )


def _finalizar_pedido(db: Session, conv: Conversacion, telefono: str) -> Resultado:
    datos = conv.datos
    carrito = datos["carrito"]
    cli = _cliente(db, telefono)
    total = total_carrito(carrito)
    pedido = Pedido(
        cliente_id=cli.id,
        total=total,
        estado="nuevo",
        tipo_entrega=datos.get("entrega"),
        latitud=datos.get("lat"),
        longitud=datos.get("lon"),
        notas=datos.get("notas"),
    )
    for it in carrito:
        p = menu.PRODUCTOS[it["producto_id"]]
        pedido.items.append(
            PedidoItem(
                producto_id=it["producto_id"],
                nombre=p["nombre"],
                mole=it.get("mole"),
                cantidad=it["cantidad"],
                arroz_extra=bool(it.get("arroz")),
                precio_unit=p["precio"] + (menu.ARROZ_EXTRA if it.get("arroz") else 0),
                subtotal=subtotal(it),
            )
        )
    db.add(pedido)
    db.flush()
    pedido.pago = Pago(
        id_cliente=cli.id_corto,
        monto=total,
        fecha_pedido=pedido.fecha or datetime.now(),
        transferencia=False,
    )
    conv.estado = "pago"
    conv.datos = {"pedido_id": pedido.id}

    entrega = {
        "domicilio": "A domicilio (te cotizamos el envío según tu ubicación)",
        "punto_medio": "Punto intermedio",
        "recoge": "Recoges en San Salvador Tizatlalli, Metepec",
    }.get(pedido.tipo_entrega, "")
    msg = (
        f"✅ Pedido #{pedido.id} registrado\n{resumen(carrito)}\nEntrega: {entrega}\n\n"
        f"{menu.texto_transferencia()}\n\n"
        "Por favor envíanos la *foto del comprobante* de tu transferencia por aquí."
    )
    aviso = f"Nuevo pedido #{pedido.id} de ...{cli.id_corto} por ${total}"
    return Resultado([msg], avisar_dueno=aviso)


def _preguntar_mas() -> str:
    return "¿Algo más?\n1. Agregar otro producto\n2. Terminar pedido"


def _siguiente_tras_item(conv: Conversacion) -> Resultado:
    """El item pendiente ya está completo: pasa al carrito."""
    datos = copy.deepcopy(conv.datos)
    datos["carrito"].append(datos.pop("pendiente"))
    conv.datos = datos
    conv.estado = "mas"
    return Resultado(
        [f"Agregado ✅\n\n{resumen(datos['carrito'])}\n\n{_preguntar_mas()}"]
    )


def procesar(db: Session, telefono: str, msg: dict) -> Resultado:
    """msg: {"type": "text"|"location"|"image", "text", "lat", "lon", "media_id"}"""
    conv = _conversacion(db, telefono)
    if conv.modo_humano:
        return Resultado()

    tipo = msg.get("type")
    texto = (msg.get("text") or "").strip().lower()

    # Comandos globales
    if tipo == "text":
        if texto in PALABRAS_HUMANO:
            return _pasar_a_humano(
                conv, telefono, "Cliente pide hablar con una persona"
            )
        if texto == "romeritos":
            return _pasar_a_humano(conv, telefono, "Cliente pregunta por Romeritos")
        if texto == "cancelar":
            conv.estado, conv.datos = "menu", {}
            return Resultado(["Pedido cancelado. Escribe *menu* cuando quieras pedir."])
        if texto in PALABRAS_MENU and conv.estado != "pago":
            conv.estado, conv.datos = "menu", {}
            return Resultado([menu.texto_menu(), menu.texto_entregas()])

    estado = conv.estado
    datos = copy.deepcopy(
        conv.datos or {}
    )  # copia profunda: si no, SQLAlchemy no detecta el cambio

    if estado == "inicio":
        conv.estado = "menu"
        return Resultado([menu.texto_menu(), menu.texto_entregas()])

    if estado == "pago":
        if tipo == "image":
            pedido = db.get(Pedido, datos.get("pedido_id"))
            if pedido and pedido.pago:
                pedido.pago.transferencia = True
                pedido.pago.comprobante_id = msg.get("media_id")
            conv.estado, conv.datos = "menu", {}
            return Resultado(
                [
                    "Recibimos tu comprobante 🙏 "
                    "En cuanto confirmemos el pago te avisamos."
                ],
                avisar_dueno=f"Comprobante recibido pedido #{datos.get('pedido_id')}",
            )
        if texto in PALABRAS_MENU:
            conv.estado, conv.datos = "menu", {}
            return Resultado([menu.texto_menu()])
        return Resultado(
            [
                "Estamos esperando la foto de tu comprobante. "
                "Escribe *menu* para otro pedido."
            ]
        )

    if estado == "menu":
        if texto == "9":
            return _pasar_a_humano(
                conv, telefono, "Cliente pide hablar con una persona"
            )
        if texto.isdigit() and int(texto) in menu.PRODUCTOS:
            n = int(texto)
            datos.setdefault("carrito", [])
            datos["pendiente"] = {"producto_id": n}
            conv.datos, conv.estado = datos, "cantidad"
            return Resultado([f"{menu.PRODUCTOS[n]['nombre']}\n¿Cuántos quieres?"])
        return Resultado(
            ["No te entendí 😅 Responde con el número del producto.", menu.texto_menu()]
        )

    if estado == "cantidad":
        if not texto.isdigit() or not 1 <= int(texto) <= 50:
            return Resultado(["Escribe la cantidad con un número (1 a 50)."])
        pend = datos["pendiente"]
        pend["cantidad"] = int(texto)
        conv.datos = datos
        if menu.PRODUCTOS[pend["producto_id"]]["mole"]:
            conv.estado = "mole"
            return Resultado(["¿Qué mole?\n1. Rojo\n2. Verde"])
        return _siguiente_tras_item(conv)

    if estado == "mole":
        eleccion = {"1": "rojo", "rojo": "rojo", "2": "verde", "verde": "verde"}.get(
            texto
        )
        if not eleccion:
            return Resultado(["Responde 1 para rojo o 2 para verde."])
        pend = datos["pendiente"]
        pend["mole"] = eleccion
        conv.datos = datos
        if menu.PRODUCTOS[pend["producto_id"]]["arroz"]:
            conv.estado = "arroz"
            return Resultado([f"¿Con arroz? (+${menu.ARROZ_EXTRA} c/u)\n1. Sí\n2. No"])
        return _siguiente_tras_item(conv)

    if estado == "arroz":
        eleccion = {"1": True, "si": True, "sí": True, "2": False, "no": False}.get(
            texto
        )
        if eleccion is None:
            return Resultado(["Responde 1 para sí o 2 para no."])
        datos["pendiente"]["arroz"] = eleccion
        conv.datos = datos
        return _siguiente_tras_item(conv)

    if estado == "mas":
        if texto == "1":
            conv.estado = "menu"
            return Resultado([menu.texto_menu()])
        if texto == "2":
            conv.estado = "entrega"
            return Resultado(
                [
                    "¿Cómo quieres recibir tu pedido?\n"
                    "1. A domicilio\n"
                    "2. Punto intermedio\n"
                    "3. Recoger en San Salvador Tizatlalli, Metepec"
                ]
            )
        return Resultado(["Responde 1 para agregar otro producto o 2 para terminar."])

    if estado == "entrega":
        if texto == "1":
            datos["entrega"] = "domicilio"
            conv.datos, conv.estado = datos, "ubicacion"
            return Resultado(
                [
                    "Compártenos tu ubicación (📎 > Ubicación) "
                    "para revisar cobertura y cotizar el envío."
                ]
            )
        if texto == "2":
            datos["entrega"] = "punto_medio"
            conv.datos, conv.estado = datos, "punto"
            return Resultado(
                [
                    "¿En qué punto te queda bien? "
                    "Escribe la referencia o comparte la ubicación."
                ]
            )
        if texto == "3":
            datos["entrega"] = "recoge"
            conv.datos = datos
            return _finalizar_pedido(db, conv, telefono)
        return Resultado(["Responde 1, 2 o 3."])

    if estado in ("ubicacion", "punto"):
        if tipo == "location":
            datos["lat"], datos["lon"] = msg.get("lat"), msg.get("lon")
        elif tipo == "text" and texto:
            datos["notas"] = msg.get("text")[:300]
        else:
            return Resultado(["Envíanos tu ubicación o escribe la referencia."])
        conv.datos = datos
        return _finalizar_pedido(db, conv, telefono)

    # Estado desconocido: reinicia
    conv.estado, conv.datos = "menu", {}
    return Resultado([menu.texto_menu()])
