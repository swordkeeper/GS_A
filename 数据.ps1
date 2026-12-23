param([ValidateSet('更新','续抓','全量复查','进度','生成页面')][string]$Action='进度')
$ErrorActionPreference='Stop'
$config=Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'config.json') | ConvertFrom-Json
$dir=Join-Path $PSScriptRoot $config.数据程序
$python=Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) {throw '请先按数据程序说明安装 Python 环境'}
function Invoke-DataProgram($fileName,[string[]]$options=@()) {
    & $python -X utf8 (Join-Path $dir $fileName) @options
    if ($LASTEXITCODE) {throw "执行中断 $fileName"}
}
switch ($Action) {
    '进度' {Invoke-DataProgram 'status.py'}
    '更新' {Invoke-DataProgram 'login.py'}
    '续抓' {Invoke-DataProgram 'login.py' @('--resume')}
    '全量复查' {Invoke-DataProgram 'login.py' @('--all')}
    '生成页面' {Invoke-DataProgram 'export.py'}
}
