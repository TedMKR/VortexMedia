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
$clip = Join-Path $env:RUNNER_TEMP 'Видео с пробелами (01).mp4'
ffmpeg -loglevel error -y -f lavfi -i testsrc2=size=640x360:rate=30 -f lavfi -i sine -t 4 -c:v libx264 -c:a aac $clip
if ($LASTEXITCODE) { throw 'Fixture generation failed' }

python ci/explorer.py snapshot "$root" "$clip"
if ($LASTEXITCODE) { throw 'Failed to snapshot file associations' }

python ci/language_dialog.py $installer
if ($LASTEXITCODE -or (Test-Path $key)) { throw 'Installer language picker failed' }

foreach ($language in 'ru', 'en', 'zh_CN') {
    $proc = Start-Process $installer -ArgumentList '/S', "/LANG=$language" -Wait -PassThru
    if ($proc.ExitCode) { throw "Install $language failed" }
    if ((Get-ItemProperty $key).DisplayName -ne 'VortexMedia') { throw 'Missing registration' }
    foreach ($link in $links) {
        if (!(Test-Path $link)) { throw "Missing shortcut $link" }
        $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
        if ($shortcut.TargetPath -ne "$root\VortexMedia.exe" -or $shortcut.Arguments) {
            throw "Incorrect shortcut $link"
        }
    }
    if ($language -eq 'ru') {
        $oldPath = $env:PATH
        try {
            $env:PATH = "$oldPath;$root"
            if (!(Test-Path "$root/fpcalc.exe")) { throw 'Missing Chromaprint' }
            python -m unittest -v tests.gui.test_player.Playback.test_automatic_opening_and_rewind
            if ($LASTEXITCODE) { throw 'Automatic opening skip failed' }
        } finally {
            $env:PATH = $oldPath
        }
    }
    python ci/explorer.py installed "$root" "$clip" $language
    if ($LASTEXITCODE) { throw "Explorer registration failed after install $language" }
    & "$root\python.exe" -B ci/smoke.py $clip $root $language
    if ($LASTEXITCODE) { throw "Playback failed after install $language" }
}

$proc = Start-Process "$root\Uninstall.exe" -ArgumentList '/S' -Wait -PassThru
if ($proc.ExitCode) { throw 'Uninstall failed' }
foreach ($item in ($links + @($key, "$root\VortexMedia.exe", "$root\VortexVideo.ico", "$root\player.py", "$root\pythonw.exe", "$root\Uninstall.exe"))) {
    if (Test-Path $item) { throw "Left behind $item" }
}
python ci/explorer.py removed "$root" "$clip"
if ($LASTEXITCODE) { throw 'File associations not cleaned up' }
