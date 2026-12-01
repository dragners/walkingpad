# WalkingPad para macOS

Panel local para controlar una cinta KingSmith por Bluetooth. Este proyecto se basa en [huserben/walkingpad](https://github.com/huserben/walkingpad) y utiliza [ph4-walkingpad](https://github.com/ph4r05/ph4-walkingpad). Conserva la [licencia MIT original](LICENSE).

La ventana muestra velocidad, tiempo y pasos. Start inicia una sesión, Stop detiene la cinta y los botones de velocidad ajustan el ritmo en incrementos de 0,5 km/h.

## Instalación

En macOS, con Python 3.12 y las herramientas de línea de comandos de Xcode instaladas, ejecuta desde la raíz del proyecto:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp -n sample_config.yaml config.yaml
.venv/bin/python scan.py
```

Enciende la cinta y permite que Terminal acceda a Bluetooth. Copia el identificador que muestra el escaneo para tu cinta en el campo `address` de `config.yaml`. Este archivo es local y Git lo ignora. Los campos de PostgreSQL y Graphite son opcionales.

## Arranque

```sh
.venv/bin/python restserver.py --host 127.0.0.1
```

El primer arranque compila la app en `build/WalkingPad.app`. El servidor abre el panel automáticamente. Si cierras la ventana, puedes seguir usando el [panel local](http://127.0.0.1:5678/). Para terminar el servidor iniciado desde Terminal, pulsa Ctrl+C. Si hay una sesión activa, pulsa **Stop** primero.

## App autónoma para macOS

En este Mac, abre `dist/WalkingPad.app` con doble clic. La app incluye el servidor, Python y sus dependencias. Al cerrar la ventana termina el servicio. Si hay una sesión controlada por la app, intenta poner la cinta en espera antes de salir.

La app lee `~/Library/Application Support/WalkingPad/config.yaml`. El historial se guarda en `sessions.sqlite3` dentro de esa misma carpeta. El botón **Historial de sesiones** muestra los pasos, tiempo, distancia y número de sesiones para los últimos 7, 30 o 365 días, o para todo el historial. Cada sesión se actualiza con las mediciones de la cinta durante la marcha.

Para reconstruir el paquete en un entorno con CPython 3.12 reubicable y las dependencias instaladas, ejecuta `.venv/bin/python package_macos.py`. El paquete generado y los datos personales quedan fuera de Git.
