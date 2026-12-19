@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PHPWEB="
rem Respetar el orden de PATH, sin buscar ejecutables en el directorio actual.
for /f "delims=" %%P in ('%SystemRoot%\System32\where.exe $PATH:php.exe 2^>nul') do if not defined PHPWEB (
  set "CANDIDATE=%%P"
  call :probe
)
rem Alternativas para doble clic desde el Explorador y equipos con Laragon.
for %%D in ("%LOCALAPPDATA%\Programs\PHP" "%ProgramFiles%\PHP" "%SystemDrive%\laragon\bin\php" "C:\laragon\bin\php" "C:\php" "C:\xampp\php") do if not defined PHPWEB (
  set "CANDIDATE=%%~D\php.exe"
  call :probe
  for /d %%V in ("%%~D\*") do if not defined PHPWEB (
    set "CANDIDATE=%%~fV\php.exe"
    call :probe
  )
)
if not defined PHPWEB (
  echo No se encontro PHP 8.3 o superior de la serie 8 con SQLite, mbstring y OpenSSL.
  echo Agrega la carpeta de php.exe al PATH y vuelve a abrir la terminal.
  goto error
)
for %%P in ("%PHPWEB%") do set "PATH=%%~dpP;%PATH%"
"%PHPWEB%" %PHP_ARGS% -r "echo 'PHP ', PHP_VERSION, ' - ', PHP_BINARY, PHP_EOL;" || goto error
if not exist vendor\autoload.php (
  echo Faltan paquetes. Ejecuta composer install --working-dir=web desde la raiz.
  goto error
)
if not exist ..\.venv\Scripts\python.exe (
  echo Falta el entorno Python .venv en la raiz del proyecto.
  goto error
)
if /i "%~1"=="--check" (
  "%PHPWEB%" %PHP_ARGS% -r "require 'vendor/autoload.php'; echo 'Laravel ', Illuminate\Foundation\Application::VERSION, ' - SQLite OK', PHP_EOL;" || exit /b 1
  exit /b 0
)
title Signum SOL Web
if not exist .env (
  if exist database\signum.sqlite (
    echo Existe signum.sqlite sin .env. Restaura el archivo .env original antes de continuar.
    goto error
  )
  copy .env.example .env >nul || goto error
  "%PHPWEB%" %PHP_ARGS% artisan key:generate || goto error
)
set "APP_ENV=production"
set "APP_DEBUG=false"
set "APP_URL=http://127.0.0.1:8183"
set "SESSION_COOKIE=signum_sol_local"
set "SESSION_ENCRYPT=true"
set "DB_CONNECTION=sqlite"
set "DB_DATABASE=%CD%\database\signum.sqlite"
set "SIGNUM_SUNAT_LOCAL=true"
if not exist database\signum.sqlite type nul > database\signum.sqlite
"%PHPWEB%" %PHP_ARGS% artisan migrate --force || goto error
"%PHPWEB%" %PHP_ARGS% artisan signum:admin || goto error
echo Abre http://127.0.0.1:8183 en tu navegador
"%PHPWEB%" %PHP_ARGS% -S 127.0.0.1:8183 -t public
exit /b %errorlevel%

:probe
if not exist "%CANDIDATE%" exit /b 0
"%CANDIDATE%" -r "exit(PHP_VERSION_ID >= 80300 && PHP_VERSION_ID < 90000 && extension_loaded('mbstring') && extension_loaded('openssl') ? 0 : 1);" >nul 2>&1
if errorlevel 1 exit /b 0
set "PHP_ARGS="
for %%E in (pdo_sqlite sqlite3) do (
  "%CANDIDATE%" -r "exit(extension_loaded('%%E') ? 0 : 1);" >nul 2>&1
  if errorlevel 1 call :enable %%E
)
"%CANDIDATE%" %PHP_ARGS% -r "exit(extension_loaded('pdo_sqlite') && extension_loaded('sqlite3') ? 0 : 1);" >nul 2>&1
if not errorlevel 1 set "PHPWEB=%CANDIDATE%"
exit /b 0

:enable
set "PHP_ARGS=%PHP_ARGS% -d extension=%1"
exit /b 0

:error
echo Revisa web\README.md
if /i not "%~1"=="--check" pause
exit /b 1
