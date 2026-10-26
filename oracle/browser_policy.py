"""Bound page searches per task; preserves the upstream browser and URL checks."""
from collections import Counter


def install_search_policy(tools, result_factory):
    for name in ('find_elements', 'extract'):
        read_action = tools.registry.registry.actions.get(name)
        if read_action:
            def wrap_read(original_read):
                async def read(*, params, **context):
                    result = await original_read(params=params, **context)
                    if getattr(result, 'extracted_content', None):
                        result.include_extracted_content_only_once = True
                    return result
                return read
            read_action.function = wrap_read(read_action.function)
    action = tools.registry.registry.actions['search_page']
    original = action.function
    counts = Counter()

    async def search(*, params, **context):
        session = context.get('browser_session')
        url = await session.get_current_page_url() if session else ''
        key = (url, params.pattern, params.regex, params.case_sensitive, params.css_scope)
        counts[key] += 1
        if counts[key] > 2:
            return result_factory(extracted_content=(
                'Búsqueda repetida detenida: ya se consultó dos veces este patrón en esta página. '
                'Usa extract, un selector de sección o cambia de estrategia. No inventes evidencia.'),
                long_term_memory='No repetir esta búsqueda: cambiar de estrategia.', include_extracted_content_only_once=True)
        # A signature alone often hides its following definition. Bound the total
        # response too: upstream's default 25 matches can exhaust local context.
        bounded = params.model_copy(update={
            'context_chars': min(2400, max(1400, params.context_chars)),
            'max_results': min(5, max(1, params.max_results))})
        result = await original(params=bounded, **context)
        if getattr(result, 'extracted_content', None):
            # Browser Use 0.13.11 prefers long_term_memory over extracted_content.
            # Its search tool supplies a count-only memory, otherwise hiding the
            # actual evidence. Put that evidence in the next model read-state.
            result.include_extracted_content_only_once = True
        return result

    action.function = search
    action.description += ' JARVIS returns at least 1400 context characters and at most 5 matches; identical searches are limited to two per page.'
    return counts
