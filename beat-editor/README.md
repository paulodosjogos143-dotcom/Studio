# Beat Editor — Edição Automática de Vídeo com Detecção de Batidas (estilo Quiz)

Aplicativo desktop/móvel (Python + Kivy) que edita vídeos automaticamente,
cortando-os exatamente nos picos de áudio (batidas, onsets e drops) e
gerando um MP4 final. A interface guia o usuário em um fluxo interativo
estilo **Quiz**: escolha do estilo do edit, frequência dos cortes, efeitos
visuais e duração final.

O repositório inclui um **pipeline de CI/CD (GitHub Actions)** que compila
automaticamente:

- o instalador **Windows (`.exe`)** com PyInstaller;
- o instalador **Android (`.apk`)** com Buildozer/python-for-android;
- e publica uma **Release** no GitHub com ambos os arquivos.

> O aplicativo está neste diretório `beat-editor/`. O repositório também
> contém outro projeto (motor C++) na raiz; os arquivos do Beat Editor são
> todos dentro de `beat-editor/` e o workflow de CI roda de lá.

---

## 1. Funcionalidades

### Interface (UI — Kivy, desktop e Android)
- Fluxo interativo estilo **Quiz**:
  - **Estilo do Edit**: Dinâmico, Lofi, Agressivo.
  - **Frequência de corte**: a cada batida, a cada 2 batidas, nos drops.
  - **Efeitos visuais**: flash branco, zoom, transições.
  - **Duração final**: 15s, 30s, 60s, 90s ou 120s.
- Upload de **1 arquivo de áudio** e **múltiplos arquivos de vídeo/foto**.
- **Barra de progresso** de renderização.
- Tela de resultado com o caminho do vídeo e botão para abrir a pasta.

### Mecanismo de Processamento (Engine)
- Detecção de **BPM**, **onsets (batidas fortes)** e **drops** com
  **librosa** no desktop (detector numpy/scipy automático no Android).
- Sincronização dos **cortes de vídeo exatamente nos picos de áudio**
  conforme as escolhas do Quiz, com **MoviePy + FFmpeg**.
- Efeitos: flash branco nos cortes, zoom suave, fade in/out (transições).
- Renderização e exportação do vídeo final em **MP4 (H.264/AAC)**.

---

## 2. Estrutura do repositório

```
beat-editor/
├── main.py                # Ponto de entrada: carrega a UI Kivy e inicia o app
├── engine/                # Módulos de detecção de batida e edição de vídeo
│   ├── __init__.py
│   ├── config.py          # Escolhas do Quiz (estilo, frequência, efeitos, duração)
│   ├── audio_analysis.py  # BPM, onsets, drops (librosa ou numpy/scipy)
│   ├── video_editor.py    # Montagem de clipes, efeitos e renderização MP4
│   └── pipeline.py        # Orquestração completa (áudio -> cortes -> render)
├── ui/                    # Interface Kivy
│   ├── __init__.py
│   ├── interface.kv       # Layout das telas estilo Quiz
│   └── screens.py         # Telas: Quiz, Upload, Progresso, Resultado
├── assets/                # Recursos estáticos (ícones, samples)
├── requirements.txt       # Dependências do Python
├── buildozer.spec         # Configuração para compilar o .apk no Android
└── README.md
.github/
└── workflows/
    └── build.yml          # Pipeline CI/CD: .exe, .apk e Release
```

---

## 3. Pré-requisitos

- **Python 3.10+**
- **FFmpeg** no PATH (necessário para decodificar/encodear áudio e vídeo)
  - Windows: `scoop install ffmpeg` ou baixar de https://ffmpeg.org
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`
- **Git**

Para compilar localmente o APK (Android):
- **Java JDK 17+**
- **Buildozer**: `pip install buildozer`
  - Buildozer baixa o Android SDK/NDK automaticamente na primeira compilação
    (o primeiro build leva de 20 a 40 minutos).

---

## 4. Execução local (desktop)

```bash
cd beat-editor

