# WalkingPad para macOS

Panel local para controlar una cinta KingSmith por Bluetooth. Este proyecto se basa en [huserben/walkingpad](https://github.com/huserben/walkingpad) y utiliza [ph4-walkingpad](https://github.com/ph4r05/ph4-walkingpad). Conserva la [licencia MIT original](LICENSE).

La ventana muestra velocidad, tiempo y pasos. Start inicia una sesión, Stop detiene la cinta y los botones de velocidad ajustan el ritmo en incrementos de 0,5 km/h. El botón **Apagar servicio** cierra el servidor y su ventana.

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

El primer arranque compila la app en `build/WalkingPad.app`. El servidor abre el panel automáticamente. Si cierras la ventana, puedes seguir usando el [panel local](http://127.0.0.1:5678/). Usa **Apagar servicio** para liberar el puerto. Si hay una sesión activa, pulsa **Stop** primero.
