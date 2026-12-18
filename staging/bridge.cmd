@echo off
setlocal
rem Do not let the PowerShell host buffer the MCP input stream until EOF.
set "windir=%SystemRoot%"
cd /d "%~dp0" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -InputFormat None -Command "try { $opts = [System.CodeDom.Compiler.CompilerParameters]::new(); $opts.GenerateInMemory = $true; $opts.ReferencedAssemblies.AddRange([string[]]@('System.dll','System.Web.Extensions.dll')); $compiler = [Microsoft.CSharp.CSharpCodeProvider]::new(); $assembly = $compiler.CompileAssemblyFromFile($opts, [string[]]@([IO.Path]::GetFullPath('bridge.cs'))); if($assembly.Errors.HasErrors) { exit 1 }; $assembly.CompiledAssembly.GetType('BolloBridge').GetMethod('Run').Invoke($null,$null) } catch { exit 1 }"
exit /b %ERRORLEVEL%
