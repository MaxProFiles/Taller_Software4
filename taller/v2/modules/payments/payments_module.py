"""
MÓDULO: pagos
Capas: Repositorio → Servicio → Controlador
Recibe datos primitivos; no importa nada de usuarios ni pedidos.
"""

import uuid
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional


# ─── MODELO ───────────────────────────────────────────────────────────────────
@dataclass
class Pago:
    id: str
    pedido_id: str
    monto: float
    metodo: str
    estado: str          # "APROBADO" | "RECHAZADO"
    procesado_en: str

    def to_dict(self):
        return asdict(self)


# ─── REPOSITORIO ──────────────────────────────────────────────────────────────
class PagoRepositorio:
    def __init__(self):
        self._store: dict[str, Pago] = {}

    def guardar(self, pago: Pago) -> Pago:
        self._store[pago.id] = pago
        return pago

    def buscar_por_id(self, pid: str) -> Optional[Pago]:
        return self._store.get(pid)

    def listar(self) -> list[Pago]:
        return list(self._store.values())


# ─── PASARELA DE PAGO (abstracción) ───────────────────────────────────────────
class PasarelaPago:
    """Simula la integración con un proveedor externo."""
    def cobrar(self, monto: float, metodo: str) -> bool:
        # En producción: llamada HTTP a Stripe/PayU/etc.
        return monto > 0   # Simplificado: aprueba si monto > 0


# ─── SERVICIO ─────────────────────────────────────────────────────────────────
class PagoServicio:
    def __init__(self, repo: PagoRepositorio, pasarela: PasarelaPago):
        self._repo = repo
        self._pasarela = pasarela

    def procesar_pago(self, pedido_id: str, monto: float, metodo: str = "AUTOMATICO") -> dict:
        """
        Interfaz pública: recibe datos primitivos, no objetos de otros módulos.
        Esto es lo que desacopla pagos del resto del sistema.
        """
        if monto <= 0:
            return {"error": "Monto debe ser positivo"}
        if not pedido_id:
            return {"error": "pedido_id requerido"}

        aprobado = self._pasarela.cobrar(monto, metodo)
        pago = Pago(
            id=str(uuid.uuid4())[:8],
            pedido_id=pedido_id,
            monto=round(monto, 2),
            metodo=metodo,
            estado="APROBADO" if aprobado else "RECHAZADO",
            procesado_en=datetime.now().isoformat()
        )
        return self._repo.guardar(pago).to_dict()

    def listar_pagos(self) -> list[dict]:
        return [p.to_dict() for p in self._repo.listar()]

    def obtener_pago(self, pid: str) -> Optional[dict]:
        p = self._repo.buscar_por_id(pid)
        return p.to_dict() if p else None


# ─── CONTROLADOR ──────────────────────────────────────────────────────────────
class PagoControlador:
    def __init__(self, servicio: PagoServicio):
        self._svc = servicio

    def post_pago(self, payload: dict) -> dict:
        return self._svc.procesar_pago(
            payload.get("pedido_id", ""),
            payload.get("monto", 0),
            payload.get("metodo", "AUTOMATICO")
        )

    def get_pagos(self) -> list[dict]:
        return self._svc.listar_pagos()
