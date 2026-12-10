from .config import settings

ARROZ_EXTRA = 15

# mole=True -> se pregunta rojo o verde; arroz=True -> se ofrece arroz extra (+$15)
PRODUCTOS = {
    1: {
        "nombre": "Enmoladas rellenas de pollo con mole",
        "precio": 120,
        "mole": True,
        "arroz": True,
    },
    2: {
        "nombre": "Molaquiles, totopos con pollo y mole",
        "precio": 120,
        "mole": True,
        "arroz": False,
    },
    3: {
        "nombre": "Torta de mole con arroz y mole con pollo",
        "precio": 50,
        "mole": True,
        "arroz": False,
    },
    4: {"nombre": "Torta de molaquiles", "precio": 65, "mole": True, "arroz": False},
    5: {
        "nombre": "Hojaldra rellena de pollo con mole",
        "precio": 50,
        "mole": True,
        "arroz": False,
    },
    6: {
        "nombre": "Litro de mole ya preparado",
        "precio": 125,
        "mole": True,
        "arroz": False,
    },
    7: {
        "nombre": "Litro de mole con pechuga deshebrada",
        "precio": 255,
        "mole": True,
        "arroz": False,
    },
    8: {
        "nombre": "Bote de arroz rojo a la jardinera de a litro",
        "precio": 85,
        "mole": False,
        "arroz": False,
    },
}


def texto_menu() -> str:
    lineas = ["*Menú Mundo Mole* 🌶️", ""]
    for num, p in PRODUCTOS.items():
        lineas.append(f"{num}. {p['nombre']} ${p['precio']}")
    lineas += [
        "",
        "Todo en mole rojo o mole verde (excepto el arroz).",
        f"Arroz en enmoladas por ${ARROZ_EXTRA} extra.",
        "",
        "🎄 De temporada: Romeritos sobre pedido (escribe *romeritos*).",
        "",
        "Para pedir, responde con el *número* del producto.",
        "Escribe *9* para hablar con una persona.",
    ]
    return "\n".join(lineas)


def texto_entregas() -> str:
    return (
        "*Entregas*\n"
        "1. A domicilio: compártenos tu ubicación (para encontrarla en Google Maps) "
        "y así saber si tenemos cobertura y cotizarte la entrega.\n"
        "2. Entregar en un punto intermedio conveniente para ambos.\n"
        "3. Puedes venir a nuestra ubicación en San Salvador Tizatlalli, Metepec.\n\n"
        "Al hacer tu pedido te pedimos por favor hacer *transferencia*, porque no "
        "manejamos efectivo. ¡Gracias por tu comprensión!"
    )


def texto_transferencia() -> str:
    return f"Datos para transferencia:\n{settings.datos_transferencia}"
