"""Pipecat WebRTC with local Whisper/Kokoro and the user's Kaggle model.

OpenAILLMService is an API-format adapter; it calls JARVIS, not api.openai.com.
"""
import asyncio
import os

SESSIONS = set()


async def accept_offer(data):
    from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
    if len(SESSIONS) >= 1:
        raise ValueError('Ya hay una sesión de voz')
    if data.get('type') != 'offer' or not isinstance(data.get('sdp'), str) or len(data['sdp']) > 80000:
        raise ValueError('Oferta WebRTC inválida')
    connection = SmallWebRTCConnection(ice_servers=['stun:stun.l.google.com:19302'])
    await connection.initialize(sdp=data['sdp'], type='offer')
    task = asyncio.create_task(run(connection))
    SESSIONS.add(task)
    task.add_done_callback(SESSIONS.discard)
    return connection.get_answer()


async def run(connection):
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.pipeline.pipeline import Pipeline
    from pipecat.pipeline.worker import PipelineParams, PipelineWorker
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
    from pipecat.services.whisper.stt import WhisperSTTService
    from pipecat.services.kokoro.tts import KokoroTTSService
    from pipecat.services.openai.llm import OpenAILLMService
    from pipecat.transcriptions.language import Language
    from pipecat.transports.base_transport import TransportParams
    from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
    from pipecat.workers.runner import WorkerRunner

    transport = SmallWebRTCTransport(connection, TransportParams(audio_in_enabled=True, audio_out_enabled=True))
    stt = WhisperSTTService(device='cpu', compute_type='int8',
                           settings=WhisperSTTService.Settings(model='base', language=Language.ES))
    tts = KokoroTTSService(settings=KokoroTTSService.Settings(voice='ef_dora', language=Language.ES))
    llm = OpenAILLMService(api_key=os.environ['JARVIS_LLM_TOKEN'], base_url=os.environ['JARVIS_LLM_BASE_URL'],
                          settings=OpenAILLMService.Settings(model=os.environ.get('JARVIS_MODEL', 'jarvis-auto-router'),
                          system_instruction='Eres JARVIS. Habla en español, de forma natural y breve. No uses Markdown.'))
    context = LLMContext()
    user, assistant = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()))
    pipeline = Pipeline([transport.input(), stt, user, llm, tts, transport.output(), assistant])
    worker = PipelineWorker(pipeline, params=PipelineParams(enable_metrics=True), idle_timeout_secs=120)
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)

    @transport.event_handler('on_client_disconnected')
    async def disconnected(*_):
        await runner.cancel()

    try:
        async with asyncio.timeout(1800):
            await runner.run()
    finally:
        await runner.cancel()