python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements.txt

python main.py
```

Ao iniciar, o app abre a primeira tela do Quiz (Estilo do Edit) e o
fluxo segue: **Frequência de Corte → Efeitos e Duração → Upload → Render**.

O vídeo exportado é salvo em:

```
<usuario>/.local/share/BeatEditor/export/beat_editor_<data>_<hora>.mp4
```

(Windows: `%LOCALAPPDATA%\BeatEditor\export\`)

### Teste rápido da engine (sem UI)

```python
from engine import QuizConfig, EstiloEdit, FrequenciaCorte, EfeitoVisual, editar_video

config = QuizConfig(
    estilo=EstiloEdit.DINAMICO,
    frequencia=FrequenciaCorte.BATIDA,
    efeitos=[EfeitoVisual.FLASH, EfeitoVisual.TRANSICAO],
    duracao_segundos=30,
)
resultado = editar_video("musica.mp3", ["video1.mp4", "foto1.jpg"], config, "saida.mp4")
print(resultado)
```

---

## 5. Build local dos instaladores

### Windows (.exe) — PyInstaller

```bash
cd beat-editor
pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed \
    --name BeatEditor main.py
```

O executável fica em `beat-editor/dist/BeatEditor.exe`.

### Android (.apk) — Buildozer

```bash
cd beat-editor
pip install buildozer

# APK de debug (para testar em um dispositivo)
buildozer -v android debug

# APK release assinado (exige o keystore abaixo)
export P4A_RELEASE_KEYSTORE=~/.keystore/beateditor.keystore
export P4A_RELEASE_KEYSTORE_PASSWD=sua-senha
export P4A_RELEASE_KEYALIAS=beateditor
export P4A_RELEASE_KEYALIAS_PASSWD=sua-senha-alias
buildozer -v android release
```

O APK fica em `beat-editor/bin/` (ex.:
`bin/BeatEditor-0.1.0-arm64-v8a-debug.apk`).

---

## 6. Como subir o projeto para o GitHub e acionar a compilação

### Passo 1 — Preparar o repositório local

```bash
cd beat-editor
git init
git add .
git commit -m "Beat Editor: app de edição automática com detecção de batidas"
```

> Se o repositório já existe (com o motor C++ na raiz), basta fazer o
> commit/push dos arquivos de `beat-editor/` e de
> `.github/workflows/build.yml` no ramo `main`.

### Passo 2 — Criar o repositório no GitHub

1. Acesse **https://github.com/novo > New repository**.
2. Crie o repositório (público ou privado) **sem** inicializar com README
   (para não precisar fazer merge direto).
3. Copie a URL do repositório.

### Passo 3 — Subir o código

```bash
git remote add origin https://github.com/<sua-conta>/<nome-do-repo>.git
git push -u origin main
```

### Passo 4 — Acionar a compilação

Ao fazer o push para `main`, o workflow
[`.github/workflows/build.yml`](../.github/workflows/build.yml) dispara
automaticamente:

- **`build-windows`** — compila `BeatEditor.exe` com PyInstaller em
  `windows-latest`.
- **`build-android`** — compila o `.apk` com Buildozer em `ubuntu-latest`.

Acompanhe na aba **Actions** do repositório. O `.exe` e o `.apk` ficam
disponíveis em **Artifacts** de cada workflow:

- `BeatEditor-Windows`
- `BeatEditor-Android`

(A compilação Android é pesada: a primeira pode levar **20–40 min**; os
builds posteriores usam o cache do Buildozer e ficam mais rápidos.)

### Passo 5 — Publicar uma Release com os instaladores

Para publicar uma Release com os arquivos de forma automática:

```bash
git tag v0.1.0
git push origin v0.1.0
```

O push da tag aciona o job **`release`**, que baixa os artifacts do
`.exe` e do `.apk` e cria a Release na aba **Releases** do GitHub, com
os dois arquivos para download.

### Passo 6 (opcional) — APK release assinado no CI

Crie um keystore (localmente) e adicione os secrets no repositório:
**Settings → Secrets and variables → Actions → New repository secret**:

| Secret                    | Conteúdo                                            |
| ------------------------- | --------------------------------------------------- |
| `ANDROID_KEYSTORE_BASE64` | keystore em base64 (`base64 -w0 beateditor.keystore`) |
| `ANDROID_KEYSTORE_PASSWD` | senha do keystore                                   |
| `ANDROID_KEYALIAS`        | alias da chave                                      |
| `ANDROID_KEYALIAS_PASSWD` | senha do alias                                      |

Criando o keystore:

```bash
keytool -genkey -v -keystore beateditor.keystore \
    -alias beateditor -keyalg RSA -keysize 2048 -validity 10000
