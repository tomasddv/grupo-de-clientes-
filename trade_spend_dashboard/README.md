# Dashboard Trade Spend

Dashboard Streamlit para consultar acciones comerciales y sus grupos, escalas y topes. La fuente compartida de descuentos es el relevamiento verificado de Chess en el repositorio consultaacciones.

## Que muestra

- Alertas si cambian acciones, grupos o clientes dentro de grupos.
- Acciones por producto y grupo, escalas completas, vigencia, topes y renovación.
- Segmentos CORE, VALUE y otras acciones (clasificación orientativa por grupos de producto explícitos; no se suman beneficios).
- Filtros por supervisor, promotor y ruta cuando esos campos existan en el maestro de clientes.
- Tabla por cliente con código, fantasía, acción y escalas exactas.

## Datos esperados

Los siguientes CSV son históricos y se conservan para compatibilidad con las herramientas de importación anteriores. No se presentan como descuentos vigentes:

- `client_percentages.csv`
- `group_summary.csv`
- `alerts.csv`

Las asignaciones de vendedor/ruta del CSV anterior se muestran etiquetadas como históricas.

## Ejecucion local

```bash
pip install -r requirements.txt
streamlit run app.py
```

## App para supervisores/promotores

Para crear un segundo link solo de consulta por codigo de cliente en Streamlit Cloud, usar el mismo repositorio y seleccionar este archivo como `Main file path`:

```text
trade_spend_dashboard/consulta_cliente.py
```

Esta app lee el mismo snapshot de Chess que el tablero de escritorio y muestra una pantalla simple para celular con acciones, productos y escalas por cliente.

La pantalla incluye un boton hacia el asistente de compradores y no compradores. Cada promotor ingresa su nombre completo o codigo de vendedor; las respuestas se limitan a su cartera. Esto identifica la cartera, pero no autentica a la persona: cualquiera que conozca un nombre o codigo puede consultarla. El asistente consulta la venta diaria, rutas, auxiliares y plantilla de clientes de Drive con las mismas reglas de SKU/focos del tablero de promotores. Los IDs de los archivos se pueden reemplazar en `[kpi_file_ids]` si cambian. Los datos quedan en cache durante una hora; para pruebas locales se puede usar `KPI_DATA_DIR`.

El asistente cruza la cartera con las acciones verificadas y puede listar quiénes pertenecen a grupos con una escala determinada en un segmento conocido. No promete un descuento sin cantidad, producto y tope.

Tambien permite preguntar si un cliente de la cartera compro y cual fue su ultima compra, usando el codigo o el nombre de fantasia. Busca en la venta diaria disponible e informa el periodo verificado; si no hay compra en ese periodo, no afirma que el cliente nunca compro. Los nombres de fantasia repetidos requieren indicar el codigo.

## Drive

La carpeta detectada para datos fue:

`BEES Vision - Datos Streamlit`

`https://drive.google.com/drive/folders/1Dqgsy8fQUlJR-zzsAuzFGLrdygGuxTYU`

Para produccion, dejar los tres CSV en esa carpeta y configurar sus URLs en Streamlit Cloud o usar una service account con permisos sobre la carpeta.

CSV iniciales subidos:

- `trade_spend_client_percentages.csv`: `1Eg8bu_YBx3tiWz1_NgkzvlFyxvtrCbRT`
- `trade_spend_group_summary.csv`: `1yJGeYgMPrgy1xS9JIKQAjg1yIM0xn_Hj`
- `trade_spend_alerts.csv`: `1-wpjd-DgpM4H0RknUPa-UkOKdmptwlKH`

## Flujo histórico de actualización CSV

Este flujo generaba el snapshot anterior:

1. `scripts/prepare_snapshot.py` toma los excels generados desde Chess ERP.
2. Genera los tres CSV limpios.
3. Una tarea diaria actualiza esos CSV en Drive.
4. Streamlit vuelve a leerlos y muestra las alertas.

El scraping/login del ERP debe correr con credenciales en variables de entorno o secrets; no se deben guardar usuarios ni claves dentro del repositorio.

### Descuentos: relevamiento completo de Chess

Las dos aplicaciones usan el snapshot verificado de `tomasddv/consultaacciones/main/data/verified_actions.json` como fuente común de acciones vigentes y grupos. El asistente comercial conserva las demás fuentes de ventas, precios y frescura en Drive; los descuentos de noviembre no se anexan al relevamiento nuevo. Los filtros de supervisor/promotor/ruta usan asignaciones históricas y están identificados como tales. No se combinan porcentajes de distintas acciones. Si la fuente verificada no está disponible, no se muestra el descuento antiguo como vigente. Si una membresía sigue pendiente (grupo 2996 al 22/12/2026), se muestra la ficha y su escala por separado con alerta de cobertura, sin evaluar aptitud del cliente.
