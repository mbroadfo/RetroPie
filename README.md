# RetroPie Backup & Migration System

This workspace manages the backup and rebuild of your RetroPie gaming keypad system.

## Quick Start

### Back Up Your Current Pi

```powershell
# From this directory
.\backup-retropie.ps1
```

This will:
- ✅ Pull all ROMs, BIOS, configs, metadata from pi@192.168.10.155
- ✅ Create a dated backup in `./backups/GamePie_YYYY-MM-DD_HHMMSS/`
- ✅ Generate manifest and SHA256 hashes
- ✅ Make your shop PC the system of record

---

## Directory Structure

```
RetroPie/
├── backup-retropie.ps1       # Main backup script
├── backups/                  # Timestamped backups go here
│   └── GamePie_YYYY-MM-DD_HHMMSS/
│       ├── roms/            # All ROMs (~595 arcade + NES + ports)
│       ├── BIOS/            # BIOS files for emulators
│       ├── emulationstation/ # Metadata, artwork, collections
│       ├── retroarch/       # Overlays, shaders, playlists
│       ├── configs/         # Per-system configs
│       ├── saves_only.tar.gz # All save states
│       ├── manifest.txt     # What was backed up
│       └── sha256sums.txt   # Integrity verification
├── scripts/                 # Future: restore/apply scripts
└── docs/                    # Documentation & planning
```

---

## System Information

- **Pi Model:** Raspberry Pi 3
- **Current OS:** Raspbian Stretch (unsupported, EOL)
- **IP Address:** 192.168.10.155
- **Hostname:** GamePie
- **ROM Count:** ~595 arcade, 27 NES, 11 Sega32x, 4469 ports
- **Systems:** Arcade (MAME 2000/2003/2010), NES, Atari 2600, Sega32x, Ports, etc.

---

## Next Steps (After Backup)

1. **Flash fresh RetroPie image** (latest Pi 2/3 version based on Bullseye)
2. **Design keypad button layout** (fewer buttons, smarter hotkeys)
3. **Restore ROMs & metadata** (selective, intentional)
4. **Rebuild configs** (keypad-first, not arcade panel)
5. **Rationalize MAME cores** (mame2003-plus default, fbneo for Neo Geo)
6. **Configure headless operation** (SSH, no monitor required)

---

## Important Notes

### What This Backup Captures (✅ Keep)
- ROMs & BIOS (your curated library)
- EmulationStation metadata & artwork
- RetroArch configs & per-game overrides
- Controller mappings (reference only)
- Per-system emulator configs

### What This Backup Skips (❌ Rebuild)
- OS binaries (Debian Stretch is obsolete)
- Emulator binaries (reinstall from fresh RetroPie)
- Legacy controller mappings (redesign for keypad)
- Broken/outdated configs

### Philosophy
> **Your current install is a reference system, not a migration target.**  
> We preserve state (ROMs, configs), not runtime (OS, emulators).

---

## Troubleshooting

### SSH Connection Issues
```powershell
# Test connectivity
ssh pi@192.168.10.155 "hostname && date"
```

### Missing rsync (fallback to scp)
The script automatically uses `scp` if `rsync` isn't available. Install rsync for Windows:
```powershell
winget install rsync
```

### Large Backup Size
- ROMs: ~595 arcade files + ports (biggest)
- BIOS: ~2.6MB
- Configs: <100MB
- Metadata/artwork: varies

---

## References

- [RetroPie Documentation](https://retropie.org.uk/docs/)
- [RetroPie Download](https://retropie.org.uk/download/)
- Original system: Stretch-based (2017-2022)
- Target system: Bullseye-based (2021+)