```

Com os secrets definidos, o job `build-android` também produz um APK
release assinado (`*-release.apk`), que entra no artifact e na Release.

---

## 7. Como funciona o engine

1. **Análise de áudio** (`engine/audio_analysis.py`):
   - `librosa` calcula **BPM** (`beat_track`), **onsets**
     (`onset_detect`/`onset_strength`) e **drops** (picos do RMS acima da
     média). No Android (sem librosa) um detector numpy/scipy faz o mesmo
     via fluxo espectral + autocorrelação + RMS.
2. **Pontos de corte** (`pontos_de_corte`): combina a frequência
   selecionada no Quiz com os tempos detectados (batida, 2 batidas, drops)
   e, no estilo *Agressivo*, junta também os onsets fortes.
3. **Montagem** (`engine/video_editor.py`):
   - carrega vídeos/fotos (fotos viram `ImageClip`; vídeos curtos são
     repetidos com `Loop`);
   - divide o timeline no tempo dos cortes, variando o ponto de início de
     cada fonte;
   - aplica **flash branco** (overlay `ColorClip`), **zoom** (`Resize`),
     **transições** (`FadeIn`/`FadeOut`);
   - cola o áudio original (subclipado até a duração final) e grava o MP4
     com `libx264`/`AAC` em background, com progresso aproximado.
4. **Pipeline** (`engine/pipeline.py`): orquestra tudo e expone a versão
   síncrona (`editar_video`) e assíncrona (`editar_video_assincrono`) usada
   pela UI.

---

## 8. Limitações conhecidas (Android)

- **librosa/numba não compilam no python-for-android.** O APK usa o
  detector numpy/scipy, que exige áudio em **WAV** (converta com
  `ffmpeg -i entrada.mp3 audio.wav`).
- **ffmpeg do python-for-android é construído com `--disable-everything`**
  (sem encoders). Isso significa que a gravação do MP4 **no dispositivo**
  pode falhar com um erro claro de "sem encoders". O app detecte isso e
  exibe a mensagem. Para gravação real no dispositivo, a alternativa
  recomendada é embarcar um ffmpeg com encoders (ex.: incluir a receita
  `ffpyplayer_codecs` ou um ffmpeg-kit) e adaptar a etapa de gravação.
  **No desktop o fluxo completo funciona**.
- O progresso da renderização é **aproximado** (por tamanho do arquivo
  parcial), pois o MoviePy não expone progresso exato.

## 9. Solução de problemas

- **`ModuleNotFoundError: librosa`** no desktop: rode
  `pip install -r requirements.txt`.
- **`ffmpeg not found`**: instale o FFmpeg e adicione-o ao PATH; no desktop
  o `imageio-ffmpeg` já traz um binário.
- **Build Android muito lento / falha de timeout**: ative o cache do
  Buildozer no workflow (já feito) e aumente `timeout-minutes` do job.
- **PyInstaller não acha módulos do Kivy**: certifique-se de usar a versão
  mais recente do `pyinstaller` (6.x), que inclui hooks para o Kivy.
- **APK não installa**: verifique a arquitetura (`android.archs`) do seu
  dispositivo (arm64-v8a / armeabi-v7a).
