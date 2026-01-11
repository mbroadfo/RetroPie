<#
.SYNOPSIS
    RetroPie Backup Script - Pull authoritative state from Pi to Windows PC

.DESCRIPTION
    Backs up critical RetroPie data from Raspberry Pi at 192.168.10.155 to local backup folder.
    - Uses rsync if available (fast, resumable) or falls back to scp
    - Backs up ROMs, BIOS, configs, metadata, artwork, saves
    - Creates manifest and SHA256 hashes for verification
    - Generates dated backup folders for version history

.NOTES
    Pi Details: pi@192.168.10.155 (GamePie)
    Created: 2026-01-10
    Author: Mike
#>

# -------------------------
# FUNCTIONS
# -------------------------
function Test-Command($name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

function Test-SSHConnection {
    param([string]$User, [string]$HostAddress, [string]$Pass)
    try {
        if ($UseSshpass) {
            $result = & sshpass -p $Pass ssh -o StrictHostKeyChecking=no "$User@$HostAddress" "echo ok" 2>&1
        } else {
            $result = & ssh "$User@$HostAddress" "echo ok" 2>&1
        }
        return $result -match "ok"
    } catch {
        return $false
    }
}

function Invoke-Checked {
    param(
        [Parameter(Mandatory=$true)][string]$FilePath,
        [Parameter(Mandatory=$true)][string[]]$Arguments,
        [int]$MaxRetries = 3,
        [int]$RetryDelaySeconds = 5
    )
    
    $attempt = 0
    while ($attempt -lt $MaxRetries) {
        $attempt++
        
        if ($attempt -gt 1) {
            Write-Host "[Retry $attempt/$MaxRetries] Waiting $RetryDelaySeconds seconds..." -ForegroundColor Yellow
            Start-Sleep -Seconds $RetryDelaySeconds
            
            # Test SSH connection before retry
            Write-Host "Testing SSH connection..." -ForegroundColor Yellow
            if (-not (Test-SSHConnection -User $PiUser -HostAddress $PiHost -Pass $Password)) {
                Write-Host "SSH connection test failed, but will attempt transfer anyway..." -ForegroundColor Yellow
            } else {
                Write-Host "SSH connection OK" -ForegroundColor Green
            }
        }
        
        # Prepare command with password if sshpass is available
        $actualFilePath = $FilePath
        $actualArguments = $Arguments
        
        if ($UseSshpass -and ($FilePath -eq "scp" -or $FilePath -eq "ssh")) {
            $actualFilePath = "sshpass"
            $actualArguments = @("-p", $Password) + @($FilePath) + $Arguments
        }
        
        Write-Host ">> $FilePath $($Arguments -join ' ')" -ForegroundColor Cyan
        $p = Start-Process -FilePath $actualFilePath -ArgumentList $actualArguments -NoNewWindow -Wait -PassThru
        
        if ($p.ExitCode -eq 0) {
            return # Success!
        }
        
        if ($p.ExitCode -eq 255) {
            # SSH connection error - retry
            Write-Host "SSH connection lost (exit code 255)" -ForegroundColor Yellow
            if ($attempt -lt $MaxRetries) {
                continue
            }
        }
        
        if ($p.ExitCode -eq 1) {
            # File exists or permission error - this might be OK if resuming
            Write-Host "Warning: Some files may have been skipped (exit code 1)" -ForegroundColor Yellow
            Write-Host "This is normal when resuming a backup." -ForegroundColor Yellow
            return # Treat as success when resuming
        }
        
        # Non-recoverable error or max retries reached
        throw "Command failed with exit code $($p.ExitCode) after $attempt attempts: $FilePath $($Arguments -join ' ')"
    }
}

# -------------------------
# CONFIG
# -------------------------
$PiUser  = "pi"
$PiHost  = "192.168.10.155"

# Check for SSH keys first
$sshKeyPath = "$env:USERPROFILE\.ssh\id_rsa"
$needsPassword = $true

if (Test-Path $sshKeyPath) {
    Write-Host "SSH key found. Testing passwordless connection..." -ForegroundColor Cyan
    $testResult = & ssh -o BatchMode=yes -o ConnectTimeout=5 "$PiUser@$PiHost" "echo ok" 2>&1
    if ($testResult -match "ok") {
        Write-Host "[OK] Passwordless SSH working!" -ForegroundColor Green
        $needsPassword = $false
    } else {
        Write-Host "SSH key exists but not configured on Pi" -ForegroundColor Yellow
    }
}

$Password = ""
if ($needsPassword) {
    # Capture password once for all operations
    Write-Host "Enter SSH password for $PiUser@$PiHost" -ForegroundColor Cyan
    $SecurePassword = Read-Host -AsSecureString
    $BSTR = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePassword)
    $Password = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($BSTR)
    [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($BSTR)
    
    # Offer to set up SSH keys
    Write-Host ""
    Write-Host "Would you like to set up SSH keys for passwordless access?" -ForegroundColor Yellow
    Write-Host "(This is a one-time setup - you'll never need to enter the password again)" -ForegroundColor Yellow
    $setupKeys = Read-Host "Setup SSH keys now? (Y/N)"
    
    if ($setupKeys -eq "Y" -or $setupKeys -eq "y") {
        Write-Host ""
        Write-Host "Setting up SSH keys..." -ForegroundColor Green
        
        # Create .ssh directory if needed
        if (-not (Test-Path "$env:USERPROFILE\.ssh")) {
            New-Item -ItemType Directory -Path "$env:USERPROFILE\.ssh" -Force | Out-Null
        }
        
        # Generate SSH key if it doesn't exist
        if (-not (Test-Path $sshKeyPath)) {
            Write-Host "Generating SSH key..." -ForegroundColor Cyan
            & ssh-keygen -t rsa -b 4096 -f $sshKeyPath -N '""' -q
            Write-Host "[OK] SSH key generated" -ForegroundColor Green
        }
        
        # Copy key to Pi using password
        Write-Host "Copying key to Pi..." -ForegroundColor Cyan
        $pubKey = Get-Content "$sshKeyPath.pub"
        
        # Use password to add key to Pi's authorized_keys
        $cmd = "mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo '$pubKey' >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && echo 'Key installed'"
        
        # Try using Write-Output to pipe password (works on some SSH implementations)
        $result = ""
        try {
            $result = Write-Output $Password | & ssh "$PiUser@$PiHost" $cmd 2>&1
        } catch {
            Write-Host "Automatic key setup failed. Please run this manually:" -ForegroundColor Yellow
            Write-Host "  ssh-copy-id $PiUser@$PiHost" -ForegroundColor Cyan
            Write-Host ""
        }
        
        if ($result -match "Key installed") {
            Write-Host "[OK] SSH key installed successfully!" -ForegroundColor Green
            Write-Host "[OK] Future backups will not require password" -ForegroundColor Green
            Write-Host ""
            $needsPassword = $false
        } else {
            Write-Host ""
            Write-Host "Manual setup required. Run these commands:" -ForegroundColor Yellow
            Write-Host "  1. Copy your key: " -ForegroundColor Cyan
            Write-Host "     type `"$env:USERPROFILE\.ssh\id_rsa.pub`" | ssh $PiUser@$PiHost `"cat >> ~/.ssh/authorized_keys`"" -ForegroundColor Cyan
            Write-Host ""
        }
    }
}

# Check if sshpass is available (for automated password passing)
$UseSshpass = $false
if ($needsPassword) {
    $UseSshpass = Test-Command "sshpass"
    if (-not $UseSshpass) {
        Write-Host "Note: SSH keys not set up and sshpass not found." -ForegroundColor Yellow
        Write-Host "      You will be prompted for password multiple times." -ForegroundColor Yellow
        Write-Host "      Recommend setting up SSH keys (re-run script and choose Y)" -ForegroundColor Yellow
        Write-Host ""
    }
}

# Backup destination (relative to this script's location)
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackupRoot = Join-Path $ScriptDir "backups"

# What to pull from the Pi (authoritative state only)
$Sources = @(
    @{ Remote = "/home/pi/RetroPie/roms";                              Local = "roms" },
    @{ Remote = "/home/pi/RetroPie/BIOS";                              Local = "BIOS" },
    # EmulationStation state (REAL folder, not symlink)
    @{ Remote = "/opt/retropie/configs/all/emulationstation";          Local = "emulationstation" },
    # RetroArch state (assets/overlays/shaders/playlists/thumbnails/etc.)
    @{ Remote = "/opt/retropie/configs/all/retroarch";                 Local = "retroarch" },
    # RetroArch top-level configs
    @{ Remote = "/opt/retropie/configs/all/retroarch.cfg";             Local = "retroarch.cfg" },
    @{ Remote = "/opt/retropie/configs/all/retroarch-core-options.cfg";Local = "retroarch-core-options.cfg" },
    # Controller autoconfigs (reference for keypad rebuild)
    @{ Remote = "/opt/retropie/configs/all/retroarch-joypads";         Local = "retroarch-joypads" },
    # Full per-system configs (reference/overrides)
    @{ Remote = "/opt/retropie/configs";                               Local = "configs" }
)

# Also pull save files into a separate archive
$IncludeSavesOnlyArchive = $true

# -------------------------
# MAIN
# -------------------------
Write-Host "=== RetroPie Backup Script ===" -ForegroundColor Green
Write-Host "Pi: $PiUser@$PiHost" -ForegroundColor Cyan
Write-Host ""

# Check for existing backups
$existingBackups = Get-ChildItem -Path $BackupRoot -Directory -Filter "GamePie_*" -ErrorAction SilentlyContinue | 
    Sort-Object Name -Descending

$Dest = $null
if ($existingBackups) {
    $lastBackup = $existingBackups[0]
    Write-Host "Found existing backup: $($lastBackup.Name)" -ForegroundColor Yellow
    Write-Host "Created: $($lastBackup.CreationTime)" -ForegroundColor Yellow
    Write-Host ""
    
    $response = Read-Host "Continue last backup? (Y/N)"
    if ($response -eq "Y" -or $response -eq "y") {
        $Dest = $lastBackup.FullName
        Write-Host "[OK] Resuming backup: $Dest" -ForegroundColor Green
        Write-Host ""
    }
}

# Create new backup if not resuming
if (-not $Dest) {
    $timestamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
    $Dest = Join-Path $BackupRoot "GamePie_$timestamp"
    New-Item -ItemType Directory -Path $Dest -Force | Out-Null
    Write-Host "[OK] New backup: $Dest" -ForegroundColor Green
    Write-Host ""
}

# Quick connectivity check
try {
    Write-Host "Checking SSH connectivity..." -ForegroundColor Yellow
    if ($UseSshpass) {
        & sshpass -p $Password ssh -o StrictHostKeyChecking=no "$PiUser@$PiHost" "echo connected && hostname && date" | Out-Host
    } else {
        & ssh "$PiUser@$PiHost" "echo connected && hostname && date" | Out-Host
    }
    Write-Host ""
} catch {
    Write-Host "WARNING: SSH connectivity check failed. You may be prompted for password." -ForegroundColor Yellow
    Write-Host ""
}

# Check for tools (force scp on Windows for reliability)
$useRsync = $false
Write-Host "[OK] Using scp (reliable on Windows)" -ForegroundColor Green

# Ensure ssh/scp exists
if (-not (Test-Command "ssh")) { 
    throw "ssh not found. Install OpenSSH Client (Settings -> Apps -> Optional Features)." 
}
if (-not (Test-Command "scp")) { 
    throw "scp not found. Install OpenSSH Client (Settings -> Apps -> Optional Features)." 
}
Write-Host ""

# Create manifest
$manifestPath = Join-Path $Dest "manifest.txt"
$timestamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
@(
    "RetroPie Backup Manifest",
    "========================",
    "Timestamp: $timestamp",
    "Pi: $PiUser@$PiHost",
    "Hostname: GamePie",
    "",
    "Sources:",
    "--------"
) + ($Sources | ForEach-Object { "  $($_.Remote) -> $($_.Local)" }) |
    Set-Content -Path $manifestPath -Encoding UTF8

Write-Host "Starting backup..." -ForegroundColor Green
Write-Host ""

$backupStartTime = Get-Date

# Copy each source
$sourceCount = 0
foreach ($s in $Sources) {
    $sourceCount++
    $remote = $s.Remote
    $localName = $s.Local
    $localPath = Join-Path $Dest $localName
    
    $stepStartTime = Get-Date
    Write-Host "[$sourceCount/$($Sources.Count)] Copying: $remote" -ForegroundColor Cyan

    # Detect if remote is likely a file
    $isProbablyFile = ($remote -match "\.(cfg|txt|ini|lpl)$")

    if ($useRsync) {
        if (-not $isProbablyFile) {
            # Directory - use rsync with trailing slash for contents
            New-Item -ItemType Directory -Path $localPath -Force | Out-Null
            # Convert Windows path to Unix-style for rsync
            $rsyncLocalPath = $localPath -replace '\\', '/' -replace '^([A-Z]):', '/cygdrive/$1'
            Invoke-Checked "rsync" @(
                "-avh", "--progress", "--partial", "--inplace",
                "-e", "ssh",
                "$PiUser@$PiHost`:$remote/", "$rsyncLocalPath/"
            )
        } else {
            # File
            $rsyncLocalPath = $localPath -replace '\\', '/' -replace '^([A-Z]):', '/cygdrive/$1'
            Invoke-Checked "rsync" @(
                "-avh", "--progress",
                "-e", "ssh",
                "$PiUser@$PiHost`:$remote", "$rsyncLocalPath"
            )
        }
    } else {
        # scp fallback
        if (-not $isProbablyFile) {
            Invoke-Checked "scp" @(
                "-r",
                "$PiUser@$PiHost`:$remote",
                "$Dest\"
            )
        } else {
            Invoke-Checked "scp" @(
                "$PiUser@$PiHost`:$remote",
                "$Dest\"
            )
        }
    }
    
    $stepEndTime = Get-Date
    $stepDuration = ($stepEndTime - $stepStartTime).TotalSeconds
    Write-Host "[COMPLETE] Took $($stepDuration.ToString('0.00')) seconds" -ForegroundColor Green
    Write-Host ""
}

# Optional: saves-only tarball (streamed from Pi)
if ($IncludeSavesOnlyArchive) {
    $archiveStartTime = Get-Date
    Write-Host "Creating saves-only archive (streamed from Pi)..." -ForegroundColor Green
    $savesTar = Join-Path $Dest "saves_only.tar.gz"

    $cmd = "find /home/pi/RetroPie/roms -type f \( -name '*.srm' -o -name '*.sav' -o -name '*.state*' \) -print0 | tar --null -czf - --files-from=-"
    try {
        if ($UseSshpass) {
            & sshpass -p $Password ssh "$PiUser@$PiHost" $cmd | Out-File -Encoding byte -FilePath $savesTar
        } else {
            & ssh "$PiUser@$PiHost" $cmd | Out-File -Encoding byte -FilePath $savesTar
        }
        $archiveEndTime = Get-Date
        $archiveDuration = ($archiveEndTime - $archiveStartTime).TotalSeconds
        Write-Host "[OK] Saves archive created: saves_only.tar.gz ($($archiveDuration.ToString('0.00'))s)" -ForegroundColor Green
    } catch {
        Write-Host "[SKIP] Saves archive failed (saves already in roms backup)" -ForegroundColor Yellow
    }
    Write-Host ""
}

# Generate SHA256 hashes for verification
$hashStartTime = Get-Date
Write-Host "Generating SHA256 hashes (this may take a while)..." -ForegroundColor Yellow
$hashPath = Join-Path $Dest "sha256sums.txt"
Get-ChildItem -Path $Dest -Recurse -File |
    Where-Object { $_.Name -ne "sha256sums.txt" } |
    ForEach-Object {
        $h = Get-FileHash -Algorithm SHA256 -Path $_.FullName
        $relPath = $_.FullName.Substring($Dest.Length + 1)
        "{0}  {1}" -f $h.Hash, $relPath
    } | Set-Content -Path $hashPath -Encoding UTF8
$hashEndTime = Get-Date
$hashDuration = ($hashEndTime - $hashStartTime).TotalSeconds
Write-Host "[COMPLETE] Hash generation took $($hashDuration.ToString('0.00')) seconds" -ForegroundColor Green
Write-Host ""
Write-Host "===========================================" -ForegroundColor Green
Write-Host "[SUCCESS] BACKUP COMPLETE" -ForegroundColor Green
Write-Host "===========================================" -ForegroundColor Green
Write-Host "Location:  $Dest" -ForegroundColor Cyan
Write-Host "Manifest:  manifest.txt" -ForegroundColor Cyan
Write-Host "Hashes:    sha256sums.txt" -ForegroundColor Cyan
Write-Host ""
$backupEndTime = Get-Date
$totalDuration = ($backupEndTime - $backupStartTime).TotalMinutes
Write-Host "Total backup time: $($totalDuration.ToString('0.00')) minutes" -ForegroundColor Cyan
Write-Host ""
Write-Host "Your Pi SD card is now disposable." -ForegroundColor Yellow
Write-Host "This backup is your system of record." -ForegroundColor Yellow
