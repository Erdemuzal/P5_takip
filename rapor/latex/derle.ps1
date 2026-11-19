# derle.ps1 - Teknik raporu derler
#
# Adımlar:
#   1) latex_tablolari.py ile sayısal tabloları, değerleri ve şekilleri üret
#   2) pdflatex -> bibtex -> pdflatex -> pdflatex
#   3) PDF'i rapor/teknik_rapor.pdf olarak kopyala
#   4) Kalan [BURAYI KENDİ CÜMLELERİNLE YAZ] ve [DOĞRULA] işaretlerini,
#      tanımsız değerleri, kaynakları ve çapraz başvuruları raporla
#
# Kullanım (proje klasöründen veya bu klasörden):
#   powershell -ExecutionPolicy Bypass -File rapor\latex\derle.ps1
#   powershell -ExecutionPolicy Bypass -File rapor\latex\derle.ps1 -TablolariAtla

param([switch]$TablolariAtla)

$ErrorActionPreference = "Stop"
$latexKlasoru = $PSScriptRoot
$projeKlasoru = (Resolve-Path (Join-Path $latexKlasoru "..\..")).Path

# MiKTeX PATH'te değilse kullanıcı kurulumunu ekle
if (-not (Get-Command pdflatex -ErrorAction SilentlyContinue)) {
    $miktex = Join-Path $env:LOCALAPPDATA "Programs\MiKTeX\miktex\bin\x64"
    if (Test-Path (Join-Path $miktex "pdflatex.exe")) { $env:Path = "$miktex;$env:Path" }
    else { throw "pdflatex bulunamadı. MiKTeX kurulu mu?" }
}

# 1) Tablolar, değerler, şekiller
if (-not $TablolariAtla) {
    Write-Host "== latex_tablolari.py"
    Push-Location $projeKlasoru
    try {
        & (Join-Path $projeKlasoru "venv\Scripts\python.exe") latex_tablolari.py
        if ($LASTEXITCODE -ne 0) { throw "latex_tablolari.py başarısız oldu" }
    } finally { Pop-Location }
}

# 2) Derleme
Push-Location $latexKlasoru
try {
    function Calistir($komut, $argumanlar) {
        & $komut @argumanlar | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "UYARI: $komut çıkış kodu $LASTEXITCODE (ayrıntı: ana.log / ana.blg)"
        }
    }
    Write-Host "== pdflatex (1)"; Calistir pdflatex @("-interaction=nonstopmode", "-halt-on-error", "ana.tex")
    Write-Host "== bibtex";        Calistir bibtex @("ana")
    Write-Host "== pdflatex (2)"; Calistir pdflatex @("-interaction=nonstopmode", "-halt-on-error", "ana.tex")
    Write-Host "== pdflatex (3)"; Calistir pdflatex @("-interaction=nonstopmode", "-halt-on-error", "ana.tex")

    if (-not (Test-Path "ana.pdf")) { throw "ana.pdf üretilemedi; ana.log dosyasına bakın." }

    # 3) PDF'i kopyala
    $hedef = Join-Path $projeKlasoru "rapor\teknik_rapor.pdf"
    Copy-Item "ana.pdf" $hedef -Force
    Write-Host "PDF: $hedef"

    # 4) Özet
    $log = Get-Content "ana.log" -Encoding UTF8 -Raw
    $sayfa = [regex]::Match($log, "Output written on ana\.pdf \((\d+) page").Groups[1].Value
    Write-Host "Sayfa sayısı: $sayfa"
    foreach ($satir in ($log -split "`n" | Where-Object { $_ -like "@@ *" })) { Write-Host $satir.Trim() }
    $tanimsizRef = ([regex]::Matches($log, "Reference .* undefined")).Count
    $tanimsizCite = ([regex]::Matches($log, "Citation .* undefined")).Count
    $tasma = ([regex]::Matches($log, "Overfull \\hbox")).Count
    Write-Host "Tanımsız başvuru: $tanimsizRef, tanımsız kaynak: $tanimsizCite, Overfull hbox: $tasma"
} finally { Pop-Location }
