"""Telas da interface (Kivy) — fluxo interativo estilo Quiz.

Telas:
    TelaInicio      - escolha do estilo do edit (Dinâmico / Lofi / Agressivo).
    TelaFrequencia  - frequência dos cortes (batida / 2 batidas / drops).
    TelaEfeitos     - efeitos visuais + duração final.
    TelaUpload      - upload de áudio e vídeos/fotos.
    TelaProgresso   - barra de progresso da renderização.
    TelaResultado   - vídeo exportado + botão para salvar/abrir.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.properties import (
    BooleanProperty,
    ListProperty,
    NumericProperty,
    StringProperty,
)
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import ScreenManager


class EditorScreenManager(ScreenManager):
    """ScreenManager com estado compartilhado entre as telas."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.state: dict = {}


class TelaInicio(BoxLayout):
    """Escolha do estilo do edit."""

    estilo = StringProperty("Dinâmico")

    def selecionar_estilo(self, opcao: str) -> None:
        self.estilo = opcao

    def avancar(self) -> None:
        self.manager.state["estilo"] = self.estilo
        self.manager.current = "TelaFrequencia"

    def voltar(self) -> None:
        pass


class TelaFrequencia(BoxLayout):
    """Escolha da frequência de corte."""

    frequencia = StringProperty("A cada batida")

    def selecionar(self, opcao: str) -> None:
        self.frequencia = opcao

    def avancar(self) -> None:
        self.manager.state["frequencia"] = self.frequencia
        self.manager.current = "TelaEfeitos"

    def voltar(self) -> None:
        self.manager.current = "TelaInicio"


class TelaEfeitos(BoxLayout):
    """Efeitos visuais e duração final."""

    flash = BooleanProperty(True)
    zoom = BooleanProperty(False)
    transicao = BooleanProperty(True)
    duracao_texto = StringProperty("30s")

    DURANTE_OPCOES = ("15s", "30s", "60s", "90s", "120s")

    def avancar(self) -> None:
        self.manager.state["flash"] = self.flash
        self.manager.state["zoom"] = self.zoom
        self.manager.state["transicao"] = self.transicao
        self.manager.state["duracao_texto"] = self.duracao_texto
        self.manager.current = "TelaUpload"

    def voltar(self) -> None:
        self.manager.current = "TelaFrequencia"


