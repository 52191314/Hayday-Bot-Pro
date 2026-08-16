#Requires -RunAsAdministrator
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "Hayday-Bot-Pro Build Tools Setup"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   Hayday-Bot-Pro - Build Tools & Dependencies Setup     " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check & Install Visual Studio 2022 Build Tools
Write-Host "[1/5] Checking Visual Studio C++ Build Tools..." -ForegroundColor Yellow
$vswherePath = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$msbuildPath = $null

if (Test-Path $vswherePath) {
    $msbuildPath = & $vswherePath -latest -requires Microsoft.Component.MSBuild -find "MSBuild\**\Bin\MSBuild.exe" | Select-Object -First 1
}

if (-not $msbuildPath) {
    Write-Host "[-] Visual Studio Build Tools not found. Installing VS 2022 Build Tools..." -ForegroundColor Cyan
    Write-Host "    Workload: Desktop development with C++ (MSVC v143, Windows SDK, MSBuild, CMake)" -ForegroundColor Gray
    
    $vsInstaller = "$env:TEMP\vs_BuildTools.exe"
    if (-not (Test-Path $vsInstaller)) {
        Write-Host "    Downloading vs_BuildTools.exe..." -ForegroundColor Gray
        Invoke-WebRequest -Uri "https://aka.ms/vs/17/release/vs_BuildTools.exe" -OutFile $vsInstaller
    }
    
    Write-Host "    Launching installer (UI progress window will show)..." -ForegroundColor Cyan
    $vsArgs = "--passive --wait --norestart --nocache --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
    $process = Start-Process -FilePath $vsInstaller -ArgumentList $vsArgs -Wait -PassThru
    
    if ($process.ExitCode -ne 0 -and $process.ExitCode -ne 3010) {
        Write-Host "[!] VS Installer finished with exit code $($process.ExitCode). Checking if tools were installed..." -ForegroundColor Yellow
    }
} else {
    Write-Host "[OK] Visual Studio Build Tools already installed at: $msbuildPath" -ForegroundColor Green
}

# Re-check vswhere for MSBuild
if (Test-Path $vswherePath) {
    $msbuildPath = & $vswherePath -latest -requires Microsoft.Component.MSBuild -find "MSBuild\**\Bin\MSBuild.exe" | Select-Object -First 1
}

# 2. Check CMake
Write-Host "`n[2/5] Checking CMake..." -ForegroundColor Yellow
$cmakePath = "C:\Program Files\CMake\bin"
if (-not (Test-Path "$cmakePath\cmake.exe")) {
    $cmakeCmd = Get-Command cmake -ErrorAction SilentlyContinue
    if ($cmakeCmd) {
        $cmakePath = Split-Path $cmakeCmd.Source
    } else {
        Write-Host "[-] CMake not found. Installing CMake via winget..." -ForegroundColor Cyan
        winget install --id Kitware.CMake --source winget --accept-package-agreements --accept-source-agreements --exact
    }
}
Write-Host "[OK] CMake is ready at: $cmakePath" -ForegroundColor Green

# 3. Setup vcpkg and Environment Variables
Write-Host "`n[3/5] Configuring Environment Variables and PATH..." -ForegroundColor Yellow
$vcpkgDir = "D:\01_Apps\DevTools\vcpkg"
$vcpkgInstalledDir = "$vcpkgDir\installed\x64-windows"

# Set persistent User environment variables
[System.Environment]::SetEnvironmentVariable("VCPKG_ROOT", $vcpkgDir, "User")
[System.Environment]::SetEnvironmentVariable("HaydayVcpkgRoot", $vcpkgInstalledDir, "User")
$env:VCPKG_ROOT = $vcpkgDir
$env:HaydayVcpkgRoot = $vcpkgInstalledDir

Write-Host "    [OK] Set VCPKG_ROOT = $vcpkgDir" -ForegroundColor Green
Write-Host "    [OK] Set HaydayVcpkgRoot = $vcpkgInstalledDir" -ForegroundColor Green

# Update User PATH
$userPath = [System.Environment]::GetEnvironmentVariable("PATH", "User")
$pathParts = $userPath -split ';' | Where-Object { $_ -ne '' }

$pathsToAdd = @($vcpkgDir, $cmakePath)
if ($msbuildPath) {
    $msbuildBinDir = Split-Path $msbuildPath
    $pathsToAdd += $msbuildBinDir
}

foreach ($p in $pathsToAdd) {
    if ($p -and (Test-Path $p) -and ($pathParts -notcontains $p)) {
        $pathParts += $p
        Write-Host "    [+] Added to PATH: $p" -ForegroundColor Green
    }
}

$newUserPath = ($pathParts | Select-Object -Unique) -join ';'
[System.Environment]::SetEnvironmentVariable("PATH", $newUserPath, "User")
$env:PATH = "$newUserPath;$env:PATH"
Write-Host "[OK] PATH updated successfully." -ForegroundColor Green

# 4. Bootstrap and Configure vcpkg
Write-Host "`n[4/5] Bootstrapping vcpkg & installing dependencies..." -ForegroundColor Yellow
if (-not (Test-Path "$vcpkgDir\vcpkg.exe")) {
    Write-Host "    Bootstrapping vcpkg..." -ForegroundColor Gray
    & "$vcpkgDir\bootstrap-vcpkg.bat" -disableMetrics
}

Write-Host "    Integrating vcpkg with MSBuild / Visual Studio..." -ForegroundColor Gray
& "$vcpkgDir\vcpkg.exe" integrate install

Write-Host "    Installing C++ libraries (glfw3, opencv4, tesseract:x64-windows)..." -ForegroundColor Cyan
Write-Host "    (This may take a few minutes as packages compile)" -ForegroundColor Gray
& "$vcpkgDir\vcpkg.exe" install glfw3:x64-windows opencv4:x64-windows tesseract:x64-windows --triplet x64-windows

# 5. Build Verification
Write-Host "`n[5/5] Verifying C++ Build of premium.exe..." -ForegroundColor Yellow
$solutionPath = "D:\02_Projects\Hayday-Bot-Pro\HD\Premium bot.sln"

if ($msbuildPath -and (Test-Path $solutionPath)) {
    Write-Host "    Building solution: $solutionPath (Release|x64)..." -ForegroundColor Cyan
    & "$msbuildPath" "$solutionPath" /p:Configuration=Release /p:Platform=x64 /maxcpucount
    
    $exePath = "D:\02_Projects\Hayday-Bot-Pro\HD\x64\Release\premium.exe"
    if (Test-Path $exePath) {
        Write-Host ""
        Write-Host "==========================================================" -ForegroundColor Green
        Write-Host "   [SUCCESS] premium.exe built successfully!              " -ForegroundColor Green
        Write-Host "   Path: $exePath" -ForegroundColor Green
        Write-Host "==========================================================" -ForegroundColor Green
    } else {
        Write-Host "[!] Build finished, check output above." -ForegroundColor Yellow
    }
} else {
    Write-Host "[!] MSBuild or solution path not found for test build." -ForegroundColor Yellow
}

Write-Host "`nSetup complete! You can now run quickstart.bat or build in Visual Studio / MSBuild anytime." -ForegroundColor Green
