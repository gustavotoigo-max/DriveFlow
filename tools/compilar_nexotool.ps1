# Gera a versão Nexotool (a do site, com licença) com o Nuitka, em dist\DriveFlow\DriveFlow.exe.
# O Nuitka transforma o código Python em C compilado: bem mais difícil de ler e alterar para burlar a licença do que
# os .pyc que o PyInstaller empacota. A Datarestore continua no PyInstaller (DriveFlow.spec).
# Uso (na raiz do repositório): ./tools/compilar_nexotool.ps1 [-Python <python.exe>]
param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath "$PSScriptRoot\.."

$versao = [regex]::Match((Get-Content driveflow/version.py -Raw), "__version__ = '(\d+\.\d+\.\d+)'").Groups[1].Value
if (-not $versao) { throw '__version__ não encontrada em driveflow/version.py' }
& $Python -m marca_ui.definir_marca nexotool
if ($LASTEXITCODE) { throw 'Falha ao fixar a marca.' }

$obra = Join-Path $PWD 'build-nuitka'
if (Test-Path $obra) { Remove-Item $obra -Recurse -Force }
$dados = @('upload.png', 'upload.ico', 'transferencias_24px.png', 'historico_24px.png', 'config_24px.png',
           'lista_24px.png', 'graficos.svg', 'check.svg', 'chevron.svg', 'google_drive.svg', 'gmail.svg',
           'play_24px.png', 'pausa_24px.png', 'stop.png', 'remover.png', 'driveflow/update_helper.ps1') |
    ForEach-Object { "--include-data-files=$_=$_" }
# Cliente OAuth opcional (nunca no Git): habilita "Entrar com Google".
if (Test-Path driveflow/oauth_client.json) { $dados += '--include-data-files=driveflow/oauth_client.json=driveflow/oauth_client.json' }
& $Python -m nuitka --standalone --assume-yes-for-downloads --msvc=latest --enable-plugin=pyside6 `
    --windows-console-mode=disable --windows-icon-from-ico=icones/nexotool.ico `
    --company-name=Nexotool --product-name=DriveFlow --file-description=DriveFlow `
    --file-version=$versao --product-version=$versao `
    --include-module=marca_ui._marca_build `
    --include-data-dir=icons=icons --include-data-dir=icones=icones `
    --include-data-dir=marca_ui/recursos=marca_ui/recursos @dados `
    --output-dir=$obra --output-filename=DriveFlow.exe run.py
$falhou = $LASTEXITCODE
Remove-Item marca_ui/_marca_build.py -ErrorAction SilentlyContinue   # fora do pacote, vale a variável MARCA
if ($falhou) { throw "O Nuitka falhou (código $falhou)." }

if (Test-Path dist/DriveFlow) { Remove-Item dist/DriveFlow -Recurse -Force }
New-Item -ItemType Directory -Force dist | Out-Null
Move-Item (Join-Path $obra 'run.dist') dist/DriveFlow

# Confere se o executável abre, acha os arquivos e as bibliotecas (Firestore, QR, assinatura Ed25519 da licença).
$saida = Join-Path $PWD 'build-nuitka\smoke.json'
$p = Start-Process dist/DriveFlow/DriveFlow.exe -ArgumentList @('--smoke-test', $saida) -PassThru
if (-not $p.WaitForExit(120000)) { $p.Kill(); throw 'O executável gerado não respondeu.' }
$r = Get-Content $saida -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not ($r.ok -and $r.assets -and $r.icon -and $r.monitoring_dependencies -and $r.signature) -or $r.version -ne $versao) {
    throw "O executável gerado falhou no teste: $($r | ConvertTo-Json -Compress)"
}
"DriveFlow $versao (Nexotool, Nuitka) gerado e conferido: dist\DriveFlow\DriveFlow.exe"
