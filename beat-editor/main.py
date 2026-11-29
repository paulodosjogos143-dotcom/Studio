#!/usr/bin/env python3
"""Beat Editor — Edição Automática de Vídeo com Detecção de Batidas (estilo Quiz).

Ponto de entrada do aplicativo. A interface (Kivy) é carregada do
``ui/interface.kv`` e as telas são definidas em ``ui/screens.py``. A lógica
de processamento fica na ``engine/``.

Execução local (desktop):
    python main.py
"""

from __future__ import annotations

import os
import sys

# Garante que o diretório do projeto está no sys.path (usado por PyInstaller
# e pelo buildozer ao embarcar o app).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from kivy.app import App  # noqa: E402
from kivy.lang import Builder  # noqa: E402

# As classes das telas são referenciadas pelo nome no KV; elas precisam
# estar no namespace deste módulo antes de Builder.load_file ser chamado.
from ui.screens import (  # noqa: E402
    EditorScreenManager,
    TelaEfeitos,
    TelaFrequencia,
    TelaInicio,
    TelaProgresso,
    TelaResultado,
    TelaUpload,
)


class BeatEditorApp(App):
    """App principal do Beat Editor."""

    title = "Beat Editor — Edição Automática de Vídeo"

    def build(self):
        # Garante que o MoviePy encontre um ffmpeg válido (desktop e Android).
        from engine.video_editor import resolver_ffmpeg

        resolver_ffmpeg()
        return Builder.load_file(os.path.join(BASE_DIR, "ui", "interface.kv"))


def main() -> None:
    BeatEditorApp().run()


if __name__ == "__main__":
    main()
