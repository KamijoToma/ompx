#requires -Version 7.5
param([ValidateSet('nightly','stable')] [string]$Channel = 'nightly')
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') { throw 'Requires Windows x64' }
$bin = if ($env:OMPX_INSTALL_DIR) { $env:OMPX_INSTALL_DIR } else { Join-Path $HOME '.local\bin' }
$null = New-Item -ItemType Directory -Force -Path $bin
$dest = Join-Path $bin 'ompx.exe'
if ((Test-Path $dest -PathType Container) -or (Get-Item -LiteralPath $dest -Force -ErrorAction SilentlyContinue).LinkType) { throw 'Unsafe destination' }
$tmp = New-Item -ItemType Directory -Path (Join-Path $bin ([guid]::NewGuid().ToString()))
$base = 'https://github.com/KamijoToma/ompx/releases/download'
$key = @'
-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEArfjDD7aItNw19V6QsYbh
PN2RFurRAQzFtFxuzBp8TQfwfVwyltGa1So6aKLqQMYyFW0kroMytNKzzRpEiY2J
iUszjqPR4c/qAhL45sN8yt+9tZP8y+kDyQWuk9o8u5rcMrOJAJImjypnulYpZvtb
uf5GWYfljGZ7VmeSTSZ2I2N/5mr+TnKhrojP64wSH+6oK8inm/3xMPTYTgiTCvef
ImHwcgrFkdJFIg9BO1JzEKFxgtf3wspKp8m0fdqourg7ZruAwqRL2smguWE4JZRZ
Z+rTW6hBL6bZH3l6SASkAtBNMifBVdrTbqhEMT+JQY+AbtjKb7afHLG/QI+JCoWP
EsCO5PV6GRqDBI740AbmzqO9qu4fZM4WgtjoVvlYUzBYuRq15ucOYejYGWhRTFGx
moj8KgMvN/U0icc0SdfyOWzVDMSce3bfpmlHY6KpppIcJ7uywPCLQn5IXRDaaJYa
aVZKFhuKr5Rh3ddvpLChnnp2pK1lIQamKh6mpVN6Ca7fAgMBAAE=
-----END PUBLIC KEY-----
'@
$rsa = [Security.Cryptography.RSA]::Create()
try {
    $rsa.ImportFromPem($key)
    $index = Join-Path $tmp.FullName 'index.json'
    $sig = Join-Path $tmp.FullName 'index.sig'
    $Channel = $Channel.ToLowerInvariant()
    try { Invoke-WebRequest "$base/channel-$Channel/index.json" -OutFile $index }
    catch {
        if ($Channel -eq 'stable' -and $_.Exception.Response.StatusCode -eq 404) { throw 'OMPX Stable is unavailable. Try -Channel nightly.' }
        throw
    }
    Invoke-WebRequest "$base/channel-$Channel/index.sig" -OutFile $sig
    $bytes = [IO.File]::ReadAllBytes($index)
    if (!$rsa.VerifyData($bytes, [IO.File]::ReadAllBytes($sig), [Security.Cryptography.HashAlgorithmName]::SHA256, [Security.Cryptography.RSASignaturePadding]::Pkcs1)) { throw 'Signature mismatch' }
    $data = [Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Json
    $asset = $data.assets.'win32-x64'
    $version = $data.version
    if ($data.product -ne 'ompx' -or $data.channel -ne $Channel -or $version -notmatch '^[0-9]{4}\.[1-9][0-9]{2,3}\.[1-9][0-9]*$' -or $asset.file -ne 'ompx-windows-x64.exe') { throw 'Invalid Windows release' }
    $exe = Join-Path $tmp.FullName 'ompx.exe'
    Invoke-WebRequest "$base/v$version/ompx-windows-x64.exe" -OutFile $exe
    if ((Get-FileHash -Algorithm SHA256 $exe).Hash -ne $asset.sha256) { throw 'SHA-256 mismatch' }
    if ((& $exe --version) -ne "ompx/$version" -or $LASTEXITCODE -ne 0) { throw 'Unexpected executable version' }
    $marker = Join-Path $tmp.FullName 'ompx.exe.channel'
    [IO.File]::WriteAllText($marker, $Channel)
    [IO.File]::Move($exe, $dest, $true)
    [IO.File]::Move($marker, "$dest.channel", $true)
    Write-Output "Installed OMPX $version at $dest"
} finally {
    $rsa.Dispose()
    Remove-Item -Recurse -Force -LiteralPath $tmp.FullName
}
