# Medialicious on a Windows 11 PC (beta).
# Paste into PowerShell:   irm @@BASE_URL@@/windows.ps1 | iex
#
# What it does: turns on WSL (Linux inside Windows, made by Microsoft), adds a separate Linux named "Medialicious", and runs
# the normal installer inside it. Your Windows files are not connected to that Linux, and your own programs are not touched.
# To remove everything again:   $env:MEDIA_ACTION='remove'; irm @@BASE_URL@@/windows.ps1 | iex
& {
  $ErrorActionPreference = 'Stop'
  $ProgressPreference = 'SilentlyContinue'
  $base = if ($env:MS_BASE_URL) { $env:MS_BASE_URL } else { '@@BASE_URL@@' }
  $name = 'Medialicious'
  $image = 'Ubuntu-24.04'
  $env:WSL_UTF8 = '1'                      # readable output from wsl.exe
  $rule = 'Medialicious'
  $vmId = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'   # the id Windows gives to WSL in its firewall

  function Say($t) { Write-Host $t }
  function Step($t) { Write-Host ''; Write-Host "==> $t" -ForegroundColor Cyan }
  function Ok($t) { Write-Host "  ok  $t" -ForegroundColor Green }
  function Note($t) { Write-Host "  !!  $t" -ForegroundColor Yellow }
  function Stop-Here($t) { throw "MEDIA:$t" }
  function Ask-YN($q, $def) {
    while ($true) {
      $a = Read-Host "$q"
      if (-not $a -and $def) { $a = $def }
      if ($a -match '^(y|yes)$') { return $true }
      if ($a -match '^(n|no)$') { return $false }
      Say '  Please type y or n.'
    }
  }
  # runs a Windows program without PowerShell turning its messages into errors; the exit code is in $LASTEXITCODE
  function Run([scriptblock]$c) { $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'; try { & $c 2>&1 | ForEach-Object { "$_" } } finally { $ErrorActionPreference = $old } }
  function Distros { @(Run { wsl.exe --list --quiet } | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }
  # without asking wsl.exe itself: when WSL is missing, Windows' own wsl.exe waits for a key press
  function Have-Wsl {
    (Test-Path "$env:ProgramFiles\WSL\wsl.exe") -and (Get-CimInstance Win32_OptionalFeature -Filter "Name='VirtualMachinePlatform'").InstallState -eq 1
  }

  function Test-Computer {
    Step 'Checking this PC'
    $build = [int](Get-CimInstance Win32_OperatingSystem).BuildNumber
    if ($build -lt 22621) { Stop-Here 'This needs Windows 11, version 22H2 or newer. Run Windows Update first. (Windows 10 is not supported.)' }
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { Stop-Here 'This needs a PC with an Intel or AMD processor.' }
    $cs = Get-CimInstance Win32_ComputerSystem
    if (-not $cs.HypervisorPresent -and -not (Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled) {
      Stop-Here ("Virtualization is turned off in this PC's BIOS, and Linux inside Windows needs it.`n" +
        "  How to turn it on: https://support.microsoft.com/windows/enable-virtualization-on-windows-c5578302-6e43-4b4b-a449-8ced115f58e1`n  Then run this command again.")
    }
    $gb = [math]::Round($cs.TotalPhysicalMemory / 1GB)
    if ($gb -lt 8) { Stop-Here "This PC has $gb GB of memory. At least 8 GB is needed, 16 GB is better." }
    Ok "Windows 11, $gb GB of memory, virtualization is on"
  }

  function Install-Wsl {
    Step 'Linux inside Windows (WSL)'
    if (Have-Wsl) {
      $null = Run { wsl.exe --update }
      Ok 'already there'
      return
    }
    Say '  Turning it on. This can take a few minutes ...'
    wsl.exe --install --no-distribution        # not through a pipe: then it draws its own progress bar
    # Windows only finishes this after a restart
    $set = if ($env:MS_BASE_URL) { "`$env:MS_BASE_URL='$base';" } else { '' }
    $again = "powershell -NoProfile -Ep Bypass -NoExit -C `"$set irm $base/windows.ps1|iex`""     # Windows allows 260 characters here
    New-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce' -Name $name -Value $again -PropertyType String -Force | Out-Null
    Say ''
    Note 'Windows has to restart once. Save your work first.'
    Say '  After you sign in again, the setup goes on by itself (click Yes when Windows asks for permission).'
    Say '  If it does not, just paste the same command again.'
    if (Ask-YN '  Restart now? (y/n)' '') { Say '  Restarting ...'; Restart-Computer -Force; Start-Sleep 120 }
    Stop-Here 'Restart Windows when it suits you. The setup goes on after that.'
  }

  function Rec($t) { Write-Host '  Recommended: ' -ForegroundColor Green -NoNewline; Write-Host $t }
  function Read-WslConfig { $f = Join-Path $env:USERPROFILE '.wslconfig'; if (Test-Path $f) { "$(Get-Content $f -Raw)" } else { '' } }

  function Get-Answers {
    Step 'A few questions'
    Say '  Every question comes with a recommendation. Not sure? Follow it.'
    Say '  To change an answer later, run the same command again.'
    Say ''
    Say '  Who should be able to open the media server?'
    Say '     - Every device in your home (TVs, phones, laptops): needed to watch on anything but this PC. Everyone on your'
    Say '       network then sees the sign-in pages. Fine at home.'
    Say '     - Only this PC: safest. Nothing is opened to the network.'
    Rec "n on a PC that stays at home, y on a laptop you also use on other people's Wi-Fi."
    $script:localOnly = Ask-YN '  Only this PC? (y = only this one, n = every device in your home)' ''
    $script:awake = $false; $script:trust = @()
    if (-not $script:localOnly) {
      foreach ($n in @(Get-NetConnectionProfile | Where-Object { $_.NetworkCategory -eq 'Public' -and $_.IPv4Connectivity -eq 'Internet' })) {
        Say ''
        Say "  Windows treats your network `"$($n.Name)`" as public, so other devices can't reach this PC."
        Say '  Marking it as private lets them reach the media server, and also things you share yourself, like folders or printers.'
        Rec 'y if this is your own home network, n anywhere else.'
        if (Ask-YN '  Is this your own home network? (y/n)' '') { $script:trust += $n }
      }
      Say ''
      Say '  Other devices can only watch while this PC is on. Windows normally goes to sleep when nobody uses it.'
      Say '     Staying awake uses more electricity: a gaming PC doing nothing takes roughly as much as a few light bulbs.'
      Rec 'y if you watch on a TV or phone. n if you prefer to wake the PC yourself first.'
      $script:awake = Ask-YN '  Keep this PC awake while it is plugged in? The screen still turns off. (y/n) [y]' 'y'
    }
    Say ''
    Say '  The media server can start by itself each time you sign in to Windows. Otherwise you start it from the Start menu.'
    Rec 'y.'
    $script:auto = Ask-YN '  Start it by itself? (y/n) [y]' 'y'

    $script:memory = 0
    $total = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
    if ((Read-WslConfig) -notmatch '(?im)^\s*memory\s*=') {
      $best = [math]::Max(4, [math]::Min(8, [math]::Floor($total * 0.4)))
      Say ''
      Say "  How much of this PC's memory may the media server use at most? You have $total GB."
      Say '     Games and other programs share the rest.'
      Say '     If you use other Linux systems in WSL, this limit is for all of them together.'
      Rec "$best GB. Less than 4 is too little."
      while ($true) {
        $a = (Read-Host "  Memory in GB [$best]") -replace '(?i)\s*gb?$', ''
        if (-not $a) { $a = "$best" }
        if ($a -match '^\d{1,3}$' -and [int]$a -ge 4 -and [int]$a -le [math]::Max(4, $total - 2)) { $script:memory = [int]$a; break }
        Say "  Please type a number from 4 to $([math]::Max(4, $total - 2))."
      }
    }

    $script:drive = ''
    if ($name -notin (Distros)) {
      $drives = @(Get-Volume | Where-Object { $_.DriveLetter -and $_.DriveType -eq 'Fixed' -and $_.FileSystem -eq 'NTFS' -and $_.SizeRemaining -gt 40GB } | Sort-Object SizeRemaining -Descending)
      if (-not $drives) { Stop-Here 'No drive has 40 GB free. Make some room first, then run this again.' }
      $script:drive = "$($drives[0].DriveLetter)"
      Say ''
      Say '  Which drive should it use, with all movies and shows? Count on 5 to 15 GB for a movie. Moving it later is hard.'
      foreach ($d in $drives) { Say ('       {0}:  {1} GB free  {2}' -f $d.DriveLetter, [math]::Round($d.SizeRemaining / 1GB), $d.FileSystemLabel) }
      Rec "$($script:drive):, it has the most room. Don't choose a USB drive that you unplug."
      while ($true) {
        $a = (Read-Host "  Drive letter [$($script:drive)]").Trim().TrimEnd(':', '\').ToUpper()
        if (-not $a) { break }
        if ($a -in @($drives | ForEach-Object { "$($_.DriveLetter)" })) { $script:drive = $a; break }
        Say '  Please type one of the letters above.'
      }
    }

    $yn = { param($v) if ($v) { 'yes' } else { 'no' } }
    Step 'Your choices'
    Say "  Who can open it:       $(if ($script:localOnly) { 'only this PC' } else { 'every device in your home' })"
    foreach ($n in $script:trust) { Say "  Mark as home network:  $($n.Name)" }
    if (-not $script:localOnly) { Say "  Keep this PC awake:    $(& $yn $script:awake)" }
    Say "  Start by itself:       $(& $yn $script:auto)"
    if ($script:memory) { Say "  Memory at most:        $($script:memory) GB" }
    if ($script:drive) { Say "  Stored in:             $($script:drive):\Medialicious" }
    Say ''
    Say '  The media server itself asks a few more questions after this, about VPN, updates and so on.'
    if (-not (Ask-YN '  Go on with these choices? (y/n) [y]' 'y')) { Stop-Here 'Stopped. Run the same command again to answer differently.' }
  }

  # One setting in WSL's own settings file, which counts for all Linux systems in WSL. An existing file is kept as a copy.
  function Set-WslConfig($key, $value) {
    $f = Join-Path $env:USERPROFILE '.wslconfig'
    $text = Read-WslConfig
    if ($text -match "(?im)^\s*$key\s*=\s*$value\s*$") { return $false }
    if ($text) { Copy-Item $f "$f.bak-$(Get-Date -Format yyyyMMdd-HHmmss)" -Force }
    $text = [regex]::Replace($text, "(?im)^[ \t]*$key[ \t]*=[^\n]*(\n|$)", '')
    if ($text -match '(?im)^\s*\[wsl2\]') { $text = [regex]::Replace($text, '(?im)^[ \t]*\[wsl2\][^\n]*(\n|$)', "[wsl2]`r`n$key=$value`r`n") }
    else { $text = "[wsl2]`r`n$key=$value`r`n" + $text }
    [IO.File]::WriteAllText($f, $text)
    return $true
  }

  function Set-Windows {
    $changed = $false
    if ($script:memory) { $changed = Set-WslConfig 'memory' "$($script:memory)GB" }
    # "mirrored" lets other devices reach the server at this PC's own address
    if (-not $script:localOnly) { $changed = (Set-WslConfig 'networkingMode' 'mirrored') -or $changed }
    if ($changed) {
      if (@(Distros).Count) { Note 'WSL restarts now to use the new settings (this also closes other Linux windows)' }
      $null = Run { wsl.exe --shutdown }
    }
    if ($script:localOnly) {
      Get-NetFirewallHyperVRule -Name "$rule-*" -ErrorAction SilentlyContinue | Remove-NetFirewallHyperVRule
      Ok 'nothing is opened to your network'
      return
    }
    # only the pages people use; everything else stays closed. Only on networks marked as private (home), never on public Wi-Fi
    foreach ($p in 8096, 5055, 3003) {
      if (-not (Get-NetFirewallHyperVRule -Name "$rule-$p" -ErrorAction SilentlyContinue)) {
        New-NetFirewallHyperVRule -Name "$rule-$p" -DisplayName "Medialicious $p" -Direction Inbound -VMCreatorId $vmId -Protocol TCP -LocalPorts $p -Profiles Private -Action Allow -ErrorAction Stop | Out-Null
      }
    }
    foreach ($n in $script:trust) { Set-NetConnectionProfile -InterfaceIndex $n.InterfaceIndex -NetworkCategory Private -ErrorAction Stop; Ok "`"$($n.Name)`" is marked as a home (private) network" }
    Ok 'devices on your home network can open Jellyfin, the requests page and the start page'
    if ($script:awake) { $null = Run { powercfg.exe /change standby-timeout-ac 0 }; Ok 'this PC stays awake while plugged in' }
  }

  # Downloads Ubuntu from the address in Microsoft's own list and checks it. WSL can do this itself, but it hangs forever when
  # a download stalls; curl notices and tries again. Returns nothing when it did not work, then WSL gets to try.
  function Get-Image {
    Say '  Downloading Ubuntu (about 400 MB) ...'
    try {
      $list = Invoke-RestMethod 'https://raw.githubusercontent.com/microsoft/WSL/master/distributions/DistributionInfo.json' -TimeoutSec 30
      if ($list -is [string]) { $list = $list | ConvertFrom-Json }
      $src = ($list.ModernDistributions.Ubuntu | Where-Object { $_.Name -eq $image } | Select-Object -First 1).Amd64Url
      if ("$($src.Url)" -notmatch '^https://') { return }
      $f = Join-Path $env:TEMP 'medialicious-ubuntu.wsl'
      foreach ($try in 1..6) {
        curl.exe --location --fail --progress-bar --continue-at - --connect-timeout 20 --speed-limit 20000 --speed-time 20 --output $f $src.Url
        if ($LASTEXITCODE -eq 0) { break }
        Say '  The download stopped. Trying again ...'; Start-Sleep 3
      }
      if ((Get-FileHash $f -Algorithm SHA256).Hash -eq ("$($src.Sha256)" -replace '^0x', '')) { return $f }
      Remove-Item $f -Force
    } catch { }
  }

  function Install-Linux {
    Step 'A separate Linux for the media server'
    if ($name -in (Distros)) { Ok 'already there' }
    else {
      $dir = "$($script:drive):\Medialicious"
      # its disk grows as needed, up to what the drive has now minus 20 GB, so Windows never runs out because of it
      $size = "$([math]::Floor((Get-Volume -DriveLetter $script:drive).SizeRemaining / 1GB) - 20)GB"
      $lx = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss'      # skip WSL's own welcome window
      if (-not (Test-Path $lx)) { New-Item $lx -Force | Out-Null }
      Set-ItemProperty $lx -Name OOBEComplete -Value 1 -Type DWord
      $file = Get-Image
      if ($file) { wsl.exe --install --from-file $file --name $name --location $dir --no-launch --vhd-size $size; Remove-Item $file -Force -ErrorAction SilentlyContinue }
      else { wsl.exe --install --distribution $image --name $name --location $dir --no-launch --vhd-size $size }
      if ($name -notin (Distros)) { Stop-Here 'Windows could not add the Linux system. Restart the PC and run this command again.' }
      Ok "made in $dir"
    }
    # it runs services, and it must not see the Windows drives or start Windows programs
    $conf = '[boot]\nsystemd=true\n[automount]\nenabled=false\nmountFsTab=false\n[interop]\nenabled=false\nappendWindowsPath=false\n[user]\ndefault=root\n[time]\nuseWindowsTimezone=false\n'
    $null = Run { wsl.exe -d $name -u root -- sh -c "printf '$conf' | cmp -s - /etc/wsl.conf" }
    if ($LASTEXITCODE) {
      $null = Run { wsl.exe -d $name -u root -- sh -c "printf '$conf' > /etc/wsl.conf" }
      if ($LASTEXITCODE) { Stop-Here 'The Linux system does not start. Restart the PC and run this command again.' }
      $null = Run { wsl.exe --terminate $name }        # it reads that file when it starts
    }
    $null = Run { wsl.exe -d $name -u root -- sh -c 'for i in $(seq 60); do systemctl is-system-running 2>/dev/null | grep -q -e running -e degraded && exit 0; sleep 1; done; exit 1' }
    $seen = Run { wsl.exe -d $name -u root -- sh -c 'ls -d /mnt/c/Windows 2>/dev/null' }
    if ($seen) { Stop-Here 'Your Windows files are still connected to the Linux system. Nothing more was installed.' }
    Ok 'your Windows files are not connected to it'
  }

  # Linux in WSL stops by itself when nothing uses it, so a hidden task keeps it on from the moment you sign in
  function Set-Autostart {
    $cmd = "-NoProfile -WindowStyle Hidden -Command `"wsl.exe -d $name -u root -- sleep infinity`""
    $act = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument "--headless powershell.exe $cmd"
    $me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
    $task = @{ Action = $act; Settings = $set; Principal = (New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive); Description = 'Keeps the Medialicious media server running' }
    if ($script:auto) { $task.Trigger = New-ScheduledTaskTrigger -AtLogOn -User $me }
    Register-ScheduledTask -TaskName $name -InputObject (New-ScheduledTask @task) -Force -ErrorAction Stop | Out-Null
    Start-ScheduledTask -TaskName $name -ErrorAction Stop
    Ok $(if ($script:auto) { 'starts by itself when you sign in to Windows' } else { 'starts when you choose "Start Medialicious" in the Start menu' })
  }

  function Install-Media {
    $lo = if ($script:localOnly) { 'y' } else { 'n' }
    Step 'The media server itself (15 to 30 minutes)'
    $yes = if ($env:MEDIA_YES) { '--yes' } else { '' }      # for tests: take every default
    wsl.exe -d $name -u root --cd / -- env MS_BASE_URL=$base MS_LOCAL_ONLY=$lo MS_USE_TS=n MS_MEDIA_DIR=/srv/media/data bash -c "curl -fsSL $base/install.sh -o /root/install.sh && bash /root/install.sh $yes"
    if ($LASTEXITCODE) { Stop-Here 'The installer stopped before the end (see the message above). Running this command again is safe and goes on where it stopped.' }
  }

  $menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'Medialicious'
  function Add-Shortcuts {
    $url = "[InternetShortcut]`r`nURL=http://localhost:3003/`r`n"
    [IO.File]::WriteAllText((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Medialicious.url'), $url)
    New-Item -ItemType Directory -Force $menu | Out-Null
    [IO.File]::WriteAllText((Join-Path $menu 'Medialicious.url'), $url)
    $sh = New-Object -ComObject WScript.Shell
    foreach ($x in @(@('Start Medialicious', "/c schtasks /run /tn $name"), @('Stop Medialicious', "/c schtasks /end /tn $name & wsl --terminate $name"))) {
      $l = $sh.CreateShortcut((Join-Path $menu "$($x[0]).lnk")); $l.TargetPath = "$env:SystemRoot\System32\cmd.exe"; $l.Arguments = $x[1]; $l.WindowStyle = 7; $l.Save()
    }
    Step 'Good to know'
    Say '  - The "Medialicious" shortcut on your desktop opens your server.'
    Say '  - Your movies are in this folder (paste it into the Explorer address bar):'
    Say "      \\wsl.localhost\$name\srv\media\data"
    Say '  - The server runs while this PC is on and you are signed in to Windows.'
    Say '  - Need all memory for a game? Start menu: Stop Medialicious. Start Medialicious turns it on again.'
    Say '  - Remove it: see https://github.com/Crispylicous/Medialicious/blob/main/docs/windows.md'
    Say ''
  }

  function Remove-All {
    Step 'Remove Medialicious from this PC'
    if ((Have-Wsl) -and ($name -in (Distros))) {
      Say '  This deletes the media server, its settings AND the movies and shows stored in it.'
      Say "  Want to keep them? Stop here and copy them out first, from:  \\wsl.localhost\$name\srv\media\data"
      if ((Read-Host '  Type  remove  to go on, anything else stops') -ne 'remove') { Stop-Here 'Nothing was changed.' }
      Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
      $null = Run { wsl.exe --unregister $name }
      if ($name -in (Distros)) { Stop-Here 'Windows could not remove it. Restart the PC and try again.' }
    }
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    Get-NetFirewallHyperVRule -Name "$rule-*" -ErrorAction SilentlyContinue | Remove-NetFirewallHyperVRule
    Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Medialicious.url'), $menu -Recurse -Force -ErrorAction SilentlyContinue
    Ok 'removed'
    Say '  Still there, in case you use it for something else: WSL itself (Settings, Apps), its settings file .wslconfig in your'
    Say '  user folder, and "never sleep while plugged in" if you chose that (Settings, System, Power).'
  }

  try {
    $id = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $id.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
      Say 'Medialicious needs permission to change Windows settings. Click Yes in the next window; the setup goes on in a new one.'
      $c = "`$env:MEDIA_USER='$($id.Identity.User.Value)'; `$env:MS_BASE_URL='$base'; `$env:MEDIA_ACTION='$env:MEDIA_ACTION'; irm '$base/windows.ps1' | iex"
      Start-Process powershell.exe -Verb RunAs -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-Command', $c
      return
    }
    Say ''
    Say 'Medialicious for Windows (beta)'
    if ($env:MEDIA_USER -and $env:MEDIA_USER -ne $id.Identity.User.Value) {      # someone else's password was typed: WSL would end up in their account
      Stop-Here "Your own Windows account isn't an administrator, so this would be set up for $($id.Identity.Name) instead.`n  Sign in to Windows as an administrator, or make your account one (Settings, Accounts, Other users), and run the command again."
    }
    if ($env:MEDIA_ACTION -eq 'remove') { Remove-All; return }
    Test-Computer
    Install-Wsl
    Get-Answers
    Step 'Windows settings'
    Set-Windows
    Install-Linux
    Set-Autostart
    Install-Media
    Add-Shortcuts
  } catch {
    Write-Host ''
    if ("$_" -like 'MEDIA:*') { Write-Host "  $("$_".Substring(6))" -ForegroundColor Yellow }
    else { Write-Host "  Something went wrong: $_" -ForegroundColor Red; Write-Host "  (line $($_.InvocationInfo.ScriptLineNumber)) Running the same command again is safe. If it keeps failing, report it:"; Write-Host '  https://github.com/Crispylicous/Medialicious/issues' }
    Write-Host ''
  }
}
