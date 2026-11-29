"""Configurações do Quiz de edição.

As escolhas do usuário no fluxo interativo estilo "Quiz" são modeladas
aqui em enums/dataclasses, de modo que a engine possa agir sobre elas de
forma tipada e sem depender da interface.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List


class EstiloEdit(str, Enum):
    """Estilos de edição disponíveis no Quiz."""

    DINAMICO = "dinâmico"
    LOFI = "lofi"
    AGRESSIVO = "agressivo"


class FrequenciaCorte(str, Enum):
    """Frequência em que os cortes de vídeo acontecem."""

    BATIDA = "a cada batida"
    DUAS_BATIDAS = "a cada 2 batidas"
    DROP = "nos drops"


class EfeitoVisual(str, Enum):
    """Efeitos visuais que podem ser aplicados aos cortes."""

    FLASH = "flash branco"
    ZOOM = "zoom"
    TRANSICAO = "transições"


@dataclass
class QuizConfig:
    """Escolhas do usuário; alimenta toda a pipeline de edição.

    Attributes:
        estilo: estilo do edit (Dinâmico / Lofi / Agressivo).
        frequencia: onde os cortes acontecem.
        efeitos: lista de efeitos visuais habilitados.
        duracao_segundos: duração final do vídeo (0 = usa a duração do áudio).
        fps: taxa de quadros da saída.
        qualidade: perfil de saída (``720p`` / ``1080p``) — usado para estimar
            o tamanho do arquivo na barra de progresso.
        segmento_maximo: tamanho máximo (s) de um segmento de fonte.
        segmentos_maximos: limite de segmentos para não estourar o render.
    """

    estilo: EstiloEdit = EstiloEdit.DINAMICO
    frequencia: FrequenciaCorte = FrequenciaCorte.BATIDA
    efeitos: List[EfeitoVisual] = field(default_factory=list)
    duracao_segundos: float = 30.0
    fps: int = 30
    qualidade: str = "720p"
    segmento_maximo: float = 8.0
    segmentos_maximos: int = 60

    def __post_init__(self) -> None:
        # Normaliza as enums caso a UI passe strings.
        if isinstance(self.estilo, str):
            self.estilo = EstiloEdit(self.estilo)
        if isinstance(self.frequencia, str):
            self.frequencia = FrequenciaCorte(self.frequencia)
        self.efeitos = [
            EfeitoVisual(e) if isinstance(e, str) else e for e in self.efeitos
        ]
        self.duracao_segundos = float(self.duracao_segundos)
        if self.duracao_segundos <= 0:
            self.duracao_segundos = 30.0

    # -- helpers ---------------------------------------------------------
    @property
    def tem_flash(self) -> bool:
        return EfeitoVisual.FLASH in self.efeitos

    @property
    def tem_zoom(self) -> bool:
        return EfeitoVisual.ZOOM in self.efeitos

    @property
    def tem_transicao(self) -> bool:
        return EfeitoVisual.TRANSICAO in self.efeitos
