@echo off
cd /d "%~dp0" || exit /b 1
title Signum SOL Web
setlocal
set "PATH=C:\laragon\bin\php\php-8.3.16-Win32-vs16-x64;%PATH%"
set "PHPWEB=php -d extension=pdo_sqlite -d extension=sqlite3"
if not exist vendor\autoload.php goto error
if not exist .env (
  copy .env.example .env >nul
  %PHPWEB% artisan key:generate || goto error
)
if not exist ..\.venv\Scripts\python.exe goto error
set "APP_ENV=production"
set "APP_DEBUG=false"
set "APP_URL=http://127.0.0.1:8183"
set "SESSION_COOKIE=signum_sol_local"
set "SESSION_ENCRYPT=true"
set "DB_CONNECTION=sqlite"
set "DB_DATABASE=%CD%\database\signum.sqlite"
set "SIGNUM_SUNAT_LOCAL=true"
if not exist database\signum.sqlite type nul > database\signum.sqlite
%PHPWEB% artisan migrate --force || goto error
%PHPWEB% artisan signum:admin || goto error
echo Abre http://127.0.0.1:8183 en tu navegador
%PHPWEB% -S 127.0.0.1:8183 -t public
exit /b
:error
echo Revisa web\README.md
pause
exit /b 1
