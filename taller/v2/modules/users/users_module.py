"""
MÓDULO: usuarios
Capas: Repositorio → Servicio → Controlador
Sin dependencias hacia otros módulos.
"""

import uuid
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional


# ─── MODELOS ──────────────────────────────────────────────────────────────────
@dataclass
class Usuario:
    id: str
    nombre: str
    email: str
    tipo: str          # "VIP" | "REGULAR"
    creado_en: str

    def to_dict(self):
        return asdict(self)


# ─── REPOSITORIO ──────────────────────────────────────────────────────────────
class UsuarioRepositorio:
    def __init__(self):
        self._store: dict[str, Usuario] = {}

    def guardar(self, usuario: Usuario) -> Usuario:
        self._store[usuario.id] = usuario
        return usuario

    def buscar_por_id(self, uid: str) -> Optional[Usuario]:
        return self._store.get(uid)

    def buscar_por_email(self, email: str) -> Optional[Usuario]:
        return next((u for u in self._store.values() if u.email == email), None)

    def listar(self) -> list[Usuario]:
        return list(self._store.values())


# ─── SERVICIO ─────────────────────────────────────────────────────────────────
class UsuarioServicio:
    def __init__(self, repo: UsuarioRepositorio):
        self._repo = repo

    def crear_usuario(self, nombre: str, email: str, tipo: str = "REGULAR") -> dict:
        if not nombre or not email:
            return {"error": "Nombre y email son requeridos"}
        if self._repo.buscar_por_email(email):
            return {"error": "El email ya existe"}
        if tipo not in ("VIP", "REGULAR"):
            return {"error": "Tipo debe ser VIP o REGULAR"}

        usuario = Usuario(
            id=str(uuid.uuid4())[:8],
            nombre=nombre,
            email=email,
            tipo=tipo,
            creado_en=datetime.now().isoformat()
        )
        return self._repo.guardar(usuario).to_dict()

    def obtener_usuario(self, uid: str) -> Optional[dict]:
        u = self._repo.buscar_por_id(uid)
        return u.to_dict() if u else None

    def obtener_tipo_usuario(self, uid: str) -> Optional[str]:
        """Interfaz pública para que otros módulos consulten el tipo sin acceder al repo."""
        u = self._repo.buscar_por_id(uid)
        return u.tipo if u else None

    def listar_usuarios(self) -> list[dict]:
        return [u.to_dict() for u in self._repo.listar()]


# ─── CONTROLADOR ──────────────────────────────────────────────────────────────
class UsuarioControlador:
    def __init__(self, servicio: UsuarioServicio):
        self._svc = servicio

    def post_usuario(self, payload: dict) -> dict:
        return self._svc.crear_usuario(
            payload.get("nombre", ""),
            payload.get("email", ""),
            payload.get("tipo", "REGULAR")
        )

    def get_usuario(self, uid: str) -> dict:
        result = self._svc.obtener_usuario(uid)
        return result or {"error": "Usuario no encontrado"}

    def get_usuarios(self) -> list[dict]:
        return self._svc.listar_usuarios()
