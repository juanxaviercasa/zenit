"""Bounded MusicGen baseline. Weights are local; no remote model code or downloads."""
_music_model = None
_music_processor = None

def music_duration(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value not in (3, 5, 10):
        raise ValueError('Elige 3, 5 o 10 segundos de música')
    return int(value)

def music_checkpoint(input_root='/kaggle/input'):
    import json
    from pathlib import Path
    candidates=[]
    for config in sorted(Path(input_root).rglob('config.json')):
        try:
            data=json.loads(config.read_text())
            if data.get('model_type')=='musicgen' and (config.parent/'model.safetensors').is_file():
                candidates.append(config.parent)
        except (ValueError, OSError):
            continue
    if len(candidates)!=1:
        raise RuntimeError('Se necesita exactamente un checkpoint local MusicGen completo')
    return candidates[0]

def load_music(input_root='/kaggle/input'):
    global _music_model, _music_processor
    import torch
    from transformers import AutoProcessor, MusicgenForConditionalGeneration
    checkpoint=music_checkpoint(input_root)
    device='cuda' if torch.cuda.is_available() else 'cpu'
    if device=='cpu':
        import os
        torch.set_num_threads(min(4,os.cpu_count() or 1))
    dtype=torch.float32  # small baseline: robust on CPU and T4, modest memory footprint
    _music_processor=AutoProcessor.from_pretrained(str(checkpoint),local_files_only=True,trust_remote_code=False)
    _music_model=MusicgenForConditionalGeneration.from_pretrained(str(checkpoint),local_files_only=True,torch_dtype=dtype,attn_implementation='eager').to(device).eval()
    return 'musicgen-small'

def generate_music(job, output_root='/kaggle/working'):
    import math
    from pathlib import Path
    import numpy as np
    import soundfile as sf
    import torch
    if _music_model is None or _music_processor is None:
        raise RuntimeError('MusicGen todavía no está cargado')
    duration=music_duration(job.get('duration',5))
    job['stage']='Generando música instrumental'
    torch.manual_seed(job['seed'])
    if torch.cuda.is_available():torch.cuda.manual_seed_all(job['seed'])
    inputs=_music_processor(text=[job['prompt']],padding=True,truncation=True,max_length=256,return_tensors='pt')
    inputs={k:v.to(_music_model.device) for k,v in inputs.items()}
    with torch.inference_mode():
        audio=_music_model.generate(**inputs,do_sample=True,guidance_scale=3,max_new_tokens=duration*50)
    samples=audio[0].detach().float().cpu().numpy().T
    rate=int(_music_model.config.audio_encoder.sampling_rate)
    if not np.isfinite(samples).all() or samples.size==0:
        raise RuntimeError('El modelo devolvió audio inválido')
    rms=float(np.sqrt(np.mean(samples.astype(np.float64)**2)))
    actual=len(samples)/rate
    if rms<1e-6 or not math.isfinite(rms) or actual<duration*0.8:
        raise RuntimeError('El audio generado está vacío, silencioso o incompleto')
    target=Path(output_root)/('jarvis-music-'+job['id']+'.wav')
    target.parent.mkdir(parents=True,exist_ok=True)
    sf.write(str(target),np.clip(samples,-1,1),rate,subtype='PCM_16')
    job.update(duration=round(actual,3),sampleRate=rate,rms=round(rms,6),model='musicgen-small',audio=True)
    return target
