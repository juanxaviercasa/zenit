# Progreso, consultas e inactividad

- Panel Estado del motor plegable; la preferencia se guarda en este navegador.
- Etapas inferidas del mensaje real del bootstrap: cola, entorno, modelo, conexión y listo. No se muestran porcentajes o tiempos restantes de arranque sin medición.
- Tiempo transcurrido y aviso de inactividad se calculan localmente cada segundo cuando el panel está abierto y visible.
- Consulta de estado: 20 s con sesión activa, 60 s si está apagada, hay error o la pestaña está oculta.
- Heartbeat de notebooks nuevos: 30 s. Comprueba `/health` local (sin inferencia) para saber si hay generación o transcripción en curso. Cloudflare no repite la prueba del túnel por cada heartbeat ya registrado.
- Cuota: botón manual; una respuesta por cuenta se conserva 60 s. Se muestran los campos reportados por Kaggle, o un error explícito si no se permite consultar. La cuota reservada se presenta separada del consumo y saldo, no como disponibilidad GPU garantizada.
- Sesiones nuevas: apagado solicitado tras 15 min sin actividad desde su primer estado ready. Mensajes y generaciones actualizan actividad. La voz abierta avisa cada 30 s mientras dure la llamada. Las tareas de Oracle tienen protección finita de 16 min (el ejecutor limita cada tarea a 15 min).
- El heartbeat comprueba la inactividad en el servidor aunque la página esté cerrada. El motor recibe stop y confirma off al terminar; la interfaz no anuncia apagado solo porque haya perdido conexión.
- Respaldo en notebooks nuevos: si el Worker no responde durante más de cinco minutos una vez listo, el proceso se detiene. También hay límite local de sesión de una hora después de ready y se solicita a Kaggle un máximo de una hora al arrancar. Son topes, no garantías de hora GPU disponible.

Las sesiones que ya estaban ejecutándose antes del despliegue conservan su código anterior. No se afirma que tengan el nuevo watchdog. El cierre antiguo atascado sigue necesitando confirmación en Kaggle. Esta entrega no incluye acceso local a Kali, terminal del host ni agente pentester.
