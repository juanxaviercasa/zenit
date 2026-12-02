"""Fixed public labels: never return raw model/service exception text."""
def delivery_failure(code):
    return {
        'no_files': 'El modelo terminó sin crear archivos de aplicación. El proyecto no está construido; no hay vista previa.',
        'context_too_small': 'El contexto configurado no cumple el mínimo del agente. No se inició la construcción.'
    }.get(code)
