# Comprobaciones del proyecto

El motor de programación puede verificar un proyecto después de que el agente termine. Coloca `JARVIS_CHECKS.json` en la raíz **antes** de empezar una tarea:

```json
{
  "commands": [["python", "-m", "unittest", "-v"]],
  "protected": ["test_acceptance.py"]
}
```

También admite Node, por ejemplo `["node", "--test", "test_model.mjs"]`. Se capturan hasta cuatro comandos explícitos antes de la primera acción del agente. No se interpreta una cadena de shell ni se instalan paquetes. Las comprobaciones corren en el mismo contenedor, como usuario `openhands`, dentro de `/workspace`, con 90 segundos por comando y salidas limitadas a sus últimos 12 KB. Los argumentos y los propios tests pueden ejecutar código: deben ser parte de un proyecto de confianza autorizado para ejecución, igual que las herramientas del agente.

JARVIS guarda las huellas del manifiesto y los tests protegidos. Si cambian, falla la comprobación y no pide al agente que cambie esos tests para aprobar. Si los tests conservan su integridad pero devuelven un código de error, el agente recibe las salidas para **una sola** corrección automática. Después se repiten las comprobaciones. Si siguen fallando, la tarea termina con error, conserva los archivos y el informe `JARVIS_CHECK_RESULTS.json`. La revisión humana sigue siendo necesaria: aprobar los tests no demuestra ausencia de otros defectos ni valida la seguridad del programa.

Sin manifiesto no se ejecutan comandos adicionales: el flujo habitual del agente permanece igual y su resultado se ofrece para revisión. El manifiesto creado por el agente durante una tarea no se activa hasta una tarea posterior. No es una frontera de seguridad frente a código malicioso dentro del contenedor ni reemplaza pruebas independientes externas.
