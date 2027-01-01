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

## Scope

Research only, not a modified EC firmware or a flashing guide. A25/A14 static findings do not establish A26 runtime behavior. Function boundaries and inferred names may be incomplete or wrong. No thermal protection bypass, hardware writes or firmware patches have been tested.
