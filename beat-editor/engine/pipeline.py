"""Orquestração da edição: áudio -> detecção -> cortes -> montagem -> renderização."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable, List, Optional

from moviepy import AudioFileClip

from .audio_analysis import AudioAnalysis, analisar_audio, pontos_de_corte
from .config import QuizConfig
from .video_editor import (
    RenderJob,
    carregar_clip,
    construir_timeline,
    liberar_clips,
    montar_segmentos,
    resolver_ffmpeg,
    verificar_encoders,
)


def preparar_edicao(caminho_audio: str, caminhos_midia: List[str], config: QuizConfig):
    """Faz a análise do áudio e monta o timeline (sem renderizar).

    Returns:
        (analise, timeline, clips_para_liberar, cortes)
    """
    ffmpeg = resolver_ffmpeg()
    if not verificar_encoders(ffmpeg):
        raise RuntimeError(
            "O ffmpeg disponível não possui encoders de vídeo (libx264/mpeg4). "
            "Isso acontece no Android, onde o python-for-android embarca um "
            "ffmpeg construído com --disable-everything. Corra a edição no "
            "desktop ou embarque um ffmpeg com encoders (ex.: via ffpyplayer_codecs)."
        )

    if not caminhos_midia:
        raise ValueError("Selecione pelo menos um arquivo de vídeo ou foto.")

    analise = analisar_audio(caminho_audio)

    # duração final: não pode superar a do áudio
    config.duracao_segundos = max(1.0, min(config.duracao_segundos, analise.duracao))
    cortes = pontos_de_corte(analise, config)

    clips = [carregar_clip(m, config.duracao_segundos) for m in caminhos_midia]
    segmentos = montar_segmentos(clips, cortes, config.duracao_segundos, config)

    audio = AudioFileClip(str(Path(caminho_audio)))
    timeline = construir_timeline(segmentos, audio, config.duracao_segundos, config, cortes)

    clips_para_liberar = list(clips) + list(segmentos) + [timeline]
    return analise, timeline, clips_para_liberar, cortes


def editar_video(
    caminho_audio: str,
    caminhos_midia: List[str],
    config: QuizConfig,
    caminho_saida: str,
    callback_progresso: Optional[Callable[[float], None]] = None,
) -> dict:
    """Executa a edição completa (bloqueia até a renderização acabar).

    Returns:
        Dict com BPM, cortes, duração e caminho da saída.
    """
    caminho_saida_p = Path(caminho_saida)
    caminho_saida_p.parent.mkdir(parents=True, exist_ok=True)

    analise, timeline, clips, cortes = preparar_edicao(caminho_audio, caminhos_midia, config)
    job = RenderJob(timeline, str(caminho_saida_p), config).iniciar()

    if callback_progresso:
        while not job.concluido:
            callback_progresso(job.progresso)
            time.sleep(0.2)
    job.aguardar()
    liberar_clips(clips)

    if job.erro:
        raise RuntimeError(job.erro)

    return {
        "bpm": analise.bpm,
        "cortes": cortes,
        "duracao": config.duracao_segundos,
        "saida": str(caminho_saida_p),
        "resumo": analise.resumo(),
    }


def editar_video_assincrono(
    caminho_audio: str,
    caminhos_midia: List[str],
    config: QuizConfig,
    caminho_saida: str,
    callback_progresso: Optional[Callable[[float], None]] = None,
    callback_concluido: Optional[Callable[[dict], None]] = None,
    callback_erro: Optional[Callable[[Exception], None]] = None,
) -> RenderJob:
    """Executa a edição em uma thread e retorna o RenderJob.

    A UI monitora ``job.progresso`` / ``job.concluido`` / ``job.erro``.
    """
    caminho_saida_p = Path(caminho_saida)
    caminho_saida_p.parent.mkdir(parents=True, exist_ok=True)

    # job temporário: o clipe real é atribuído antes da renderização
    job = RenderJob(None, str(caminho_saida_p), config)

    def _roda() -> None:
        try:
            analise, timeline, clips, cortes = preparar_edicao(
                caminho_audio, caminhos_midia, config
            )
            job.clip = timeline
            RenderJob._executar(job)  # grava o MP4 com o job real
            job.resultado = {
                "bpm": analise.bpm,
                "cortes": cortes,
                "duracao": config.duracao_segundos,
                "saida": str(caminho_saida_p),
                "resumo": analise.resumo(),
            }
            liberar_clips(clips)
            if job.erro:
                raise RuntimeError(job.erro)
            if callback_concluido:
                callback_concluido(job.resultado)
        except Exception as exc:  # noqa: BLE001
            job.erro = job.erro or str(exc)
            if callback_erro:
                callback_erro(exc)

    job._thread = threading.Thread(target=_roda, daemon=True)
    job._thread.start()
    return job
