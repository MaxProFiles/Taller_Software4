"""
MÓDULO: pedidos
Capas: Repositorio → Servicio → Controlador
Se comunica con usuarios y pagos SOLO a través de interfaces (protocolos),
nunca importando sus repos ni accediendo a sus dicts internos.
"""

import uuid
from datetime import datetime
from dataclasses import dataclass, asdict, field
from typing import Optional, Protocol


# ─── INTERFACES (Puertos) — desacopla pedidos de otros módulos ────────────────
class UsuarioConsulta(Protocol):
    """Lo que pedidos necesita saber de usuarios."""
    def obtener_tipo_usuario(self, uid: str) -> Optional[str]: ...
    def obtener_usuario(self, uid: str) -> Optional[dict]: ...


class PagoGateway(Protocol):
    """Lo que pedidos necesita de pagos."""
    def procesar_pago(self, pedido_id: str, monto: float, metodo: str) -> dict: ...


# ─── MODELO ───────────────────────────────────────────────────────────────────
@dataclass
class Pedido:
    id: str
    usuario_id: str
    items: list
    total_bruto: float
    descuento_aplicado: float
    total: float
    estado: str
    pago_id: Optional[str]
    creado_en: str

    def to_dict(self):
        return asdict(self)


# ─── POLÍTICA DE DESCUENTOS (cohesión: regla de negocio en su lugar) ──────────
class PoliticaDescuento:
    _REGLAS = {"VIP": 0.15, "REGULAR": 0.0}

    @classmethod
    def calcular(cls, tipo_usuario: str) -> float:
        return cls._REGLAS.get(tipo_usuario, 0.0)


# ─── REPOSITORIO ──────────────────────────────────────────────────────────────
class PedidoRepositorio:
    def __init__(self):
        self._store: dict[str, Pedido] = {}

    def guardar(self, pedido: Pedido) -> Pedido:
        self._store[pedido.id] = pedido
        return pedido

    def actualizar_estado(self, oid: str, estado: str, pago_id: str = None) -> Optional[Pedido]:
        p = self._store.get(oid)
        if not p:
            return None
        p.estado = estado
        if pago_id:
            p.pago_id = pago_id
        return p

    def buscar_por_id(self, oid: str) -> Optional[Pedido]:
        return self._store.get(oid)

    def listar(self) -> list[Pedido]:
        return list(self._store.values())


# ─── SERVICIO ─────────────────────────────────────────────────────────────────
class PedidoServicio:
    def __init__(
        self,
        repo: PedidoRepositorio,
        usuario_consulta: UsuarioConsulta,
        pago_gateway: PagoGateway
    ):
        self._repo = repo
        self._usuarios = usuario_consulta   # interfaz, no módulo concreto
        self._pagos = pago_gateway          # interfaz, no módulo concreto

    def crear_pedido(self, uid: str, items: list) -> dict:
        usuario = self._usuarios.obtener_usuario(uid)
        if not usuario:
            return {"error": "Usuario no encontrado"}
        if not items:
            return {"error": "El pedido debe tener items"}

        # Validar y calcular total
        total = 0.0
        for item in items:
            if "precio" not in item or "cantidad" not in item:
                return {"error": "Cada item necesita precio y cantidad"}
            total += item["precio"] * item["cantidad"]

        # Política de descuento en su propio lugar
        tipo = self._usuarios.obtener_tipo_usuario(uid) or "REGULAR"
        descuento = PoliticaDescuento.calcular(tipo)
        total_final = round(total * (1 - descuento), 2)

        oid = str(uuid.uuid4())[:8]
        pedido = Pedido(
            id=oid,
            usuario_id=uid,
            items=items,
            total_bruto=total,
            descuento_aplicado=descuento,
            total=total_final,
            estado="PENDIENTE",
            pago_id=None,
            creado_en=datetime.now().isoformat()
        )
        self._repo.guardar(pedido)

        # Delegar pago a través de la interfaz (no llamada directa)
        resultado_pago = self._pagos.procesar_pago(oid, total_final, "AUTOMATICO")
        if "error" in resultado_pago:
            self._repo.actualizar_estado(oid, "ERROR_PAGO")
            return {"error": "Pedido creado pero pago falló", "pedido": pedido.to_dict()}

        self._repo.actualizar_estado(oid, "PAGADO", resultado_pago["id"])
        return self._repo.buscar_por_id(oid).to_dict()

    def listar_pedidos(self) -> list[dict]:
        pedidos = []
        for p in self._repo.listar():
            d = p.to_dict()
            # Enriquece sin acoplarse: usa interfaz pública
            usuario = self._usuarios.obtener_usuario(p.usuario_id)
            d["usuario_nombre"] = usuario["nombre"] if usuario else "Desconocido"
            pedidos.append(d)
        return pedidos

    def obtener_pedido(self, oid: str) -> Optional[dict]:
        p = self._repo.buscar_por_id(oid)
        return p.to_dict() if p else None


# ─── CONTROLADOR ──────────────────────────────────────────────────────────────
class PedidoControlador:
    def __init__(self, servicio: PedidoServicio):
        self._svc = servicio

    def post_pedido(self, payload: dict) -> dict:
        return self._svc.crear_pedido(
            payload.get("usuario_id", ""),
            payload.get("items", [])
        )

    def get_pedidos(self) -> list[dict]:
        return self._svc.listar_pedidos()

    def get_pedido(self, oid: str) -> dict:
        result = self._svc.obtener_pedido(oid)
        return result or {"error": "Pedido no encontrado"}
