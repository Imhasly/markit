param([string]$OutputPath = (Join-Path $PSScriptRoot 'build\Draftmark.exe'))
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$src = Join-Path $PSScriptRoot 'src'
$files = (Get-ChildItem -LiteralPath $src -Filter '*.cs').FullName
$output = [IO.Path]::GetFullPath($OutputPath)
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($output)) | Out-Null
& $compiler /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/out:$output" "/win32manifest:$src\app.manifest" "/win32icon:$src\Draftmark.ico" /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.Web.dll /r:System.Web.Extensions.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll $files
if ($LASTEXITCODE -ne 0) { throw 'MarkIt publisher build failed.' }
Get-Item -LiteralPath $output | Select-Object FullName,Length
