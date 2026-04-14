"""
VERSIÓN 2 — MONOLITO MODULAR
Raíz de composición: conecta módulos inyectando dependencias.
Los módulos no se importan entre sí directamente.
"""

from modules.users.users_module import (
    UsuarioRepositorio, UsuarioServicio, UsuarioControlador
)
from modules.payments.payments_module import (
    PagoRepositorio, PagoServicio, PasarelaPago, PagoControlador
)
from modules.orders.orders_module import (
    PedidoRepositorio, PedidoServicio, PedidoControlador
)


def construir_app():
    """
    Composition Root: único lugar donde los módulos se conocen.
    Usa inyección de dependencias para conectarlos sin acoplarlos.
    """
    # Instanciar módulo de usuarios
    usuario_repo = UsuarioRepositorio()
    usuario_svc  = UsuarioServicio(usuario_repo)
    usuario_ctrl = UsuarioControlador(usuario_svc)

    # Instanciar módulo de pagos
    pago_repo    = PagoRepositorio()
    pasarela     = PasarelaPago()
    pago_svc     = PagoServicio(pago_repo, pasarela)
    pago_ctrl    = PagoControlador(pago_svc)

    # Instanciar módulo de pedidos, inyectando INTERFACES de usuarios y pagos
    # PedidoServicio solo conoce los protocolos UsuarioConsulta y PagoGateway,
    # no las clases concretas.
    pedido_repo  = PedidoRepositorio()
    pedido_svc   = PedidoServicio(pedido_repo, usuario_svc, pago_svc)
    pedido_ctrl  = PedidoControlador(pedido_svc)

    return usuario_ctrl, pedido_ctrl, pago_ctrl


def demo():
    usuario_ctrl, pedido_ctrl, pago_ctrl = construir_app()

    print("=" * 60)
    print("  MONOLITO MODULAR — Demo")
    print("=" * 60)

    u1 = usuario_ctrl.post_usuario({"nombre": "Ana García", "email": "ana@test.com", "tipo": "VIP"})
    u2 = usuario_ctrl.post_usuario({"nombre": "Luis Pérez", "email": "luis@test.com", "tipo": "REGULAR"})
    print(f"\n✓ Usuarios: {u1['nombre']} ({u1['tipo']}), {u2['nombre']} ({u2['tipo']})")

    pedido1 = pedido_ctrl.post_pedido({
        "usuario_id": u1["id"],
        "items": [
            {"nombre": "Laptop", "precio": 1500, "cantidad": 1},
            {"nombre": "Mouse",  "precio": 25,   "cantidad": 2}
        ]
    })
    print(f"\n✓ Pedido 1: ${pedido1['total']} (descuento VIP {int(pedido1['descuento_aplicado']*100)}%) → {pedido1['estado']}")

    pedido2 = pedido_ctrl.post_pedido({
        "usuario_id": u2["id"],
        "items": [{"nombre": "Teclado", "precio": 80, "cantidad": 1}]
    })
    print(f"✓ Pedido 2: ${pedido2['total']} → {pedido2['estado']}")

    print(f"\n📋 Usuarios: {len(usuario_ctrl.get_usuarios())}")
    print(f"📦 Pedidos:  {len(pedido_ctrl.get_pedidos())}")
    print(f"💳 Pagos:    {len(pago_ctrl.get_pagos())}")

    print("\n✅ MEJORAS DE ACOPLAMIENTO:")
    print("  • Cada módulo tiene repositorio, servicio y controlador propios")
    print("  • PedidoServicio usa Protocol (interfaz), no clases concretas")
    print("  • La lógica de descuentos vive en PoliticaDescuento (cohesión)")
    print("  • PasarelaPago abstrae la integración externa")
    print("  • Composition Root es el único punto de ensamblaje")
    print("  • Módulos son testables de forma aislada (mock de interfaces)")


if __name__ == "__main__":
    demo()
