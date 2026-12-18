@echo off
setlocal
rem Leave stdin open for the bridge. PowerShell must not buffer MCP requests until EOF.
set "windir=%SystemRoot%"
cd /d "%~dp0" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -InputFormat None -Command "try { Add-Type -LiteralPath '.\bridge.cs' -ReferencedAssemblies System.Web.Extensions.dll -ErrorAction Stop; [BolloBridge]::Run() } catch { exit 1 }"
exit /b %ERRORLEVEL%
