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
    from pipecat.transports.base_transport import TransportParams
    from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
    transport = SmallWebRTCTransport(connection, TransportParams(audio_in_enabled=True, audio_out_enabled=True))
    await run_transport(transport)


async def run_websocket(websocket):
    from pipecat.serializers.base_serializer import FrameSerializer
    from pipecat.frames.frames import InputAudioRawFrame, OutputAudioRawFrame, InterruptionFrame
    from pipecat.transports.websocket.fastapi import FastAPIWebsocketTransport, FastAPIWebsocketParams

    class PCMSerializer(FrameSerializer):
        async def serialize(self, frame):
            if isinstance(frame, OutputAudioRawFrame):
                return frame.audio
            if isinstance(frame, InterruptionFrame):
                return '{"type":"interrupt"}'

        async def deserialize(self, data):
            if isinstance(data, bytes) and 0 < len(data) <= 32768 and len(data) % 2 == 0:
                return InputAudioRawFrame(audio=data, sample_rate=16000, num_channels=1)

    await websocket.send_json({'type': 'status', 'text': 'Preparando los modelos de voz…'})
    transport = FastAPIWebsocketTransport(websocket, FastAPIWebsocketParams(
        audio_in_enabled=True, audio_out_enabled=True, audio_in_sample_rate=16000,
        audio_out_sample_rate=24000, serializer=PCMSerializer(), session_timeout=1800))
    await run_transport(transport, websocket)


async def run_transport(transport, websocket=None):
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.pipeline.pipeline import Pipeline
    from pipecat.pipeline.worker import PipelineParams, PipelineWorker
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
    from pipecat.services.whisper.stt import WhisperSTTService
    from pipecat.services.kokoro.tts import KokoroTTSService
    from pipecat.services.openai.llm import OpenAILLMService
    from pipecat.transcriptions.language import Language
    from pipecat.workers.runner import WorkerRunner

    stt = WhisperSTTService(device='cpu', compute_type='int8',
                           settings=WhisperSTTService.Settings(model='base', language=Language.ES))
    tts = KokoroTTSService(settings=KokoroTTSService.Settings(voice='ef_dora', language=Language.ES))
    llm = OpenAILLMService(api_key=os.environ['JARVIS_LLM_TOKEN'], base_url=os.environ['JARVIS_LLM_BASE_URL'],
                          settings=OpenAILLMService.Settings(model=os.environ.get('JARVIS_MODEL', 'jarvis-auto-router'),
                          system_instruction='Eres JARVIS. Habla en español, de forma natural y breve. No uses Markdown.'))
    context = LLMContext()
    user, assistant = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()))
    pipeline = Pipeline([transport.input(), stt, user, llm, tts, transport.output(), assistant])
    worker = PipelineWorker(pipeline, params=PipelineParams(enable_metrics=True, audio_in_sample_rate=16000, audio_out_sample_rate=24000), idle_timeout_secs=120)
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)

    @transport.event_handler('on_client_disconnected')
    async def disconnected(*_):
        await runner.cancel()

    if websocket:
        @transport.event_handler('on_client_connected')
        async def connected(*_):
            await websocket.send_json({'type': 'ready', 'sampleRate': 24000})

        @transport.event_handler('on_session_timeout')
        async def timed_out(*_):
            await runner.cancel()

    try:
        async with asyncio.timeout(1800):
            await runner.run()
    finally:
        await runner.cancel()
