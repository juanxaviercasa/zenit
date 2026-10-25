# Dirección creativa

En Imágenes o Video, el botón Dirección creativa abre un diálogo compacto y cerrable
con Escape o ×. El brief prepara un prompt de texto con sujeto, escena, encuadre,
iluminación y estilo; para video también admite movimiento. El resultado es editable.
Los cambios del brief regeneran el prompt: realiza ajustes manuales al final.
Usar en el mensaje selecciona FLUX o Wan y solicita confirmar antes de reemplazar
un borrador existente. No inicia Kaggle ni genera automáticamente.

La generación utiliza los endpoints y controles de sesión existentes. Wan sigue
experimental, pendiente de verificar una generación completa. No se ofrecen edición
por imagen, audio o lip sync antes de implementar sus adaptadores. Las indicaciones
visuales orientan el modelo y no garantizan parámetros físicos de cámara.

Implementación propia inspirada en el patrón de dirección creativa revisado en
Autom8AI/Open-Higgsfield-AI; no se copió código ni se integraron sus proveedores KIE.
Sin claves de API nuevas, servicios adicionales o facturación.

Validación: 46 pruebas Node pasan; navegación publicada, diálogo, composición y
traslado al mensaje comprobados con la GPU apagada. Las pruebas de prompt están en
creative-direction.test.mjs. Compilar con node build.mjs antes de desplegar.
