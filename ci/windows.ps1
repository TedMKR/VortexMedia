$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'Use an isolated GitHub runner' }
$installer = (Resolve-Path dist/VortexMedia-Setup-x64.exe).Path
$expected = ((Get-Content dist/SHA256SUMS) -split ' ')[0]
if ((Get-FileHash $installer).Hash -ne $expected) { throw 'Installer SHA256 mismatch' }

$root = Join-Path $env:LOCALAPPDATA 'Programs\VortexMedia'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\VortexMedia'
$links = @(
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'VortexMedia.lnk')
    (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'VortexMedia.lnk')
)
if ((Test-Path $root) -or (Test-Path $key)) { throw 'Existing installation' }
$clip = Join-Path $env:RUNNER_TEMP 'Sample video.mp4'
ffmpeg -loglevel error -y -f lavfi -i testsrc2=size=640x360:rate=30 -f lavfi -i sine -t 4 -c:v libx264 -c:a aac $clip
if ($LASTEXITCODE) { throw 'Fixture generation failed' }

foreach ($pass in 1..2) {
    $proc = Start-Process $installer -ArgumentList '/S' -Wait -PassThru
    if ($proc.ExitCode) { throw "Install pass $pass failed" }
    if ((Get-ItemProperty $key).DisplayName -ne 'VortexMedia') { throw 'Missing registration' }
    foreach ($link in $links) {
        if (!(Test-Path $link)) { throw "Missing shortcut $link" }
        $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
        if ($shortcut.TargetPath -ne "$root\pythonw.exe" -or $shortcut.Arguments.Trim('"') -ne "$root\player.py") {
            throw "Incorrect shortcut $link"
        }
    }
    & "$root\python.exe" -B ci/smoke.py $clip $root
    if ($LASTEXITCODE) { throw "Playback failed after install pass $pass" }
}

$proc = Start-Process "$root\Uninstall.exe" -ArgumentList '/S' -Wait -PassThru
if ($proc.ExitCode) { throw 'Uninstall failed' }
foreach ($item in ($links + @($key, "$root\player.py", "$root\pythonw.exe", "$root\Uninstall.exe"))) {
    if (Test-Path $item) { throw "Left behind $item" }
}
