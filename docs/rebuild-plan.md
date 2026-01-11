# RetroPie Keypad Rebuild Plan

**Goal:** Transform arcade cabinet RetroPie into a headless gaming keypad with better configuration management.

---

## Current State (Raspberry Pi 3 @ 192.168.10.155)

### Hardware
- **Model:** Raspberry Pi 3 (armv7l)
- **Power:** 3A supply (stable)
- **Storage:** 30GB SD card (19GB free)
- **OS:** Raspbian Stretch (EOL, unsupported)

### Content Inventory
| System | ROM Count | Notes |
|--------|-----------|-------|
| Arcade | 248 | Split across mame2000/2003/2010/advmame |
| Ports | 4,469 | Marathon Infinity (thousands of .dds texture files), Doom, Quake, Duke3d |
| NES | 27 | |
| Sega32x | 11 | |
| Atari 2600 | 10 | |
| Other | ~20 files | Dreamcast, Mac, Amiga, ScummVM, etc. |

**Total Backup:** 1.7 GB, 26,507 files (includes configs, BIOS, saves, metadata)

### MAME Configuration (Current Chaos)
- Multiple core versions: mame2000, mame2003, mame2010, advmame, mame4all
- Per-game .cfg files scattered
- No clear core strategy

### Issues
- ❌ Stretch OS unsupported (pre-built binaries disabled)
- ❌ MAME core confusion
- ❌ Arcade-style button mappings (won't work for keypad)
- ❌ Monitor-dependent workflow

---

## Target Design: Headless Gaming Keypad

### Philosophy
- **Pick-up-and-play:** No configuration during gameplay
- **Headless:** SSH/web access only, no HDMI required
- **Intentional controls:** Fewer buttons, smarter hotkeys
- **Clean MAME strategy:** One core per era, overrides for exceptions

### Keypad Button Layout (To Define)
**Questions to answer:**
- How many buttons? (8-12 arcade buttons? + shoulders?)
- Joystick or D-pad?
- Dedicated hotkey button or combo?

**Recommended hotkey scheme:**
| Combo | Action |
|-------|--------|
| Select + Start | Exit game |
| Select + B | Save state |
| Select + Y | Load state |
| Select + L/R | Change save slot |
| Select + D-pad | Fast-forward / rewind |

### MAME Core Strategy (Clean & Sane)
| Era / System | Core | Why |
|--------------|------|-----|
| 1980s arcade | mame2003-plus | Best compatibility, active fixes |
| Neo Geo | fbneo | Great performance + accuracy |
| Late 90s (CPS2) | lr-mame2010 | Better for complex games |
| Edge cases | Standalone MAME | Only when necessary |

**Rule:** Use per-game overrides, not random global swaps.

---

## Migration Steps

### Phase 1: Backup ✅
1. Run `backup-retropie.ps1` from shop PC
2. Verify backup integrity (manifest + hashes)
3. **Pi SD card becomes disposable**

### Phase 2: Fresh Install
1. Download latest RetroPie for Pi 2/3 (Bullseye-based)
2. Flash to new SD card (or reuse after backup verified)
3. First boot with HDMI (one-time setup)
4. Enable SSH + Wi-Fi
5. Optional: enable Samba shares

### Phase 3: Restore Content
1. Copy ROMs: `backups/latest/roms/` → `/home/pi/RetroPie/roms/`
2. Copy BIOS: `backups/latest/BIOS/` → `/home/pi/RetroPie/BIOS/`
3. Restore metadata: `backups/latest/emulationstation/` → `/opt/retropie/configs/all/emulationstation/`
4. Test: Boot EmulationStation, verify game lists + artwork appear

### Phase 4: Configure for Keypad
1. **Define button map** (based on physical keypad design)
2. Configure EmulationStation input (`es_input.cfg`)
3. Configure RetroArch hotkeys (`retroarch.cfg`)
4. Test: Navigate UI, launch/exit games, save/load states

### Phase 5: Rationalize MAME
1. Set default cores per system:
   - `/opt/retropie/configs/arcade/emulators.cfg`
   - mame2003-plus = default
2. Test arcade games
3. Create per-game overrides for exceptions
4. Document working core list

### Phase 6: Headless Optimization
1. Configure auto-boot to EmulationStation
2. Set up SSH keys (passwordless shop PC access)
3. Optional: Install RetroPie web manager
4. Test: Boot without monitor, access via SSH

### Phase 7: Backup "Golden Image"
1. Create new backup: `backup-retropie-keypad-v1.ps1`
2. Store as reference for future rebuilds

---

## Decision Log

### Open Questions
- [ ] How many buttons on keypad?
- [ ] Portable handheld or desktop unit?
- [ ] Bluetooth controller support needed?
- [ ] Which systems to prioritize? (Arcade + NES + ?)

### Decisions Made
- ✅ Fresh install over in-place upgrade
- ✅ Shop PC is system of record
- ✅ Keypad-first design (not arcade panel retrofit)
- ✅ Clean MAME core strategy (mame2003-plus default)
- ✅ Headless operation (SSH only)

---

## Useful Commands

### SSH to Pi
```powershell
ssh pi@192.168.10.155
```

### Copy files to Pi
```powershell
scp -r ./backups/latest/roms pi@192.168.10.155:/home/pi/RetroPie/
```

### Check Pi disk space
```bash
ssh pi@192.168.10.155 "df -h"
```

### View EmulationStation log
```bash
ssh pi@192.168.10.155 "tail -f /opt/retropie/configs/all/emulationstation/es_log.txt"
```

---

## Resources

- [RetroPie First Install Guide](https://retropie.org.uk/docs/First-Installation/)
- [lr-mame2003-plus Documentation](https://docs.libretro.com/library/mame2003_plus/)
- [RetroArch Configuration](https://docs.libretro.com/guides/retroarch-config/)
- [Headless RetroPie Setup](https://retropie.org.uk/docs/SSH/)
