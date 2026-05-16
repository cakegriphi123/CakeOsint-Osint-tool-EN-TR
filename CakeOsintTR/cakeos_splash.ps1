param(
    [switch]$WaitForKey
)

$esc = [char]27
$frames = @(
@'
      +----------+
     /          /|
    /          / |
   +----------+  |
   |          |  |
   |          |  +
   |          | /
   |          |/
   +----------+
'@,
@'
        +--------+
      //        /|
    //        // |
   +--------+    |
   |        |    +
   |        |  //
   |        |//
   +--------+
'@,
@'
        .--------.
      .'        .'|
    .'        .'  |
   .--------.'    |
   |        |     |
   |        |     '
   |        |   .'
   '--------'.'
'@,
@'
        +------+
       /|     /|
      / |    / |
     +------+  |
     |  +---|--+
     | /    | /
     |/     |/
     +------+
'@
)

$logo = @'
   ______      __        ____        _____       __
  / ____/___ _/ /_____  / __ \____  / ___/____  / /_
 / /   / __ `/ //_/ _ \/ / / / __ \ \__ \/ __ \/ __/
/ /___/ /_/ / ,< /  __/ /_/ / /_/ /___/ / /_/ / /_
\____/\__,_/_/|_|\___/\____/\____//____/\____/\__/
'@

$palette = @(
    "38;2;255;93;77",
    "38;2;255;184;28",
    "38;2;34;211;238",
    "38;2;168;85;247",
    "38;2;236;72;153"
)

function Write-Rainbow {
    param(
        [string]$Text,
        [int]$Shift
    )

    $index = 0
    foreach ($char in $Text.ToCharArray()) {
        if ($char -eq "`n") {
            Write-Host ""
            $index = 0
            continue
        }
        $color = $palette[($index + $Shift) % $palette.Count]
        Write-Host -NoNewline "$esc[$color`m$char$esc[0m"
        $index++
    }
}

function Set-CakeCursor {
    param([bool]$Visible)
    try {
        [Console]::CursorVisible = $Visible
    }
    catch {
    }
}

try {
    Set-CakeCursor $false
    $tick = 0
    Write-Host -NoNewline "$esc[2J$esc[H"
    do {
        Write-Host -NoNewline "$esc[H"
        Write-Rainbow $logo $tick
        Write-Host ""
        Write-Rainbow $frames[$tick % $frames.Count] ($tick + 2)
        Write-Host ""
        Write-Host "$esc[38;2;255;184;28mCakeOsint$esc[0m $esc[38;2;255;255;255mclient hazirlaniyor...$esc[0m"
        if ($WaitForKey) {
            Write-Host "$esc[38;2;34;211;238mDevam etmek icin herhangi bir tusa bas.$esc[0m"
        }
        Write-Host -NoNewline "$esc[J"
        Start-Sleep -Milliseconds 48
        $tick++
    } while ($WaitForKey -and -not [Console]::KeyAvailable)

    if ($WaitForKey -and [Console]::KeyAvailable) {
        [void][Console]::ReadKey($true)
    }
}
finally {
    Set-CakeCursor $true
    Write-Host "$esc[0m"
    Write-Host -NoNewline "$esc[2J$esc[H"
}
