"""Engine de edição automática de vídeo com detecção de batidas.

Módulos:
    config          - escolhas do Quiz (estilo, frequência de corte, efeitos, duração).
    audio_analysis  - BPM, onsets fortes e drops (librosa ou detector numpy/scipy).
    video_editor    - montagem de clipes, efeitos visuais e renderização MP4.
    pipeline        - orquestração completa (áudio -> cortes -> renderização).
"""

from .audio_analysis import AudioAnalysis, analisar_audio, pontos_de_corte
from .config import EfeitoVisual, EstiloEdit, FrequenciaCorte, QuizConfig
from .pipeline import editar_video, editar_video_assincrono
from .video_editor import RenderJob, resolver_ffmpeg

__all__ = [
    "AudioAnalysis",
    "analisar_audio",
    "pontos_de_corte",
    "EfeitoVisual",
    "EstiloEdit",
    "FrequenciaCorte",
    "QuizConfig",
    "editar_video",
    "editar_video_assincrono",
    "RenderJob",
    "resolver_ffmpeg",
]
