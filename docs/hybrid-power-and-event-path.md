# Hybrid-power evidence, EC event dispatch, and BIOS interfaces

2027-01-01. Static analysis of Dell M4800 BIOS A25 / EC A14, with a historical EC comparison. No live hardware writes.

## ICCMAX and battery policy: independent evidence

Intel's official Mobile 4th Generation Core M/H Processor datasheet, volume 1, order 328901-007, table 46, gives maximum processor-core current by TDP: 57 W -> 95 A, 47 W -> 85 A, 37 W -> 55 A. These exactly match the high-battery 180 W AC rows in the three EC profiles. The same datasheet lists 67 W for configurable TDP-up of the Extreme Edition segment. This independently supports the row interpretation (the exact PECI 0x0F field encoding still is not independently verified).

At EC 0x13F10 the first battery read loop uses command table 0x237D8: record +0x0E is updated from SBS register 0x0D (RelativeStateOfCharge, percent). At 0x12436 the policy validation routine reads ROM configuration 0x228A8 index 0 = 20, and compares it against this battery word. Below 20 it calls 0xD424(reason 1), which installs the secondary-class-0 fallback and clears the dynamic derating floor. When reason bit 1 is already set, index 2 = 5 is added, so this check requires at least 25 percent before passing. This is branch-level evidence of a battery-assist eligibility policy, not proof of the charging circuit topology.

Dell documents Hybrid Power in Precision/Alienware/G-series systems, including the possibility of reduced performance below 20% battery. Their generic article does not specifically identify M4800; the M4800-specific 20/25 thresholds above come from firmware, not the article.

EC power profile 2 (57 W CPU), variant 1, derived from the verified ROM:

| Adapter key W | ICCMAX raw without eligible battery | ICCMAX raw with nominal >=65 Wh battery |
|---:|---:|---:|
| 130 | 43 | 65 |
| 150 | 43 | 75 |
| 180 | 55 | 95 |

The table for this board has no higher adapter row than 180 W. The selection logic uses the lower matching class when no exact row exists. Consequently a larger adapter alone is not proven to increase the policy's programmed limit. It could still affect physical voltage/current stability. Do not equate reported battery health with the firmware's computed design-energy class: SOC, battery status bits, and manufacturer-specific register 0x2E are separately evaluated.

## Event and policy restoration path

- EC 0x85A2 calls the dispatcher selected by group index, using the table at 0x21DB0.
- Group 0x2B (descriptor at 0x21F08) dispatches 0x25C0 with table 0x21B18. The entry at 0x21C14 is function 0xD82C, flag byte SRAM 0x8002DB, bit 3. Dispatcher 0x25C0 clears this bit before invoking the callback. 0xD82C sets SRAM 0x800301 to 1 and calls 0x4768.
- 0x4768 clears bits in 0xF0C010 and, through 0x47A4, 0xF0C088. This indicates coordination with the interrupt/control register block, but its hardware pin semantics remain unverified.
- Group 0x1B (descriptor at 0x21E88) dispatches 0x25FC with table 0x213E4. Entry 0x2147C invokes 0xD7BC when flag byte 0x800301 is nonzero. 0x25FC clears the flag before dispatch. 0xD7BC checks hardware status at 0xF0701B bit 5, conditionally reduces the power/current row, and schedules the PROCHOT holdoff callback. Therefore the derating handler is deferred event work, not an unconditional temperature polling loop.
- The holdoff callback 0xECCC invokes 0x4FE0 only; it does not restore the four original row fields. The policy installer 0xA708 copies a fresh row and applies it, reached during battery state-machine initialization or fallback. A separate path 0xD560 starts state 1, clears timer 0x13, and requests periodic work when permitted. Its callers include 0xD520, 0xD530, 0xD5B8 and 0xD5C4.
- The specific peripheral on 0xF07000 and which external event sets the initial flag are still unknown. No direct register changes are justified by this analysis.

## BIOS ACPI and thermal-profile interfaces

