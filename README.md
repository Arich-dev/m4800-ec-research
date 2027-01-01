# Dell Precision M4800 embedded controller research

Independent, work-in-progress static reverse engineering of the Dell Precision M4800 EC firmware, with the goal of documenting fan telemetry, adapter detection, and unexpected CPU electrical/current throttling.

## Firmware and reproducibility

- Dell BIOS A25, [official download](https://downloads.dell.com/FOLDER05250168M/1/M4800A25.exe), SHA256 `0c7aec697ffa4a796dd2174c18189a869af5e241a73bc8c12526a2eaa56ea8d3`.
- EC A14, 262144 bytes, SHA256 `a3646d0a9ed1e28b5d28dce53d116764aa5b4131317806b5e95c9be725d27061`.
- Extract with [BIOSUtilities](https://github.com/platomav/BIOSUtilities) Dell PFS extractor. Import the EC payload as raw binary at address zero using [Ghidra](https://github.com/NationalSecurityAgency/ghidra) and the [ARCompact extension](https://github.com/aleph-void/ghidra-arcompact). The code is ARC, not 8051.
- The proprietary firmware, full disassembly and project database are not redistributed here. All addresses refer to the verified A14 image.

## Initial results

- 174 mailbox descriptors and 46 distinct handler entry points; dispatcher at 0x4DA4; EC command/status/data registers at 0xFF0110 onward.
- Fan control and readback via command 0x2E, two fan channels.
- The BF initialization command selects policy profiles; fan and sensor configuration paths have been traced.
- See [initial findings](docs/ec-initial.md) and [mailbox dispatch map](data/mailbox_dispatch_table.csv).

## Latest progress — 2027-01-01

**Major finding:** the EC uses PECI to program package PL1, PL2 and configurable ICCMAX directly. A hardware-event path also reduces the policy's four limit fields and schedules a PROCHOT holdoff timer. This is a plausible contributor to persistent EDP CURRENT throttling, not yet a confirmed root cause on hardware.

- [Power-policy and PECI investigation](docs/peci-power-policy.md): addresses, evidence, uncertainty and next steps.
- [Power-profile rows](data/power-profiles.csv): 96 extracted rows across three BF profiles and two variants.
- [Function map](data/function-map.json): 1,173 identified or candidate functions; 33,074 decoded instructions.
- [Direct call graph](data/call-graph.json): 3,150 edges, represented as [call site, caller entry, target], decimal addresses. This excludes many indirect calls and is not a completeness claim.
- Reproduce power table extraction offline:
  `python tools/export-power-profiles.py /path/to/M4800_EC_A14.bin --out power-profiles.csv`.

**New:** [BIOS initialization and battery-dependent policy](docs/bios-throttling-driver.md) ties the A25 DellThrottlingDriver to BF selection and identifies the secondary key as nominal battery energy. The large-battery row can reach a calculated 32 W PL1 after six qualifying derating events. This closely matches the reported ceiling but is not a runtime diagnosis. An AC-only comparison is the next non-flash test. [Offline BF decoder](tools/decode-bf-profile.py).

**Further findings:** [Hybrid-power evidence, event dispatch and ACPI interfaces](docs/hybrid-power-and-event-path.md) confirms the 20% battery policy threshold (25% hysteresis), traces the queued derating event, identifies the ordinary Dell thermal-profile interface, and shows identical power tables and derating instructions in older EC A11. [Offline historical comparison](tools/compare-ec-policy.py).

**IRQ and conditional recovery:** [IRQ 9 and battery-policy recovery](docs/irq-and-recovery.md) identifies the event-register triplet, the battery-dependent peripheral threshold, and the conditional restoration path. The exact electrical source, ICCMAX field encoding, and runtime state on A26 remain outstanding. 

## Scope

Research only, not a modified EC firmware or a flashing guide. A25/A14 static findings do not establish A26 runtime behavior. Function boundaries and inferred names may be incomplete or wrong. No thermal protection bypass, hardware writes or firmware patches have been tested.
