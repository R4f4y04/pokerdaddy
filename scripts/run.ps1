param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$taskRepoRoot = Split-Path -Parent $PSScriptRoot

# Find a standard MSYS2 installation when its toolchain is not already on PATH.
if (-not (Get-Command g++ -ErrorAction SilentlyContinue)) {
    foreach ($taskToolchain in @('C:\msys64\ucrt64\bin', 'C:\msys64\mingw64\bin')) {
        if (Test-Path -LiteralPath (Join-Path $taskToolchain 'g++.exe')) {
            $env:Path = "$taskToolchain;$env:Path"
            break
        }
    }
}
foreach ($taskTool in @('cmake', 'ninja', 'g++')) {
    if (-not (Get-Command $taskTool -ErrorAction SilentlyContinue)) {
        throw "Missing $taskTool. Follow the Windows setup instructions in README.md."
    }
}
$taskBuildDir = Join-Path $taskRepoRoot 'build'
if (-not (Test-Path -LiteralPath (Join-Path $taskBuildDir 'CMakeCache.txt'))) {
    & cmake -S $taskRepoRoot -B $taskBuildDir -G Ninja -DCMAKE_BUILD_TYPE=Release
    if ($LASTEXITCODE -ne 0) { throw 'CMake configuration failed.' }
}
& cmake --build $taskBuildDir --config Release --parallel
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 (Join-Path $taskRepoRoot 'server.py') --port $Port
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python (Join-Path $taskRepoRoot 'server.py') --port $Port
} else {
    throw 'Install Python 3.9 or newer, then run this script again.'
}
if ($LASTEXITCODE -ne 0) { throw 'The local server could not start.' }
