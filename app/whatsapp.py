import logging

import httpx

from .config import settings

log = logging.getLogger("whatsapp")
API = "https://graph.facebook.com/v21.0"


def enviar_texto(telefono: str, texto: str) -> None:
    """Envía un texto por Cloud API.

    Sin credenciales solo lo registra en el log (modo prueba).
    """
    if not settings.whatsapp_token or not settings.whatsapp_phone_id:
        log.warning("[modo prueba] -> %s: %s", telefono, texto)
        return
    try:
        r = httpx.post(
            f"{API}/{settings.whatsapp_phone_id}/messages",
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
            json={
                "messaging_product": "whatsapp",
                "to": telefono,
                "type": "text",
                "text": {"body": texto},
            },
            timeout=15,
        )
        r.raise_for_status()
    except httpx.HTTPError:
        log.exception("No se pudo enviar mensaje a %s", telefono)


def extraer_mensajes(payload: dict) -> list[tuple[str, dict]]:
    """Del webhook de Meta saca [(telefono, msg)].

    Usa el formato que espera bot.procesar.
    """
    salida = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []):
                tel, tipo = m.get("from"), m.get("type")
                if not tel:
                    continue
                if tipo == "text":
                    salida.append((tel, {"type": "text", "text": m["text"]["body"]}))
                elif tipo == "location":
                    loc = m["location"]
                    salida.append(
                        (
                            tel,
                            {
                                "type": "location",
                                "lat": loc["latitude"],
                                "lon": loc["longitude"],
                            },
                        )
                    )
                elif tipo == "image":
                    salida.append(
                        (tel, {"type": "image", "media_id": m["image"]["id"]})
                    )
                else:
                    salida.append((tel, {"type": tipo or "otro"}))
    return salida
