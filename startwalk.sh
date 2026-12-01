#!/bin/bash

# Configuración
PORT=5678
URL="http://localhost:$PORT/startwalk"
PROJECT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
VENV_DIR="$PROJECT_DIR/.venv"
SCRIPT="restserver.py"

# Función para verificar si el puerto está escuchando
check_port() {
  nc -zv localhost $PORT &> /dev/null
  return $?
}

# Comprobación del puerto
if check_port; then
  # El puerto está escuchando, ejecutar curl
  echo "El servidor REST está escuchando en el puerto $PORT. Iniciando WalkingPad..."
  curl -s -X POST $URL &
else
  # El puerto no está escuchando, mostrar mensaje
  echo "El servidor REST no se está ejecutando. Para iniciarlo, ejecuta:"
  echo " cd $PROJECT_DIR"
  echo " source $VENV_DIR/bin/activate"
  echo " python $SCRIPT"
fi
