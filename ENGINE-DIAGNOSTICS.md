# Diagnóstico de preparación

Estado del motor → Consultar preparación consulta la última salida disponible del
notebook fijo de la sesión. Es una consulta manual, no inicia inferencia ni reinicia
Kaggle. Se conserva la respuesta durante 30 segundos por ejecución de JARVIS.

Solo se devuelven etiquetas reconocidas y contadores numéricos; nunca el registro
bruto, claves, URLs firmadas o el contenido de prompts. La ruta requiere la misma
sesión autenticada que el resto de controles. No acepta un notebook del cliente.

La consulta utiliza la última salida disponible. La advertencia explica que puede
pertenecer a una ejecución anterior y no confirma el estado del proceso actual.
Cuando la salida incluye comfy.log o video-generation.log, se consulta únicamente
ese archivo por HTTPS en almacenamiento de Kaggle/Google, sin redirecciones,
sin enviar credenciales y con un límite de 64 KB. Los resúmenes de excepciones
se filtran para retirar secretos configurados, tokens reconocibles y URLs.

Fuentes técnicas revisadas: SDK oficial de Kaggle y
https://github.com/Kaggle/kaggle-api/blob/main/src/kaggle/api/kaggle_api_extended.py
La implementación no copia credenciales ni logs al repositorio.

La preparación multimedia informa etapas observadas (sin porcentaje estimado).
ComfyUI se comprueba con --quick-test-for-ci antes de convertir el codificador T5;
un fallo de importación o arranque detiene la preparación antes de gastar tiempo
en pesos. Si el servidor termina después, se añaden los últimos 6 KB de comfy.log
al registro del notebook. El lector admite el formato JSON por eventos de Kaggle.

## Fallo identificado y corrección

El segundo intento capturó el error de PyTorch «Allocator backend parsed at runtime
!= allocator backend parsed at load time». El lanzador importaba torch antes de
que main.py de ComfyUI configurara cuda_malloc. Se retiró esa importación previa
tanto de la comprobación como del servidor; los límites de hilos se fijan mediante
OMP_NUM_THREADS/MKL_NUM_THREADS antes de iniciar el proceso. La prueba de preparación
comprueba que el lanzador de diagnóstico no importe torch antes de ComfyUI.

La consulta también muestra GetKernelSessionStatus de la versión fijada al arrancar.
Se conserva por 30 segundos y no ejecuta el modelo. Sigue disponible aunque los
registros de salida todavía no se hayan publicado. COMPLETE o
CANCEL_ACKNOWLEDGED permiten distinguir el fin de la ejecución en Kaggle del
simple cierre de la espera en el navegador; RUNNING indica que sigue ejecutándose.