DSDT: extracted from FFS 9f3a0016-ae55-4288-829d-d22fd344c347 PE, offset 0xA30, length 73393, checksum valid; SHA256 2c2bda37f289b3de680ff837a0f31e8ad8209dbc2c95573fcaf2ea431d115c31. Disassembled locally with ACPICA iasl 20250404.

- ACPI ECDV declares data/command resources 0x930/0x934, GPE 0x10. ECR1 and ECW1 use the ACPI EC region and mutex ECMX; when the region is unavailable they fall back to EISC via SMI GENS(8). This is separate from the Dell vendor mailbox transport (0x910/0x911) previously located in the UEFI drivers. Standard EC ports 0x62/0x66 are not the resources declared by this DSDT.
- DSDT SPL1/RPL1 saves, temporarily modifies, and restores package power-limit MMIO at MCHBAR + 0x59A0 for connected-standby acquisition/release via GUAM, guarded by PLCS. This is an independent host-controlled PL1 path, not evidence that it is active during ordinary load on M4800.
- The UserSelThermTables module (GUID dac50770-ee77-4b74-ac96-fc8e0b30519f) registers the SMBIOS calling interface class 17, selector 19 (RVA 0x485). Its query/set routines use Dell EC protocol slots 0x158/0x160. DellNbEcSmm RVA 0x6380/0x63CC implements command A6. EC A14 handler 0x9DAC maps the selector to configuration key 0x7001A and refreshes thermal state through 0x1EA2C. This is the ordinary Dell thermal profile mechanism rather than a proven route to overriding the separate current policy. Linux libsmbios and the supported platform_profile interface can query applicable firmware via normal APIs. Unknown or unsupported settings must not be forced.
- Mailbox 0x44 remains an unclassified power-policy configuration interface. We have not matched it to a documented host feature, and do not recommend exercising its write operation.

## Historical comparison

Obtained official BIOS A23 and A14 packages through Dell's published driver index.
- A23 package SHA256 6f4512658356d607ce6ec53db7b3ba46842cee2bd837e60025fd26f357141d10. EC A14 is byte-for-byte identical to A25.
- A14 package SHA256 8848664d7f763abf928870379fa053efa595562742e125721df4c3d8c3d50bbf. EC A11 SHA256 3585b43ed9b12d302db6c12c213f236e17fcf06acdc0d3993cc06224e6f3b2c2.
- A11 has identical 104-byte active table slices (offsets A11 0x22884, 0x22A24, 0x22BC4 vs A14 0x2293C, 0x22ADC, 0x22C7C), including all 16 nonterminator rows per profile. Its derating instruction body (60 bytes at A11 0xD7A4 vs A14 0xD7D4) is identical. This is long-standing firmware policy, not a feature introduced by the A25 release. A26 package extraction remains outstanding.

Sources:
- Intel datasheet: https://cdrdv2-public.intel.com/328901/4th-gen-core-family-mobile-m-h-processor-lines-vol-1-datasheet.pdf
- Smart Battery Data: https://sbs-forum.org/specs/sbdat110.pdf
- Dell hybrid power overview: https://www.dell.com/support/kbdoc/en-us/000143915/performance-issue-or-battery-drains-while-ac-adapter-is-connected
- Dell M4800 official published downloads: https://downloads.dell.com/published/pages/precision-m4800-workstation.html
- Dell thermal interface public Linux implementation discussion: https://lkml.rescloud.iu.edu/2404.3/03178.html

## Next diagnosis

Compare the same stock CPU-only load with a charged healthy battery, a cold boot on AC alone, and (if available) a compatible healthy replacement battery. Capture battery SOC, reported charge/discharge rate, adapter recognition, thermal mode, active EDP CURRENT flags, package power and temperature. A result that depends on the battery state supports the policy hypothesis; persistent throttling independent of battery requires investigating the PECI limit, VR current feedback, CPU current/voltage configuration, and adapter stability separately. The exact A26 EC and live hardware remain unverified.
