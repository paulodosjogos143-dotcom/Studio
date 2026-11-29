"""Detecção de batidas (BPM), onsets fortes e drops em um arquivo de áudio.

Implementação primária com **librosa** (desktop). No Android (Buildozer) o
librosa não é embargado — ele depende de numba/llvmlite, que não compilam
no python-for-android — então um detector alternativo em numpy/scipy é
usado automaticamente.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

import numpy as np

try:
    import librosa
except ImportError:  # Android: librosa não está disponível no APK
    librosa = None

AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus")


@dataclass
class AudioAnalysis:
    """Resultados da análise de um arquivo de áudio (todos os tempos em s)."""

    caminho: str
    duracao: float
    sr: int
    bpm: float
    batidas: List[float] = field(default_factory=list)
    onsets: List[float] = field(default_factory=list)
    drops: List[float] = field(default_factory=list)

    def resumo(self) -> str:
        return (
            f"BPM: {self.bpm:.1f} · duração: {self.duracao:.1f}s · "
            f"{len(self.batidas)} batidas · {len(self.onsets)} onsets · "
            f"{len(self.drops)} drops"
        )


def analisar_audio(caminho: str, sr: int = 22050) -> AudioAnalysis:
    """Analisa o áudio e retorna BPM, batidas, onsets e drops.

    Args:
        caminho: caminho do arquivo de áudio.
        sr: taxa de amostragem usada para a análise.

    Raises:
        FileNotFoundError: arquivo inexistente.
        ValueError: formato de áudio não suportado.
        RuntimeError: ambiente sem librosa e áudio que não seja WAV.
    """
    caminho_p = Path(caminho)
    if not caminho_p.exists():
        raise FileNotFoundError(f"Áudio não encontrado: {caminho_p}")
    if caminho_p.suffix.lower() not in AUDIO_EXTENSIONS:
        raise ValueError(
            f"Formato de áudio não suportado: {caminho_p.suffix}. "
            f"Use um de: {', '.join(AUDIO_EXTENSIONS)}"
        )
    if librosa is not None:
        return _analisar_com_librosa(caminho_p, sr)
    return _analisar_alternativo(caminho_p, sr)


# ---------------------------------------------------------------------------
# Implementação com librosa (desktop)
# ---------------------------------------------------------------------------

def _analisar_com_librosa(caminho: Path, sr: int) -> AudioAnalysis:
    y, sr = librosa.load(str(caminho), sr=sr, mono=True)

    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, tightness=100)
    bpm = float(tempo)
    batidas = _frames_para_tempos(beat_frames, sr)

    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    onset_frames = librosa.onset.onset_detect(
        y=y, sr=sr, onset_envelope=onset_env, backtrack=True
    )
    onsets = _frames_para_tempos(onset_frames, sr)
    onsets = _filtrar_fortes(onset_frames, onset_env, onsets)

    rms = librosa.feature.rms(y=y)[0]  # hop_length=512 por padrão
    drops = _detectar_drops(rms, sr, hop_length=512)

    return AudioAnalysis(
        caminho=str(caminho),
        duracao=float(len(y) / sr),
        sr=sr,
        bpm=bpm,
        batidas=batidas,
        onsets=onsets,
        drops=drops,
    )


def _frames_para_tempos(frames, sr: int) -> List[float]:
    if frames is None or len(frames) == 0:
        return []
    return [round(float(t), 3) for t in librosa.frames_to_time(frames, sr=sr)]


def _filtrar_fortes(onset_frames, onset_env, onset_times: List[float]) -> List[float]:
    """Mantém apenas os onsets acima do 80º percentil da força."""
    if len(onset_frames) == 0 or len(onset_env) == 0:
        return onset_times
    limite = float(np.percentile(onset_env, 80))
    fortes = [
        t for f, t in zip(onset_frames, onset_times) if onset_env[f] >= limite
    ]
    return fortes if fortes else onset_times


def _detectar_drops(rms: np.ndarray, sr: int, hop_length: int = 512) -> List[float]:
    """Detecta drops: picos do RMS (energia) bem acima da média."""
    if rms is None or rms.size < 10:
        return []
    tempos = librosa.frames_to_time(
        np.arange(len(rms)), sr=sr, hop_length=hop_length
    )
    limite = float(rms.mean()) + 1.1 * float(rms.std())
    return _picos(rms, tempos, limite, min_dist=1.0)


# ---------------------------------------------------------------------------
# Implementação alternativa (numpy/scipy) — Android
# ---------------------------------------------------------------------------

def _analisar_alternativo(caminho: Path, sr: int) -> AudioAnalysis:
    """Detector leve sem librosa: fluxo espectral + RMS + autocorrelação.

    Requer áudio no formato WAV (o Android não consegue decodificar MP3
    sem librosa/ffmpeg). A conversão pode ser feita com:
        ffmpeg -i entrada.mp3 audio.wav
    """
    if caminho.suffix.lower() != ".wav":
        raise RuntimeError(
            "Sem librosa (Android), o áudio deve ser WAV. "
            "Converta com: ffmpeg -i entrada.mp3 audio.wav"
        )

    from scipy.io import wavfile
    from scipy.signal import resample_poly
    from numpy.lib.stride_tricks import sliding_window_view

    taxa, dados = wavfile.read(str(caminho))
    if dados.ndim > 1:
        dados = dados.mean(axis=1)
    dados = dados.astype(np.float32)
    if dados.dtype == np.int16:
        dados = dados / 32768.0
    elif dados.dtype == np.int32:
        dados = dados / 2147483648.0
    elif dados.dtype == np.uint8:
        dados = (dados - 128) / 128.0

    if taxa != sr:
        dados = resample_poly(dados, sr, taxa)

    duracao = float(len(dados) / sr)
    n_fft, hop = 2048, 512

    # --- onset strength via fluxo espectral ------------------------------
    n_frames = 1 + (len(dados) - n_fft) // hop
    if n_frames < 4:
        return AudioAnalysis(str(caminho), duracao, sr, 120.0, [], [], [])
    frames = sliding_window_view(dados, n_fft)[::hop][:n_frames]
    janela = np.hanning(n_fft)
    espectro = np.abs(np.fft.rfft(frames * janela, axis=1))
    fluxo = np.sum(np.maximum(0.0, np.diff(espectro, axis=0)), axis=1)
    fluxo = np.concatenate([[0.0], fluxo])

    if fluxo.std() > 0:
        fluxo = (fluxo - fluxo.mean()) / fluxo.std()
    tempos_fluxo = np.arange(len(fluxo)) * hop / sr
    limite = float(np.percentile(fluxo, 92)) if fluxo.size else 0.0
    onsets = _picos(fluxo, tempos_fluxo, limite, min_dist=0.15)

    # --- batidas via autocorrelação do envelope de onsets -----------------
    bpm = _bpm_autocorrelacao(fluxo, sr, hop)
    batidas = onsets  # sem beat_track, usamos os onsets fortes como batidas

    # --- drops via RMS ----------------------------------------------------
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    tempos_rms = np.arange(len(rms)) * hop / sr
    limite_rms = float(rms.mean()) + 1.1 * float(rms.std())
    drops = _picos(rms, tempos_rms, limite_rms, min_dist=1.0)

    return AudioAnalysis(
        caminho=str(caminho),
        duracao=duracao,
        sr=sr,
        bpm=bpm,
        batidas=batidas,
        onsets=onsets,
        drops=drops,
    )


def _bpm_autocorrelacao(fluxo: np.ndarray, sr: int, hop: int) -> float:
    """Estima o BPM pela autocorrelação do envelope de onsets."""
    if len(fluxo) < 32:
        return 120.0
    acf = np.correlate(fluxo, fluxo, mode="full")[len(fluxo) - 1:]
    acf = acf / (acf[0] + 1e-9)
    # lags correspondentes a 60..180 BPM
    lag_min = max(1, int(sr / (hop * 180)))
    lag_max = min(len(acf) - 1, int(sr / (hop * 60)))
    if lag_max <= lag_min:
        return 120.0
    trecho = acf[lag_min:lag_max]
    melhor = lag_min + int(np.argmax(trecho))
    bpm = 60.0 * sr / (melhor * hop)
    return float(bpm)


# ---------------------------------------------------------------------------
# Cut points
# ---------------------------------------------------------------------------

def pontos_de_corte(analise: AudioAnalysis, config) -> List[float]:
    """Calcula os tempos (em segundos) onde os cortes de vídeo acontecem.

    Aplica as escolhas do Quiz (estilo + frequência) sobre os resultados
    da análise de áudio e garante distância mínima entre cortes.
    """
    from .config import EstiloEdit, FrequenciaCorte

    if config.frequencia == FrequenciaCorte.BATIDA:
        base = list(analise.batidas)
    elif config.frequencia == FrequenciaCorte.DUAS_BATIDAS:
        base = list(analise.batidas[::2])
    else:  # DROP
        base = list(analise.drops) or list(analise.batidas)

    # Estilo agressivo: junta batidas aos onsets fortes para cortes mais
    # rápidos e "estilo quiz" mais intenso.
    if config.estilo == EstiloEdit.AGRESSIVO and config.frequencia == FrequenciaCorte.BATIDA:
        base = sorted(set(base) | {t for t in analise.onsets if t <= config.duracao_segundos})

    if not base:
        # áudio sem padrão detectável: cortes fixos a cada 2 segundos
        base = [float(t) for t in np.arange(1.0, config.duracao_segundos, 2.0)]

    pontos = sorted({round(t, 3) for t in base if 0.1 < t <= config.duracao_segundos})
    pontos = _reduzir_distancia(pontos, min_dist=0.15)
    pontos = pontos[: config.segmentos_maximos]
    if not pontos:
        pontos = [round(min(2.0, config.duracao_segundos), 3)]
    return pontos


def _picos(valores: np.ndarray, tempos: np.ndarray, limite: float, min_dist: float) -> List[float]:
    """Escolhe picos acima de `limite`, com distância mínima `min_dist`."""
    valores = np.asarray(valores)
    candidatos = np.where(valores > limite)[0]
    picos_idx: List[int] = []
    for i in candidatos:
        if picos_idx and (tempos[i] - tempos[picos_idx[-1]]) < min_dist:
            continue
        janela = slice(max(0, i - 3), min(len(valores), i + 4))
        if valores[i] >= valores[janela].max():
            picos_idx.append(int(i))
    return [float(tempos[i]) for i in picos_idx]


def _reduzir_distancia(valores: List[float], min_dist: float) -> List[float]:
    result: List[float] = []
    for v in valores:
        if not result or (v - result[-1]) >= min_dist:
            result.append(v)
    return result
