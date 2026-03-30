# POS Credit Manager — Odoo 18

Addon para gestión de créditos integrado con el Punto de Venta de Odoo 18.

---

## Características

| Módulo | Descripción |
|---|---|
| **Método de pago "Créditos"** | Configurable por sesión POS, genera automáticamente la cuenta de crédito al facturar |
| **Cuentas de crédito** | Expediente completo por cliente con cuotas, abonos, mora y seguimiento |
| **Plan de pago flexible** | Cuotas semanales o mensuales, distribución equitativa del monto |
| **Control de mora** | Tasa de mora configurable por método POS, cálculo automático por cuota vencida |
| **Alertas de atraso** | Cron diario que crea actividades de seguimiento para créditos vencidos |
| **Dashboard OWL** | Panel visual moderno con animaciones, contadores, barra de salud y timeline |
| **Reportes PDF** | Estado de cuenta y recibo de abono imprimibles |
| **Seguridad** | Grupos Credit User / Credit Manager + reglas multiempresa |

---

## Requisitos

- Odoo **18.0**
- Módulos: `account`, `mail`, `point_of_sale`, `web`
- Python `dateutil` (incluido en Odoo)

---

## Instalación

### 1. Copiar el módulo al path de addons

```bash
# Copiar la carpeta credit_pos_manager a tu directorio de addons
cp -r credit_pos_manager /path/to/odoo/addons/
```

En Windows:
```powershell
Copy-Item -Recurse credit_pos_manager "C:\odoo18\addons\"
```

### 2. Actualizar lista de aplicaciones

En Odoo → Configuración → Activar modo desarrollador → Aplicaciones → Actualizar lista de aplicaciones.

O por línea de comandos:
```bash
python odoo-bin -u credit_pos_manager -d <mi_base_de_datos>
```

### 3. Instalar el módulo

Buscar **"POS Credit Manager"** en la lista de aplicaciones e instalar.

---

## Configuración inicial

### Método de pago POS

1. Ir a **Créditos → Métodos POS de crédito**
2. Crear o editar el método `Créditos`
3. Marcar **"Usar como crédito"**
4. Configurar:
   - **Cuotas por defecto** (ej: 4)
   - **Periodicidad** (Mensual / Semanal)
   - **Tasa de mora (%)** (ej: 5)
5. Añadir el método a la configuración del POS en **Punto de Venta → Configuración → Métodos de pago**

### Clientes con crédito

En la ficha del cliente:
- Activar **"Permitir venta a crédito"**
- Opcionalmente definir **"Límite de crédito"**

---

## Flujo de uso

```
POS Order ──(pago Créditos)──▶ Factura publicada
                                      │
                              credit.account creado
                                      │
                         Cuotas generadas automáticamente
                                      │
                    Registrar abonos ─┼─ Imprimir recibo
                                      │
                         Cron diario actualiza mora
                                      │
                    Dashboard muestra métricas en tiempo real
```

### Registrar un abono manual

1. Ir a **Créditos → Cuentas de crédito**
2. Abrir el expediente → botón **"Registrar abono"**
3. Seleccionar cuota, monto, diario y opcionalmente aplicar a la factura
4. Guardar → el estado de la cuota y del crédito se actualizan automáticamente

### Imprimir documentos

- **Estado de cuenta**: botón **"Imprimir estado"** en la forma de la cuenta de crédito
- **Recibo de abono**: botón **"Imprimir recibo"** en la forma del abono

---

## Estructura del módulo

```
credit_pos_manager/
├── __manifest__.py
├── controllers/
│   └── main.py                  # Endpoint /credit_pos_manager/dashboard_data
├── data/
│   ├── cron.xml                 # Cron diario de mora
│   └── sequence.xml             # Secuencia CR/...
├── demo/
│   └── credit_demo.xml          # Datos de demostración
├── models/
│   ├── credit_account.py        # credit.account, credit.installment, credit.payment
│   ├── account_move.py          # Extensión de facturas
│   ├── pos_order.py             # Creación automática desde POS
│   ├── pos_payment_method.py    # Configuración de crédito en POS
│   └── res_partner.py           # Límite y permiso de crédito en cliente
├── report/
│   └── credit_reports.xml       # Estado de cuenta + Recibo de abono (PDF)
├── security/
│   ├── ir.model.access.csv
│   └── security.xml
├── static/src/
│   ├── js/credit_dashboard.js   # OWL Dashboard component
│   ├── scss/credit_dashboard.scss
│   └── xml/credit_dashboard.xml # QWeb template del dashboard
├── tests/
│   └── test_credit_flow.py      # Tests: confirmar, abonar, mora
├── views/
│   ├── account_move_views.xml
│   ├── credit_account_views.xml
│   ├── credit_dashboard_views.xml
│   ├── partner_views.xml
│   └── pos_credit_setup_views.xml
└── wizard/
    ├── credit_payment_register.py
    └── credit_payment_register_views.xml
```

---

## Tests

```bash
python odoo-bin -t --test-tags credit_pos_manager -d <mi_base_de_datos>
```

Los tests cubren:
- Generación de cuotas al confirmar un crédito
- Registro de abono y verificación de pago de cuota
- Detección de mora con `freeze_time`

---

## Menús disponibles

| Menú | Descripción |
|---|---|
| Créditos → Dashboard | Panel visual con métricas y alertas |
| Créditos → Cuentas de crédito | Lista kanban/lista/formulario de expedientes |
| Créditos → Cuotas | Vista global de todas las cuotas |
| Créditos → Abonos | Historial de pagos registrados |
| Créditos → Métodos POS de crédito | Configuración de métodos de pago |

---

## Licencia

LGPL-3 — [Odoo Community Association (OCA)](https://odoo-community.org/)

---

## Autor

Desarrollado con Windsurf + Cascade AI para Odoo 18.
