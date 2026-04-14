# Taller: Monolito Acoplado vs Monolito Modular

## Estructura del repositorio

```
taller/
├── v1/
│   └── monolito_acoplado.py       # Versión 1 — todo en un solo archivo
└── v2/
    ├── monolito_modular.py        # Raíz de composición
    └── modules/
        ├── users/
        │   └── users_module.py    # Módulo de usuarios
        ├── orders/
        │   └── orders_module.py   # Módulo de pedidos
        └── payments/
            └── payments_module.py # Módulo de pagos
```

---

## Versión 1 — Monolito Acoplado

Un solo archivo con toda la lógica. Los componentes se conocen entre sí de forma directa.

### Problemas identificados

**1. Alto acoplamiento:**
- `crear_pedido()` accede directamente al diccionario global `_db_users`
- `crear_pedido()` llama directamente a `procesar_pago()`
- `procesar_pago()` valida contra `_db_orders`
- Cambiar la estructura de un dict rompe múltiples funciones

**2. Baja cohesión:**
- La lógica de descuentos (`_discount_rules`) vive dentro de la función de pedidos
- La validación de datos, reglas de negocio y persistencia están mezcladas en la misma función

**3. Impacto al cambiar pagos:**
- Cualquier cambio en la firma de `procesar_pago()` requiere modificar `crear_pedido()`
- No hay forma de sustituir la lógica de pagos sin tocar pedidos

**4. Partes de mayor riesgo:**
- `crear_pedido()` concentra demasiadas responsabilidades
- Las variables globales `_db_*` pueden ser modificadas desde cualquier función

**5. Imposibilidad de pruebas aisladas:**
- No se puede testear pagos sin inicializar el estado de pedidos
- No se puede mockear usuarios para testear pedidos

---

## Versión 2 — Monolito Modular

Tres módulos independientes, cada uno con capas Repositorio → Servicio → Controlador. Se comunican a través de interfaces (Python `Protocol`).

### Decisiones de diseño

**Separación por módulos:**
- `users_module.py`: gestión de usuarios, sin conocer pedidos ni pagos
- `payments_module.py`: lógica de cobro, solo recibe datos primitivos (no objetos de otros módulos)
- `orders_module.py`: orquesta el flujo, se comunica con los otros mediante interfaces

**Interfaces (Protocolos):**
```python
class UsuarioConsulta(Protocol):
    def obtener_tipo_usuario(self, uid: str) -> Optional[str]: ...
    def obtener_usuario(self, uid: str) -> Optional[dict]: ...

class PagoGateway(Protocol):
    def procesar_pago(self, pedido_id: str, monto: float, metodo: str) -> dict: ...
```
`PedidoServicio` depende de estas interfaces, no de las clases concretas. Esto permite sustituir o mockear dependencias sin cambiar el módulo de pedidos.

**Composition Root:**
`monolito_modular.py` es el único lugar donde los módulos se ensamblan. Los módulos no se importan entre sí.

**PoliticaDescuento:**
Las reglas de descuento son una clase con responsabilidad única, separada de la lógica de pedidos.

**PasarelaPago:**
La integración con el proveedor externo está abstraída. Cambiar de Stripe a PayU solo requiere modificar esta clase.

### Mejoras logradas

| Aspecto | V1 Acoplado | V2 Modular |
|---------|-------------|------------|
| Acoplamiento entre módulos | Alto (acceso directo) | Bajo (vía interfaces) |
| Cohesión por módulo | Baja (responsabilidades mezcladas) | Alta (una responsabilidad por capa) |
| Testabilidad | Imposible aislar | Cada módulo mockeable |
| Impacto al cambiar pagos | Rompe pedidos | Solo cambia `payments_module.py` |
| Legibilidad | Difícil navegar | Clara por estructura |

### Trade-offs introducidos

- **Más archivos**: la modularización aumenta el número de archivos y clases
- **Indirección**: seguir el flujo requiere navegar múltiples capas
- **Composition Root**: ensamblar la app manualmente puede volverse complejo a escala (se resuelve con inyección de dependencias automática)
- **Protocoles estáticos**: si la interfaz cambia, deben actualizarse tanto el contrato como las implementaciones

---

## Pregunta obligatoria

> ¿Su solución realmente reduce el acoplamiento o solo reorganiza el código?

**Reduce el acoplamiento de forma estructural, no cosmética.**

La diferencia concreta es que en V2, `PedidoServicio` puede ser instanciado con *cualquier objeto* que cumpla los protocolos `UsuarioConsulta` y `PagoGateway`. Esto significa que en un test puedo escribir:

```python
class MockUsuarios:
    def obtener_tipo_usuario(self, uid): return "VIP"
    def obtener_usuario(self, uid): return {"id": uid, "nombre": "Test"}

class MockPagos:
    def procesar_pago(self, pedido_id, monto, metodo): return {"id": "p1"}

svc = PedidoServicio(PedidoRepositorio(), MockUsuarios(), MockPagos())
```

En V1 esto es imposible: `crear_pedido()` accede a `_db_users` globalmente.

La reorganización importa porque **cambia qué puede cambiar sin afectar qué**: en V2, reemplazar la pasarela de pagos, cambiar la política de descuentos o sustituir el repositorio por una base de datos real no requiere tocar módulos que no son de ese dominio. En V1, cualquier cambio tiene efectos secundarios impredecibles.
