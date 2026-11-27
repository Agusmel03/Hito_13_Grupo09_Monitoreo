# Demo en vivo – Fixture 2030 (Grupo 9)

Página con los 8 pasos de la diapositiva 18. Solo lee datos, salvo el botón del paso 8, que apaga y vuelve a levantar la API del Hito 13.

## Antes de exponer (30 minutos antes)

1. Abrir Docker Desktop.
2. Laboratorio del Hito 10 (las seis bases y la API en el puerto 8000):
   ```powershell
   cd $HOME\Hito10_Grupo9_ApiRestIntegrada
   py scripts/iniciar_api.py
   ```
3. Justo antes de exponer, renovar la sesión de Redis (vence a los 30 minutos):
   ```powershell
   docker compose run --rm api python -m scripts.sembrar_lab
   ```
4. Monitoreo del Hito 13 (Prometheus en 19013, Grafana en 13013):
   ```powershell
   cd $HOME\Hito_13_Grupo09_Monitoreo
   .\scripts\hito13\iniciar_monitoreo.ps1
   .\scripts\hito13\preparar_datos.ps1
   .\scripts\hito13\generar_trafico.ps1 -Requests 20
   ```
5. Levantar esta página:
   ```powershell
   py .\demo_en_vivo\servidor_demo.py    (desde la carpeta del repo del Hito 13)
   ```
   y abrir http://127.0.0.1:8090

Arriba a la derecha, los dos puntos tienen que estar en verde: API del Hito 10 y Prometheus del Hito 13.

## Durante la demo

- Flechas ← → para cambiar de paso; Enter o «Consultar» para correr la consulta.
- Cada paso muestra el resultado, el código HTTP, el tiempo y un botón «Ver JSON» con la respuesta original.
- Paso 2: botones para mostrar un 404 (ZZZ) y un 422 (aa).
- Paso 8: «Lanzar prueba de falla» corre `prueba_falla_controlada.ps1 -Segundos 55` (unos 85 s en total). Se puede lanzar al principio de la demo y volver al paso 8 al final: el panel se actualiza solo cada 2 segundos con el estado de la API, de InfluxDB y de las alertas. «Abrir Grafana» abre el tablero en los últimos 10 minutos.

Si el laboratorio está en otra dirección: variables `DEMO_API`, `DEMO_PROM`, `DEMO_HITO13` y `DEMO_PUERTO`.
