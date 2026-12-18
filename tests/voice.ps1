$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$voice=New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice('Microsoft Heera')
$voice.Rate=1
$lines=Get-Content -Raw tests/narration.json | ConvertFrom-Json
foreach ($line in $lines) {
    $file=Join-Path (Get-Location) ".local/CoatBank-$($line[0]).wav"
    $voice.SetOutputToWaveFile($file)
    $voice.Speak($line[1])
    $voice.SetOutputToNull()
}
$voice.Dispose()
