"""
VERSIÓN 1 — MONOLITO ACOPLADO
Toda la lógica en un solo archivo. Sin separación de responsabilidades.
Los componentes acceden directamente entre sí.
"""

import json
import uuid
from datetime import datetime


# ─── BASE DE DATOS SIMULADA (todo en memoria, global) ─────────────────────────
_db_users    = {}
_db_orders   = {}
_db_payments = {}
_discount_rules = {"VIP": 0.15, "REGULAR": 0.0}


# ─── LÓGICA DE USUARIOS ───────────────────────────────────────────────────────
def crear_usuario(nombre, email, tipo="REGULAR"):
    if not nombre or not email:
        return {"error": "Nombre y email son requeridos"}
    for u in _db_users.values():
        if u["email"] == email:
            return {"error": "El email ya existe"}
    uid = str(uuid.uuid4())[:8]
    _db_users[uid] = {
        "id": uid,
        "nombre": nombre,
        "email": email,
        "tipo": tipo,
        "creado_en": datetime.now().isoformat()
    }
    return _db_users[uid]


def obtener_usuario(uid):
    return _db_users.get(uid)


def listar_usuarios():
    return list(_db_users.values())


# ─── LÓGICA DE PEDIDOS (accede directamente a _db_users y llama pagos) ────────
def crear_pedido(uid, items):
    # Acoplamiento: acceso directo al dict de usuarios
    if uid not in _db_users:
        return {"error": "Usuario no encontrado"}
    if not items:
        return {"error": "El pedido debe tener items"}

    # Cálculo del total mezclado con lógica de negocio
    total = 0
    for item in items:
        if "precio" not in item or "cantidad" not in item:
            return {"error": "Cada item necesita precio y cantidad"}
        total += item["precio"] * item["cantidad"]

    # Acoplamiento: acceso directo a las reglas de descuento
    tipo_usuario = _db_users[uid]["tipo"]
    descuento = _discount_rules.get(tipo_usuario, 0.0)
    total_con_descuento = total * (1 - descuento)

    oid = str(uuid.uuid4())[:8]
    _db_orders[oid] = {
        "id": oid,
        "usuario_id": uid,
        "items": items,
        "total_bruto": total,
        "descuento_aplicado": descuento,
        "total": round(total_con_descuento, 2),
        "estado": "PENDIENTE",
        "creado_en": datetime.now().isoformat()
    }

    # Acoplamiento: el módulo de pedidos llama directamente a pagar
    resultado_pago = procesar_pago(oid, total_con_descuento, "AUTOMATICO")
    if "error" in resultado_pago:
        _db_orders[oid]["estado"] = "ERROR_PAGO"
        return {"error": "Pedido creado pero pago falló", "pedido": _db_orders[oid]}

    _db_orders[oid]["estado"] = "PAGADO"
    _db_orders[oid]["pago_id"] = resultado_pago["id"]
    return _db_orders[oid]


def listar_pedidos():
    # Acoplamiento: enriquece con datos de usuario directamente
    resultado = []
    for o in _db_orders.values():
        o_copy = dict(o)
        usuario = _db_users.get(o["usuario_id"])
        o_copy["usuario_nombre"] = usuario["nombre"] if usuario else "Desconocido"
        resultado.append(o_copy)
    return resultado


def obtener_pedido(oid):
    return _db_orders.get(oid)


# ─── LÓGICA DE PAGOS (accede directamente a _db_orders) ──────────────────────
def procesar_pago(oid, monto, metodo):
    # Acoplamiento: valida directamente contra _db_orders
    if oid not in _db_orders and monto <= 0:
        return {"error": "Pedido inválido o monto incorrecto"}
    if monto <= 0:
        return {"error": "Monto debe ser positivo"}

    # Simulación de pasarela de pago mezclada con persistencia
    pid = str(uuid.uuid4())[:8]
    exito = True  # Simulado: siempre aprueba

    _db_payments[pid] = {
        "id": pid,
        "pedido_id": oid,
        "monto": round(monto, 2),
        "metodo": metodo,
        "estado": "APROBADO" if exito else "RECHAZADO",
        "procesado_en": datetime.now().isoformat()
    }
    return _db_payments[pid]


def listar_pagos():
    # Acoplamiento: enriquece con datos de pedido y usuario directamente
    resultado = []
    for p in _db_payments.values():
        p_copy = dict(p)
        pedido = _db_orders.get(p["pedido_id"])
        if pedido:
            p_copy["pedido_total"] = pedido["total"]
            usuario = _db_users.get(pedido["usuario_id"])
            p_copy["usuario_nombre"] = usuario["nombre"] if usuario else "?"
        resultado.append(p_copy)
    return resultado


# ─── INTERFAZ DE CONSOLA ──────────────────────────────────────────────────────
def demo():
    print("=" * 60)
    print("  MONOLITO ACOPLADO — Demo")
    print("=" * 60)

    u1 = crear_usuario("Ana García", "ana@test.com", "VIP")
    u2 = crear_usuario("Luis Pérez", "luis@test.com", "REGULAR")
    print(f"\n✓ Usuarios creados: {u1['nombre']}, {u2['nombre']}")

    items = [
        {"nombre": "Laptop", "precio": 1500, "cantidad": 1},
        {"nombre": "Mouse", "precio": 25, "cantidad": 2}
    ]
    pedido = crear_pedido(u1["id"], items)
    print(f"\n✓ Pedido creado: ${pedido['total']} (descuento VIP {int(pedido['descuento_aplicado']*100)}%)")
    print(f"  Estado: {pedido['estado']}")

    pedido2 = crear_pedido(u2["id"], [{"nombre": "Teclado", "precio": 80, "cantidad": 1}])
    print(f"\n✓ Pedido 2: ${pedido2['total']} | Estado: {pedido2['estado']}")

    print(f"\n📋 Usuarios: {len(listar_usuarios())}")
    print(f"📦 Pedidos:  {len(listar_pedidos())}")
    print(f"💳 Pagos:    {len(listar_pagos())}")

    print("\n⚠  PROBLEMAS DE ACOPLAMIENTO:")
    print("  • crear_pedido() accede directamente a _db_users")
    print("  • crear_pedido() llama directamente a procesar_pago()")
    print("  • procesar_pago() depende de _db_orders")
    print("  • Reglas de descuento viven junto a lógica de pedidos")
    print("  • Imposible probar módulos de forma aislada")


if __name__ == "__main__":
    demo()