class TelaUpload(BoxLayout):
    """Upload de áudio e de arquivos de vídeo/foto."""

    target = StringProperty("audio")
    audio_selecionado = StringProperty("")
    midias_selecionadas = ListProperty([])
    resumo = StringProperty("Nenhum arquivo selecionado")
    path = StringProperty(os.path.expanduser("~"))
    filters = ListProperty([])

    AUDIO_FILTERS = ["*.mp3", "*.wav", "*.m4a", "*.aac", "*.flac", "*.ogg"]
    MEDIA_FILTERS = [
        "*.mp4", "*.mov", "*.avi", "*.mkv", "*.webm",
        "*.jpg", "*.jpeg", "*.png", "*.gif",
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # garante os filtros corretos logo na abertura da tela
        self.on_target()

    def on_target(self, *_args) -> None:
        self.filters = list(
            self.AUDIO_FILTERS if self.target == "audio" else self.MEDIA_FILTERS
        )

    def selecionar_audio(self) -> None:
        self.target = "audio"

    def selecionar_midias(self) -> None:
        self.target = "media"

    def on_selecao(self, selecionados) -> None:
        if not selecionados:
            return
        if self.target == "audio":
            self.audio_selecionado = selecionados[0]
        else:
            unicas = list(dict.fromkeys(list(self.midias_selecionadas) + list(selecionados)))
            self.midias_selecionadas = unicas
        self._atualizar_resumo()

    def _atualizar_resumo(self) -> None:
        partes = []
        if self.audio_selecionado:
            partes.append("Áudio: " + os.path.basename(self.audio_selecionado))
        if self.midias_selecionadas:
            partes.append(f"{len(self.midias_selecionadas)} mídia(s)")
        self.resumo = " · ".join(partes) if partes else "Nenhum arquivo selecionado"

    def avancar(self) -> None:
        if not self.audio_selecionado or not self.midias_selecionadas:
            self.resumo = "Selecione ao menos 1 áudio e 1 vídeo/foto."
            return
        self._iniciar_edicao()

    def _iniciar_edicao(self) -> None:
        from engine.config import EfeitoVisual, EstiloEdit, FrequenciaCorte, QuizConfig
        from engine.pipeline import editar_video_assincrono

        estado = self.manager.state
        efeitos = []
        if estado.get("flash"):
            efeitos.append(EfeitoVisual.FLASH)
        if estado.get("zoom"):
            efeitos.append(EfeitoVisual.ZOOM)
        if estado.get("transicao"):
            efeitos.append(EfeitoVisual.TRANSICAO)

        config = QuizConfig(
            estilo=EstiloEdit(estado["estilo"]),
            frequencia=FrequenciaCorte(estado["frequencia"]),
            efeitos=efeitos,
            duracao_segundos=float(str(estado["duracao_texto"]).rstrip("s")),
        )

        app = App.get_running()
        saida = os.path.join(
            app.user_data_dir,
            "export",
            f"beat_editor_{time.strftime('%Y%m%d_%H%M%S')}.mp4",
        )

        job = editar_video_assincrono(
            self.audio_selecionado,
            list(self.midias_selecionadas),
            config,
            saida,
            callback_concluido=self._on_concluido,
            callback_erro=self._on_erro,
        )
        self.manager.state["job"] = job
        self.manager.state["saida"] = saida
        self.manager.current = "TelaProgresso"

    def _on_concluido(self, resultado: dict) -> None:
        self.manager.state["resumo"] = (
            f"BPM {resultado['bpm']:.0f} · {len(resultado['cortes'])} cortes · "
            f"{resultado['duracao']:.0f}s"
        )

    def _on_erro(self, erro: Exception) -> None:
        self.manager.state["erro"] = str(erro)

    def voltar(self) -> None:
        self.manager.current = "TelaEfeitos"


class TelaProgresso(BoxLayout):
    """Barra de progresso da renderização."""

    progresso = NumericProperty(0.0)
    status = StringProperty("Preparando…")

    def on_enter(self) -> None:
        self._job = self.manager.state.get("job")
        self._relogio = Clock.schedule_interval(self._atualizar, 0.2)

    def on_leave(self) -> None:
        if hasattr(self, "_relogio"):
            self._relogio.cancel()

    def _atualizar(self, *_args) -> None:
        job = getattr(self, "_job", None)
        if job is None:
            return
        if job.concluido:
            self.progresso = 1.0
            self.status = "Concluído!"
            if hasattr(self, "_relogio"):
                self._relogio.cancel()
            self.manager.current = "TelaResultado"
            return
        if job.erro:
            self.status = "Erro durante a renderização…"
            if hasattr(self, "_relogio"):
                self._relogio.cancel()
            self.manager.current = "TelaResultado"
            return
        self.progresso = job.progresso
        self.status = f"Renderizando… {self.progresso:.0%}"

    def voltar(self) -> None:
        # A renderização continua em background; a navegação só volta para o upload.
        self.manager.current = "TelaUpload"


class TelaResultado(BoxLayout):
    """Resultado da edição: caminho do vídeo e ações."""

    caminho = StringProperty("")
    resumo = StringProperty("")

    def on_enter(self) -> None:
        self.caminho = self.manager.state.get("saida", "")
        self.resumo = self.manager.state.get("resumo", "")
        erro = self.manager.state.get("erro")
        if erro:
            self.resumo = "Erro: " + erro

    def abrir_pasta(self) -> None:
        pasta = os.path.dirname(self.caminho) or os.getcwd()
        try:
            if sys.platform.startswith("win"):
                os.startfile(pasta)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", pasta])
            else:
                subprocess.Popen(["xdg-open", pasta])
        except Exception:
            pass

    def nova_edicao(self) -> None:
        self.manager.current = "TelaUpload"
