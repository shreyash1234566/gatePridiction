param(
    [Parameter(Mandatory = $true)]
    [string] $Image,
    [switch] $Json
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime

function Await-WinRt($operation, [type] $resultType) {
    $method = [System.WindowsRuntimeSystemExtensions].GetMethods() |
        Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
                       $_.GetParameters().Count -eq 1 } |
        Select-Object -First 1
    if ($null -eq $method) { throw 'WinRT AsTask method unavailable' }
    $task = $method.MakeGenericMethod($resultType).Invoke($null, @($operation))
    $task.GetAwaiter().GetResult()
}

$storageFileType = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$streamType = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$decoderType = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime]
$bitmapType = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType = WindowsRuntime]
$ocrEngineType = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$ocrResultType = [Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType = WindowsRuntime]

$resolved = (Resolve-Path -LiteralPath $Image).Path
$file = Await-WinRt ($storageFileType::GetFileFromPathAsync($resolved)) $storageFileType
$stream = Await-WinRt ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) $streamType
try {
    $decoder = Await-WinRt ($decoderType::CreateAsync($stream)) $decoderType
    $bitmap = Await-WinRt ($decoder.GetSoftwareBitmapAsync()) $bitmapType
    try {
        $engine = $ocrEngineType::TryCreateFromUserProfileLanguages()
        if ($null -eq $engine) { throw 'Windows OCR language pack unavailable' }
        $result = Await-WinRt ($engine.RecognizeAsync($bitmap)) $ocrResultType
        if ($Json) {
            @($result.Lines | ForEach-Object {
                $firstWord = $_.Words | Select-Object -First 1
                $rect = $firstWord.BoundingRect
                @{ text = $_.Text; x = $rect.X; y = $rect.Y;
                   width = $rect.Width; height = $rect.Height }
            }) | ConvertTo-Json -Depth 4 -Compress
        } else {
            foreach ($line in $result.Lines) { $line.Text }
        }
    } finally {
        $bitmap.Dispose()
    }
} finally {
    $stream.Dispose()
}
