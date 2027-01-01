# Initial EC findings

## Confirmed structures

- ROM reset stub at `0x0` clears registers and jumps to `0x390`. Main application entry `0x1000` jumps to `0x1140`; sets `gp = 0x800204` at `0x11b8`, `sp` near `0x8010c0`, then jumps to `0x196ec`. The application startup function inferred by Ghidra can include noncontiguous blocks. SRAM at `0x800000` is cleared in first-stage startup.
- Coreboot uses LPC host-side mailbox index/data ports 0x910 and 0x911. EC-side command byte at `0xFF0110`, response/status at `0xFF0111`, arguments/results start at `0xFF0112`. This is not x86 memory-mapped access; the addresses are on EC side.
- Dispatcher `0x4DA4` tests a command byte against a table of 8-byte descriptors: 32-bit callback, 16-bit dispatch type, 16-bit command. Type 2 returns after a callback; type 1 permits further matches. Table at ROM `0x2148C` through `0x219F4`, terminator `0x219FC`. 174 rows, 46 distinct callback addresses; duplicates are deliberate, not independent commands. See [mailbox dispatch map](../data/mailbox_dispatch_table.csv).

## Fans (strongly evidenced)

Coreboot Gerrit change 96035 (`ec/dell/mec5035/acpi: Add Fan Device`, not merged at analysis time) confirms mailbox command 0x2E, read subcommand 2, fan index 0 and LE16 response in registers 2–3, tested on E6400/E6430/M6800. M4800 EC A14 independently confirms the same command and contains two channels.

| ROM address | Evidence |
|---|---|
| `0x82F4` | Dispatch group, command 0x2E branches to 0x1569C |
| `0x1569C` | Fan command switch; argument 0 subcommand, argument 1 channel 0/1; two response bytes at `0xFF0112–13` |
| `0x157B8` | State derived from measured RPM, 0 / 1 / 2 |
| `0x157F0` | Setpoint handler: presets 0, 2500, 4900 RPM; another mode uses supplied 16-bit setpoint. Static identification only; do not use live manual control until safety validation. |
| `0x16CCC` / `0x16BA0` | RPM conversion, both channels: `0x3C00000 / tach_count` with bounds. |
| `0x16E68` / `0x16C30` | Tach count read from hardware (channel 0 registers 0xF0480E/F; channel 1 indirect controller registers 0x8D/E). |
| `0x16E18` / `0x16BDC` | Setpoint to count conversion for two channels. |
| `0x15910` | Mailbox 0xFA handler: subcommand 3 clears GP−0xF0 and calls profile update; subcommand 4 sets that flag. This flag gates automatic setpoint updates in both 0x1E7E0 and 0x1E828. The mapping establishes an automatic-control mechanism; exact live behavior and EC fail-safe priority must still be verified. |

**Practical direction:** implement/read-only two-fan reporting first, based on the published ACPI patch and A14 evidence. The two physical fan assignments (CPU vs GPU), status semantics on actual A26, and arbitration against vendor SMM are not tested. No automatic thermal protection bypass is proposed. The existing Gerrit patch has no implemented `_FSL` body, so it only reports speed as written; the actual EC A14 can do more.

## 0xBF thermal initialization and 33 W problem

- Main 0xBF route at `0x9DAC`, case `0x9DFC`: byte at `0xFF0112` stored at `gp-0xF9` (application `gp=0x800204`, thus SRAM `0x80010B`), then calls `0x1EA2C` and `0x12C0C`. Because that descriptor uses type 1, dispatcher subsequently invokes another 0xBF handler at `0xD508` (separate initialization path).
- `0x1EA2C` updates policy, selects tables and refreshes both fan channels. `0x18098` builds a list of profiles from ROM tables near `0x22028`; `0x1E7E0` and `0x1E828` select fan setpoints.
- `0x12C0C` polls a serial peripheral at 0x98 (likely 8-bit SMBus write address, equivalent 7-bit 0x4C), registers 0xFE/FF; writes config 0x09 and temperature limits 0x20 and 0x19. Register map matches ADT7461-compatible thermal sensors; exact board chip not established. The constants correspond to local/remote THERM thresholds on compatible sensor types. This does **not** prove a CPU current cap or justify changing thresholds. No runtime tests.
- ROM strings at `0x23BC4` (`TMR_PROCHOT_HOLDOFF`), `0x23B68` (`TMR_GPU_THROT_BAT`), `0x23A2C` (`TMR_240W_SWITCH`), `0x23C28` (`TMR_PSID_RESET`) are useful leads; their timer callbacks need mapping. `0x23980` points to the timer-name array. A fixed 33 W cap has not been localized; compare actual A26 EC and BIOS/SMM before deciding whether EC is involved.
- `analysis/` holds disassembly and pseudocode snapshots, mailbox table, logs of verified MCP calls and selected cross-reference scans. Some early filenames and labels reflect exploratory hypotheses; trust the actual assembly and this README rather than filename semantics.

## Sources / official tools

- Dell A25: https://www.dell.com/support/home/en-us/drivers/driversdetails?driverid=ccxyr
- Official firmware download used: https://downloads.dell.com/FOLDER05250168M/1/M4800A25.exe
- Dell A26 page: https://www.dell.com/support/home/en-gb/drivers/driversdetails?driverid=hpm0y
- Ghidra: https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.1.4_build
- GhidraMCP: https://github.com/LaurieWired/GhidraMCP/releases/tag/2.0
- ARCompact extension: https://github.com/aleph-void/ghidra-arcompact
- BIOSUtilities: https://github.com/platomav/BIOSUtilities
- Coreboot EC driver: https://github.com/coreboot/coreboot/tree/main/src/ec/dell/mec5035
- Fan read patch (not merged as of checkpoint): https://review.coreboot.org/c/coreboot/+/96035
- E6400 research: https://github.com/nic3-14159/E6400-EC-research
- ADT7461 datasheet: https://www.onsemi.com/download/data-sheet/pdf/adt7461-d.pdf

### Last follow-up: 0xBF profile byte

At ROM `0x2A6C`, a small routine reads the previously saved byte at GP−0xF9 and masks its high nibble. It returns 0 for 0x10/default, 1 for 0x20, and 2 for 0x30. There is a call at `0x57F8` that is the next profile-selection lead. This is stronger evidence for a selector than for a raw watt/current limit. Low-nibble usage remains unproven.

