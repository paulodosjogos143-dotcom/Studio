"""Montagem de clipes, efeitos visuais e renderização MP4 (MoviePy 2.x + FFmpeg).

Notas de compatibilidade:
    * MoviePy 2.x: effects são classes aplicadas com ``with_effects``
      (FadeIn, FadeOut, Resize, Loop) e métodos com prefixo ``with_``.
    * Desktop: o ffmpeg vem do ``imageio-ffmpeg``.
    * Android: o python-for-android embarca um ffmpeg construído com
      ``--disable-everything`` (sem encoders). O ``verificar_encoders()``
      desctrói isso e a pipeline levanta um erro claro caso a gravação
      não seja possível.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import traceback
from pathlib import Path
from typing import List, Optional

import numpy as np
from moviepy import (
    AudioFileClip,
    ColorClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
)
from moviepy.video.fx import FadeIn, FadeOut, Loop, Resize

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".gif")
VIDEO_EXTENSIONS = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".3gp")
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus")
MEDIA_EXTENSIONS = VIDEO_EXTENSIONS + IMAGE_EXTENSIONS

#: Estimativa de bytes por segundo do MP4 de saída (720p/30fps).
#: Usada apenas para a barra de progresso, que é aproximada por natureza.
_BYTES_POR_SEGUNDO_ESTIMADO = 350_000


# ---------------------------------------------------------------------------
# FFmpeg
# ---------------------------------------------------------------------------

def resolver_ffmpeg() -> str:
    """Garante que o MoviePy use um ffmpeg funcional e retorna o caminho."""
    # 1) desktop: usa o ffmpeg empacotado pelo imageio-ffmpeg
    try:
        import imageio_ffmpeg

        executavel = imageio_ffmpeg.get_ffmpeg_exe()
        os.environ.setdefault("IMAGEIO_FFMPEG_EXE", executavel)
        return executavel
    except Exception:
        pass

    # 2) Android: usa o ffmpeg embarcado pelo python-for-android
    candidatos = [
        os.path.join(sys.prefix, "bin", "ffmpeg"),
        os.path.join(os.path.dirname(sys.prefix), "bin", "ffmpeg"),
    ]
    for caminho in candidatos:
        if Path(caminho).exists():
            os.environ["IMAGEIO_FFMPEG_EXE"] = caminho
            try:
                from moviepy.config import change_settings

                change_settings({"FFMPEG_BINARY": caminho})
            except Exception:
                pass
            return caminho

    # 3) última alternativa: espera que o ffmpeg esteja no PATH
    return "ffmpeg"


def verificar_encoders(ffmpeg: str = "ffmpeg") -> bool:
    """Verifica se o ffmpeg possui encoders de vídeo (libx264/mpeg4)."""
    try:
        resultado = subprocess.run(
            [ffmpeg, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        saida = resultado.stdout or ""
        return ("libx264" in saida) or ("mpeg4" in saida)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Carga de mídias e segmentos
# ---------------------------------------------------------------------------

def carregar_clip(caminho: str, duracao_maxima: float = 30.0):
    """Carrega um vídeo ou foto como clipe do MoviePy."""
    caminho_p = Path(caminho)
    sufixo = caminho_p.suffix.lower()
    if sufixo in IMAGE_EXTENSIONS:
        clip = ImageClip(str(caminho_p), duration=min(duracao_maxima, 10.0))
    elif sufixo in VIDEO_EXTENSIONS:
        clip = VideoFileClip(str(caminho_p))
        if clip.duration and clip.duration > duracao_maxima:
            clip = clip.subclipped(0, duracao_maxima)
    else:
        raise ValueError(
            f"Formato de mídia não suportado: {sufixo}. "
            f"Use vídeo ({', '.join(VIDEO_EXTENSIONS)}) ou foto "
            f"({', '.join(IMAGE_EXTENSIONS)})."
        )
    return clip


def _segmento(clip, tamanho: float, config, offset: float = 0.0):
    """Extrai um segmento do clip fonte, aplicando os efeitos do Quiz."""
    necessidade = offset + tamanho
    if necessidade > clip.duration:
        # repete o clip o suficiente para cobrir o trecho desejado
        n_repeticoes = int(np.ceil(necessidade / clip.duration))
        clip = clip.with_effects([Loop(n=n_repeticoes)])
    clip = clip.subclipped(offset, offset + tamanho)

    efeitos = []
    if config.tem_zoom:
        # zoom suave (1.15x) para dar dinamismo aos cortes
        efeitos.append(Resize(1.15))
    if config.tem_transicao:
        efeitos.append(FadeIn(0.25))
        efeitos.append(FadeOut(0.25))
    else:
        efeitos.append(FadeIn(0.1))
    if efeitos:
        clip = clip.with_effects(efeitos)
    return clip


def montar_segmentos(clips: List, pontos_corte: List[float], duracao_alvo: float, config):
    """Monta a lista de segmentos cobrindo [0, duracao_alvo] até os cortes."""
    cortes = sorted(p for p in pontos_corte if 0.0 < p < duracao_alvo)
    limites = [0.0] + cortes + [duracao_alvo]

    segmentos = []
    indice_fonte = 0
    n_fontes = len(clips)

    for inicio, fim in zip(limites[:-1], limites[1:]):
        resto = fim - inicio
        while resto > 0.1 and len(segmentos) < config.segmentos_maximos:
            tamanho = min(resto, config.segmento_maximo)
            clip_fonte = clips[indice_fonte % n_fontes]
            indice_fonte += 1
            if clip_fonte.duration and clip_fonte.duration > tamanho:
                # varia o ponto de partida para não repetir sempre o início
                offset = (indice_fonte * 1.5) % (clip_fonte.duration - tamanho)
            else:
                offset = 0.0
            segmentos.append(_segmento(clip_fonte, tamanho, config, offset))
            resto -= tamanho
    return segmentos


def _sobrepor_flashes(clip, pontos_corte: List[float], duracao_flash: float = 0.08):
    """Adiciona um flash branco curto em cada ponto de corte."""
    flashes = []
    for t in pontos_corte:
        if 0 <= t < clip.duration:
            flashes.append(
                ColorClip(
                    size=clip.size, color=(255, 255, 255), duration=duracao_flash
                ).with_start(t)
            )
    if not flashes:
        return clip
    return CompositeVideoClip([clip] + flashes, size=clip.size)


def construir_timeline(segmentos: List, audio_clip, duracao: float, config, pontos_corte=None):
    """Concatena os segmentos, aplica flashes e cola o áudio original."""
    timeline = concatenate_videoclips(segmentos, method="compose")
    timeline = timeline.with_duration(min(duracao, timeline.duration))

    if config.tem_flash and pontos_corte:
        timeline = _sobrepor_flashes(timeline, pontos_corte)

    if audio_clip is not None:
        audio_clip = audio_clip.subclipped(0, timeline.duration)
        timeline = timeline.with_audio(audio_clip)

    return timeline.with_fps(config.fps)


# ---------------------------------------------------------------------------
# Renderização
# ---------------------------------------------------------------------------

class RenderJob:
    """Renderiza o timeline em uma thread e expoe progresso aproximado.

    Attributes:
        concluido: True quando a gravação terminou com sucesso.
        erro: mensagem de erro (com traceback) caso a gravação falhe.
        resultado: dict com detalhes da edição, preenchido na conclusão.
    """

    def __init__(self, clip, caminho_saida: str, config, bytes_por_segundo: int = _BYTES_POR_SEGUNDO_ESTIMADO):
        self.clip = clip
        self.caminho = Path(caminho_saida)
        self.config = config
        self._bytes_por_segundo = bytes_por_segundo
        self.concluido = False
        self.erro: Optional[str] = None
        self.resultado: dict = {}
        self._percentual = 0.0
        self._thread: Optional[threading.Thread] = None

    def iniciar(self) -> "RenderJob":
        self._thread = threading.Thread(target=self._executar, daemon=True)
        self._thread.start()
        return self

    def _executar(self) -> None:
        try:
            self.clip.write_videofile(
                str(self.caminho),
                fps=self.config.fps,
                codec="libx264",
                audio_codec="aac",
                preset="veryfast",
                threads=4,
                logger=None,
            )
            self.concluido = True
            self._percentual = 1.0
        except Exception as exc:  # noqa: BLE001
            self.erro = f"Falha na renderização: {exc}\n{traceback.format_exc()}"

    @property
    def progresso(self) -> float:
        """Progresso aproximado (0.0 a 1.0), baseado no tamanho do arquivo."""
        if self.concluido:
            return 1.0
        # clipe ainda não montado (fase de análise/preparação)
        if self.clip is None or self.clip.duration is None:
            return 0.0
        try:
            tamanho = self.caminho.stat().st_size if self.caminho.exists() else 0
        except OSError:
            tamanho = 0
        estimado = max(1, int(self.clip.duration * self._bytes_por_segundo))
        self._percentual = min(0.99, tamanho / estimado)
        return self._percentual

    def aguardar(self, timeout: Optional[float] = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)


def renderizar(clip, caminho_saida: str, config, bytes_por_segundo: int = _BYTES_POR_SEGUNDO_ESTIMADO) -> RenderJob:
    """Inicia a renderização em background e retorna o RenderJob."""
    return RenderJob(clip, caminho_saida, config, bytes_por_segundo).iniciar()


def liberar_clips(clips) -> None:
    """Fecha os clipes (libera processos ffmpeg e file handles)."""
    for clip in clips:
        try:
            clip.close()
        except Exception:
            pass
