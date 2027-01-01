# BIOS-side initialization and battery-dependent power policy

2027-01-01. Verified against Dell A25 system BIOS and EC A14. A26 and live hardware remain unverified.

## BIOS initializes the EC with a CPU-specific profile

Extract the system BIOS payload from the official A25 package using BIOSUtilities. Parse its UEFI firmware volumes (e.g. uefi_firmware 1.17); search for the DellThrottlingDriver module.

- FFS GUID d472ab34-8e21-4343-8bff-01ecde292375
- PE32+ SHA256 155a7a09b1984d5266ffb419f4080aff9c465d5e48744ab889921b99ebf2ae43
- Preferred image base 0x180000000
- At RVA 0x60C, read MSR 0x1A2 and CPUID leaf 1. Haswell CPUID 0x306C0 masked with 0x0FFF0FF0 maps to low nibble 4.
- At RVA 0x6B9, read MSR 0x606 and MSR 0x614; calculate the low byte of (MSR 0x614 & 0x7FFF) >> (MSR 0x606 & 0xF). The high nibble is selected by nominal package power: 37 -> 0x10, 47 -> 0x20, 57 -> 0x30, 15 -> 0x40. Other values leave the high nibble zero.
- At RVA 0x706, send the resulting byte via the Dell EC protocol, command BF, length one. Caller RVA 0x730 invokes the routine after acquiring the protocol. This is a startup initialization path, not an OS utility.
- At RVA 0x2E0 the same module also reads and writes MSR 0x19A (clock modulation) while evaluating other EC status and thresholds. This is distinct from package current regulation.

Thus for a 4930MX (nominal 57 W) reporting Haswell CPUID and the expected MSR power SKU, BF is predicted to be 0x34, selecting EC profile 2 (EC 0x2A6C). A live MSR snapshot would verify the inputs. Code in tools/decode-bf-profile.py reproduces the BIOS computation offline; it never accesses hardware.

## Secondary power key is battery design energy

The EC supports two battery records of size 0x78 bytes starting at SRAM 0x800898 and 0x800910. Selection at EC 0x55B4 prefers a record with status bits 0x400 or 0x100, otherwise a present record (bit 0).

At 0x13F10 the routine reads battery SBS registers using 0x13E00. During the second loop, the ROM command table at 0x237E4 maps record +0x20 and +0x22 to SBS commands 0x18 and 0x19 respectively (DesignCapacity and DesignVoltage). At 0x13FFC–0x1403A it multiplies the two unsigned words and divides by 1,000,000 using the division routine at 0x1580, stores the low byte at record +0x77. With mAh and mV input, the result is nominal Wh, truncated. SBS capacity mode matters; do not assume energy-mode units without confirming the battery's mode.

EC state machine 0x12550 at stage 3 reads this byte at 0x12660, passes it through the secondary class table at 0x5654, then calls the policy installer. The thresholds 65, 87 and 97 in that table are consistent with battery design energy classes. For an approximately 98 Wh pack reporting capacity in mAh, the predicted class is 9; remaining usable capacity is not the input to this calculation.

For 180 W AC + profile 2:
- Secondary class 0 (fallback): 67/84/94/55.
- Secondary class 6 or higher (nominal >=65 Wh): 67/84/147/95.

The state machine queries battery command 0x2E into record +0x2A and passes that value multiplied by 1000 to routine 0xE750, which configures hardware registers at 0xF07000. SBS 0x2E is not a standard battery measurement. Its Dell-specific meaning and hardware event bit 5 at 0xF0701B remain unknown.

At 0xD424, failure of battery-policy initialization, including no selected battery (reason 2), installs the secondary-class-0 fallback and sets the dynamic derating floor to zero. This does not disable general CPU protection. At 0xD7BC, if the event conditions are met, the EC subtracts floor(field/8) from each limit; the result is applied only while the ICCMAX raw field remains >= the floor (42 for profile 2).

Computed sequence from the large-battery row:

| Qualifying events | PL1 raw | PL2 raw | PL3 candidate raw | ICCMAX raw |
|---:|---:|---:|---:|---:|
| 0 | 67 | 84 | 147 | 95 |
| 1 | 59 | 74 | 129 | 84 |
| 2 | 52 | 65 | 113 | 74 |
| 3 | 46 | 57 | 99 | 65 |
| 4 | 41 | 50 | 87 | 57 |
| 5 | 36 | 44 | 77 | 50 |
| 6 | 32 | 39 | 68 | 44 |
| 7 | 28 | 35 | 60 | 39 (not submitted by this handler) |

The calculated 32 W PL1 field is close to the observed 31–33 W package ceiling, but this is not proof: ThrottleStop shows EDP CURRENT, not a contemporaneous PL1/2 flag, and host PL1/PL2 remain 67/83 W in the screenshot. The floor is compared with the raw ICCMAX value, not with watts. PECI and host policy interactions, actual event source, and the number of events have not been measured. Aged-battery behavior is a plausible competing explanation to a BIOS MSR lock.

## Non-flash experiment

Use the original recognized 180 W adapter and the same CPU-only workload, stock thermal protections enabled. Compare a cold start with the battery installed against a cold start on AC alone (shut down and unplug before removing the removable battery; unplug/reinstall while shut down). Record adapter recognition in BIOS, package power, clocks, temperature, and active rather than historical ThrottleStop Limit Reasons. Keep voltage offsets and workload identical; stop if cooling or adapter operation is abnormal. Reinstall battery afterward if desired. Neither test writes EC registers or flashes firmware.

A successful AC-only recovery would support a battery-dependent policy explanation. No change would not rule out an independently imposed CPU/VR/PECI current limit. The AC-only fallback may itself have a lower current ceiling. Do not replay BF or change raw EC state from Windows; the command is part of initialization and could race SMM/ACPI. SPI flash write unlock, host MSR write permissions, and PECI policy are separate mechanisms.

References:
- Intel i7-4930MX 57 W specification: https://www.intel.com/content/www/us/en/products/sku/75133/intel-core-i74930mx-processor-extreme-edition-8m-cache-up-to-3-90-ghz/specifications.html
- Smart Battery Data Specification 1.1: https://sbs-forum.org/specs/sbdat110.pdf
- Dell M4800 owner manual: https://dl.dell.com/topicspdf/precision-m4800-workstation_Owner%27s%20Manual_en-us.pdf
