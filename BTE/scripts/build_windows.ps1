# Gera BioToEducation.exe (arquivo único) com `flet pack` (PyInstaller).
# Não precisa de Visual Studio nem Flutter.
#
# Uso (na pasta BTE):   powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
#
# Se existir src\.env (com BTE_MONGO_URI), ele é embutido no .exe para o login
# funcionar. ATENÇÃO: qualquer pessoa com o .exe consegue extrair essa senha.
# Sem src\.env, o .exe funciona no modo offline (e lê ~\.bte\.env se existir).

$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$python = Join-Path $raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "Criando ambiente virtual..."
    python -m venv .venv
    & $python -m pip install --upgrade pip
    & $python -m pip install -r requirements.txt pyinstaller
}

Write-Host "Rodando testes..."
& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Testes falharam; build cancelado." }

$versao = (Select-String -Path pyproject.toml -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value

# PyInstaller usa ';' como separador origem;destino no Windows
# (relativos a src\, onde o pack roda)
$dados = @(
    "assets;assets",
    "bte\dados;bte\dados"
)
if (Test-Path "src\.env") {
    Write-Warning "src\.env encontrado: a string de conexão do MongoDB será embutida no .exe."
    $dados += ".env;."
}

Set-Location src
& $python -m flet.cli pack main.py `
    --name BioToEducation `
    --icon assets\LogoIcone.ico `
    --product-name "BioToEducation" `
    --product-version $versao `
    --file-version "$versao.0" `
    --company-name "BioToEducation" `
    --copyright "Copyright (C) 2024-2026 Pedro Rebello" `
    --distpath ..\dist `
    --add-data @dados `
    --yes
$codigo = $LASTEXITCODE
Set-Location $raiz
Remove-Item -Recurse -Force src\build -ErrorAction SilentlyContinue
Remove-Item -Force src\*.spec -ErrorAction SilentlyContinue
if ($codigo -ne 0) { throw "flet pack falhou (código $codigo)." }

Write-Host ""
Write-Host "Pronto: $raiz\dist\BioToEducation.exe"
