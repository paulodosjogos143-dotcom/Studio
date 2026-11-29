# buildozer.spec — configuração para compilar o APK (Android) via Buildozer.
# Documentação: https://buildozer.readthedocs.io/
#
# Para compilar:
#   cd beat-editor
#   buildozer -v android debug     # APK de debug (para testar)
#   buildozer -v android release   # APK assinado (exige P4A_RELEASE_KEYSTORE*)

[app]

# (Nome do app; vira o nome do APK e do app no dispositivo)
title = Beat Editor

# Nome do pacote e domínio (obrigatórios para Android)
package.name = BeatEditor
package.domain = com.beateditor

package.version = 0.1.0

# Diretório das fontes (o diretório onde está o buildozer.spec)
source.dir = .

# Formatos e pastas incluídos no APK
source.include_exts = py,kv,png,jpg,jpeg,mp3,wav,ogg,mp4
source.include_dirs = engine, ui, assets

# Dependências Python embutidas no APK.
#
# IMPORTANTE: o librosa/numba NÃO funcionam no Android (não compilam no
# python-for-android). O engine usa automaticamente o detector numpy/scipy
# quando o librosa não está disponível — portanto ele não está nesta lista.
#
# O ffmpeg do python-for-android é construído com --disable-everything
# (sem encoders). Para gravação real de MP4 no dispositivo, veja a seção
# "Limitações conhecidas" do README.
requirements = kivy,numpy,scipy,Pillow,moviepy,ffmpeg

# Versão do Python embarcada no APK (ajustar se o buildozer falhar)
python.version = 3.11

# Origens de origem
orientation = sensor
fullscreen = 0

[android]

android.api = 33
android.minapi = 24
android.targetapi = 33

# Arquiteturas compiladas (emular x86 não é necessário para dispositivos)
android.archs = arm64-v8a, armeabi-v7a

# Permissões
android.permissions = INTERNET, WRITE_EXTERNAL_STORAGE, READ_EXTERNAL_STORAGE

# Aceita automaticamente as licenças do SDK (evite prompt interativo no CI)
android.accept_sdk_license = True

android.wakelock = 0

[buildozer]

# Log detalhado (útil no CI)
log_level = 2
warn_on_missing_SDK_tools = 0
