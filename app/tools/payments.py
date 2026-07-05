import os
import unicodedata

import requests

from app.db import SessionLocal
from app.models import Business, Order

MERCADOPAGO_PREFERENCES_URL = "https://api.mercadopago.com/checkout/preferences"
PIX_GUI = "br.gov.bcb.pix"


def generate_payment_link(order_id: int) -> dict:
    """Dispatches to a payment provider based on server config: a static Pix
    BR Code if PIX_KEY is set (demo mode, no PSP involved), otherwise Mercado
    Pago Checkout Pro. Per-business credentials
    (Business.payment_provider_keys) come later, once key encryption is in
    place."""
    pix_key = os.environ.get("PIX_KEY")
    mp_token = os.environ.get("MERCADOPAGO_ACCESS_TOKEN")
    if not pix_key and not mp_token:
        raise RuntimeError(
            "No payment provider configured on the server. Set PIX_KEY "
            "(static Pix BR Code) or MERCADOPAGO_ACCESS_TOKEN (Mercado Pago "
            "checkout) in .env."
        )

    session = SessionLocal()
    try:
        order = session.get(Order, order_id)
        if order is None:
            raise ValueError(f"No order found with id {order_id}")

        # Idempotent: re-calling for the same order returns the existing code
        # instead of generating/creating a new one.
        if order.payment_link:
            return _payment_response(order, pix_key)

        if pix_key:
            business = session.get(Business, order.business_id)
            order.payment_link = _build_pix_payload(
                key=pix_key,
                amount=order.total,
                merchant_name=business.name,
                city=os.environ.get("PIX_MERCHANT_CITY", "VITORIA"),
                txid=f"ORDER{order.id}",
            )
        else:
            order.payment_link = _create_mercadopago_preference(order, mp_token)
        session.commit()

        return _payment_response(order, pix_key)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _payment_response(order: Order, pix_key: str | None) -> dict:
    return {
        "order_id": order.id,
        "payment_method": "pix" if pix_key else "mercadopago",
        "payment_link": order.payment_link,
        "total": float(order.total),
        "status": order.status,
    }


def _create_mercadopago_preference(order: Order, access_token: str) -> str:
    preference = {
        "items": [
            {
                "title": item["name"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "currency_id": "BRL",
            }
            for item in order.items
        ],
        "external_reference": str(order.id),
    }
    response = requests.post(
        MERCADOPAGO_PREFERENCES_URL,
        json=preference,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=15,
    )
    if response.status_code not in (200, 201):
        # Surface Mercado Pago's error message but never the token.
        raise RuntimeError(
            f"Mercado Pago API error (HTTP {response.status_code}): "
            f"{response.text[:500]}"
        )
    return response.json()["init_point"]


# --- Static Pix BR Code (EMV MPM) ------------------------------------------
# Spec: Banco Central do Brasil "Manual de Padroes para Iniciacao do Pix",
# which follows EMVCo Merchant Presented Mode. The resulting string is the
# exact content a Pix QR code encodes; bank apps also accept it pasted as
# "Pix copia e cola".


def _emv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def _crc16_ccitt(payload: str) -> str:
    crc = 0xFFFF
    for byte in payload.encode("ascii"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def _ascii_upper(text: str, max_len: int) -> str:
    folded = (
        unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    )
    return folded.upper()[:max_len]


def _build_pix_payload(key, amount, merchant_name, city, txid) -> str:
    merchant_account = _emv("00", PIX_GUI) + _emv("01", key)
    payload = (
        _emv("00", "01")  # payload format indicator
        + _emv("26", merchant_account)  # merchant account info (Pix key)
        + _emv("52", "0000")  # merchant category code (unset)
        + _emv("53", "986")  # currency: BRL
        + _emv("54", f"{amount:.2f}")
        + _emv("58", "BR")
        + _emv("59", _ascii_upper(merchant_name, 25))
        + _emv("60", _ascii_upper(city, 15))
        + _emv("62", _emv("05", txid))  # additional data: reference id
        + "6304"  # CRC tag + length, included in the checksum input
    )
    return payload + _crc16_ccitt(payload)
