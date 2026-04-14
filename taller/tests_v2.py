"""
Tests unitarios — Monolito Modular (V2)
Demuestran que los módulos son testables de forma AISLADA gracias a las interfaces.
Estos tests son IMPOSIBLES de escribir para V1 porque crear_pedido()
accede a _db_users globalmente y llama procesar_pago() de forma directa.
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "v2"))

from modules.users.users_module    import UsuarioRepositorio, UsuarioServicio
from modules.payments.payments_module import PagoRepositorio, PagoServicio, PasarelaPago
from modules.orders.orders_module  import PedidoRepositorio, PedidoServicio, PoliticaDescuento


# ─── MOCKS (simulan dependencias sin importar los módulos reales) ─────────────

class MockUsuarioConsulta:
    """Reemplaza UsuarioServicio completo sin instanciar nada de users_module."""
    def __init__(self, tipo="REGULAR"):
        self._tipo = tipo

    def obtener_tipo_usuario(self, uid):
        return self._tipo

    def obtener_usuario(self, uid):
        return {"id": uid, "nombre": "Usuario Test", "tipo": self._tipo}


class MockPagoGateway:
    """Reemplaza PagoServicio completo. Controla si el pago aprueba o falla."""
    def __init__(self, aprueba=True):
        self._aprueba = aprueba
        self.llamadas = []

    def procesar_pago(self, pedido_id, monto, metodo):
        self.llamadas.append({"pedido_id": pedido_id, "monto": monto, "metodo": metodo})
        if self._aprueba:
            return {"id": "mock-pago-001", "estado": "APROBADO", "monto": monto}
        return {"error": "Pago rechazado por el banco"}


class MockPasarelaSiempreRechaza:
    """Pasarela que siempre rechaza — permite testear el flujo de error."""
    def cobrar(self, monto, metodo):
        return False


# ─── TESTS DE USUARIOS ────────────────────────────────────────────────────────

class TestUsuarioServicio(unittest.TestCase):

    def setUp(self):
        self.repo = UsuarioRepositorio()
        self.svc  = UsuarioServicio(self.repo)

    def test_crear_usuario_exitoso(self):
        resultado = self.svc.crear_usuario("Ana García", "ana@test.com", "VIP")
        self.assertNotIn("error", resultado)
        self.assertEqual(resultado["nombre"], "Ana García")
        self.assertEqual(resultado["tipo"], "VIP")

    def test_email_duplicado_retorna_error(self):
        self.svc.crear_usuario("Ana", "ana@test.com")
        resultado = self.svc.crear_usuario("Otro", "ana@test.com")
        self.assertIn("error", resultado)
        self.assertIn("email", resultado["error"].lower())

    def test_tipo_invalido_retorna_error(self):
        resultado = self.svc.crear_usuario("Ana", "ana@test.com", "PREMIUM")
        self.assertIn("error", resultado)

    def test_campos_vacios_retornan_error(self):
        self.assertIn("error", self.svc.crear_usuario("", ""))
        self.assertIn("error", self.svc.crear_usuario("Ana", ""))

    def test_obtener_tipo_usuario(self):
        u = self.svc.crear_usuario("Luis", "luis@test.com", "VIP")
        tipo = self.svc.obtener_tipo_usuario(u["id"])
        self.assertEqual(tipo, "VIP")

    def test_obtener_tipo_usuario_inexistente_retorna_none(self):
        self.assertIsNone(self.svc.obtener_tipo_usuario("id-inexistente"))


# ─── TESTS DE PAGOS ───────────────────────────────────────────────────────────

class TestPagoServicio(unittest.TestCase):

    def setUp(self):
        self.repo     = PagoRepositorio()
        self.pasarela = PasarelaPago()
        self.svc      = PagoServicio(self.repo, self.pasarela)

    def test_pago_exitoso(self):
        resultado = self.svc.procesar_pago("pedido-001", 150.0, "TARJETA")
        self.assertEqual(resultado["estado"], "APROBADO")
        self.assertEqual(resultado["monto"], 150.0)

    def test_monto_cero_retorna_error(self):
        resultado = self.svc.procesar_pago("pedido-001", 0, "TARJETA")
        self.assertIn("error", resultado)

    def test_monto_negativo_retorna_error(self):
        resultado = self.svc.procesar_pago("pedido-001", -50, "TARJETA")
        self.assertIn("error", resultado)

    def test_pago_rechazado_cuando_pasarela_falla(self):
        """
        Demuestra que PasarelaPago es intercambiable sin modificar PagoServicio.
        Esto es posible porque PagoServicio usa inyección de dependencias.
        """
        pasarela_mala = MockPasarelaSiempreRechaza()
        svc_con_fallo = PagoServicio(self.repo, pasarela_mala)
        resultado = svc_con_fallo.procesar_pago("pedido-002", 100.0, "TARJETA")
        self.assertEqual(resultado["estado"], "RECHAZADO")

    def test_pago_sin_pedido_id_retorna_error(self):
        resultado = self.svc.procesar_pago("", 100.0, "TARJETA")
        self.assertIn("error", resultado)


# ─── TESTS DE PEDIDOS (con mocks — no instancia usuarios ni pagos reales) ─────

class TestPedidoServicio(unittest.TestCase):

    def _hacer_svc(self, tipo_usuario="REGULAR", pago_aprueba=True):
        """
        Construye PedidoServicio con mocks.
        Demuestra que el módulo de pedidos es completamente independiente de
        users_module.py y payments_module.py — no se importa ninguna clase real.
        """
        return PedidoServicio(
            repo=PedidoRepositorio(),
            usuario_consulta=MockUsuarioConsulta(tipo_usuario),
            pago_gateway=MockPagoGateway(pago_aprueba)
        )

    def test_crear_pedido_exitoso(self):
        svc = self._hacer_svc()
        resultado = svc.crear_pedido("uid-001", [{"nombre": "Laptop", "precio": 1000, "cantidad": 1}])
        self.assertNotIn("error", resultado)
        self.assertEqual(resultado["estado"], "PAGADO")
        self.assertEqual(resultado["total"], 1000.0)

    def test_descuento_vip_aplicado_correctamente(self):
        """El descuento VIP (15%) se aplica sin necesitar el módulo de usuarios real."""
        svc = self._hacer_svc(tipo_usuario="VIP")
        resultado = svc.crear_pedido("uid-vip", [{"nombre": "Item", "precio": 200, "cantidad": 1}])
        self.assertAlmostEqual(resultado["total"], 170.0)
        self.assertEqual(resultado["descuento_aplicado"], 0.15)

    def test_usuario_regular_sin_descuento(self):
        svc = self._hacer_svc(tipo_usuario="REGULAR")
        resultado = svc.crear_pedido("uid-reg", [{"nombre": "Item", "precio": 200, "cantidad": 1}])
        self.assertEqual(resultado["total"], 200.0)
        self.assertEqual(resultado["descuento_aplicado"], 0.0)

    def test_pago_fallido_cambia_estado_pedido(self):
        """Demuestra que el flujo de error se maneja sin importar el módulo de pagos."""
        svc = self._hacer_svc(pago_aprueba=False)
        resultado = svc.crear_pedido("uid-001", [{"nombre": "Item", "precio": 50, "cantidad": 1}])
        self.assertIn("error", resultado)

    def test_usuario_inexistente_retorna_error(self):
        class MockUsuarioVacio:
            def obtener_tipo_usuario(self, uid): return None
            def obtener_usuario(self, uid): return None

        svc = PedidoServicio(PedidoRepositorio(), MockUsuarioVacio(), MockPagoGateway())
        resultado = svc.crear_pedido("uid-vacio", [{"nombre": "Item", "precio": 50, "cantidad": 1}])
        self.assertIn("error", resultado)

    def test_pedido_sin_items_retorna_error(self):
        svc = self._hacer_svc()
        resultado = svc.crear_pedido("uid-001", [])
        self.assertIn("error", resultado)

    def test_item_sin_precio_retorna_error(self):
        svc = self._hacer_svc()
        resultado = svc.crear_pedido("uid-001", [{"nombre": "Sin precio", "cantidad": 1}])
        self.assertIn("error", resultado)

    def test_pago_gateway_recibe_monto_correcto(self):
        """Verifica que el monto que llega al gateway de pagos es correcto (con descuento)."""
        mock_pago = MockPagoGateway(aprueba=True)
        svc = PedidoServicio(PedidoRepositorio(), MockUsuarioConsulta("VIP"), mock_pago)
        svc.crear_pedido("uid-001", [{"nombre": "Item", "precio": 100, "cantidad": 2}])
        self.assertEqual(len(mock_pago.llamadas), 1)
        self.assertAlmostEqual(mock_pago.llamadas[0]["monto"], 170.0)  # 200 - 15%

    def test_multiples_pedidos_independientes(self):
        svc = self._hacer_svc()
        r1 = svc.crear_pedido("u1", [{"nombre": "A", "precio": 50, "cantidad": 1}])
        r2 = svc.crear_pedido("u2", [{"nombre": "B", "precio": 80, "cantidad": 2}])
        self.assertNotEqual(r1["id"], r2["id"])
        self.assertEqual(r2["total"], 160.0)


# ─── TESTS DE POLÍTICA DE DESCUENTO (cohesión: regla de negocio aislada) ──────

class TestPoliticaDescuento(unittest.TestCase):

    def test_vip_descuento_15(self):
        self.assertEqual(PoliticaDescuento.calcular("VIP"), 0.15)

    def test_regular_sin_descuento(self):
        self.assertEqual(PoliticaDescuento.calcular("REGULAR"), 0.0)

    def test_tipo_desconocido_retorna_cero(self):
        self.assertEqual(PoliticaDescuento.calcular("GOLD"), 0.0)
        self.assertEqual(PoliticaDescuento.calcular(""), 0.0)


# ─── RUNNER ───────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    loader  = unittest.TestLoader()
    suite   = unittest.TestSuite()
    suites  = [
        TestUsuarioServicio,
        TestPagoServicio,
        TestPedidoServicio,
        TestPoliticaDescuento,
    ]
    for s in suites:
        suite.addTests(loader.loadTestsFromTestCase(s))

    runner = unittest.TextTestRunner(verbosity=2)
    resultado = runner.run(suite)

    total  = resultado.testsRun
    fallos = len(resultado.failures) + len(resultado.errors)
    print(f"\n{'='*60}")
    print(f"  {total - fallos}/{total} tests pasaron")
    if not fallos:
        print("  ✓ Todos los módulos son testables de forma aislada")
        print("  ✓ Esto demuestra que el acoplamiento se redujo realmente")
    print(f"{'='*60}")
