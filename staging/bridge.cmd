@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command "try { Add-Type -LiteralPath '.\bridge.cs' -ReferencedAssemblies System.Web.Extensions.dll -ErrorAction Stop; [BolloBridge]::Run() } catch { exit 1 }"
exit /b %ERRORLEVEL%
