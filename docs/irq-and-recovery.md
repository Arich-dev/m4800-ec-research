# IRQ 9 and battery-policy recovery

2027-01-01. Static analysis of EC A14 from BIOS A25. These findings do not establish the runtime cause on the reported A26 machine.

## Hardware event path

The normal ARC vector base is 0x1000 (installed by 0x2270). Vector 9 at 0x1048 jumps to 0x18394. The ISR saves registers, calls 0x8AEC with argument 9 at 0x183D2, and returns with `j.f [ilink]`. The helper 0x8AEC reads a 32-bit event/status register at `0xF0BFA8 + 12*n`, ORs that value into SRAM at `0x8002D0 + 4*(11-n)`, and writes the same value to `0xF0BFA0 + 12*n`. For n=9 the addresses are 0xF0C014 (status), 0x8002D8 (pending word), 0xF0C00C (acknowledgment candidate). Bit 27 of the pending word corresponds to byte 0x8002DB bit 3. Masking/unmasking uses bit 27 of 0xF0C010 (0x4768/0x4FE0), providing a consistent register triplet.

The proven path is IRQ 9 / status bit 27 -> pending bit 27 -> group 0x2B callback 0xD82C -> queued flag 0x800301 -> group 0x1B callback 0xD7BC. The latter requires 0xF0701B bit 5, clears bit 3 of 0xF07018, and checks state and the nonzero derating floor before applying a reduced row. Which electrical signal causes the interrupt is still unknown. The alternate vector base 0x1400 is installed by 0xE378; vector 9 there dispatches 0x18B40, which restores vector base 0x1000. Do not equate this wake/alternate vector with the ordinary IRQ path.

## Battery-controlled peripheral threshold

A previously identified routine 0xE750 has exactly two direct call sites in the decoded firmware, in the fallback and battery-policy state-machine paths. It limits its input to 10000 and computes `min(255, input/81 + 6) - 6` (integer arithmetic) for the byte at 0xF0700F. It also writes configuration to the 0xF06800 and 0xF07000 blocks and sets 0xF07018 bit 3, the same bit cleared by the derating callback.

On the eligible-battery path 0x12550, the input comes from battery struct +0x2A, read using manufacturer-specific SBS command 0x2E after a battery transaction involving 0x2000, multiplied by 1000. This same record gates selection of the high-battery policy. On fallback 0xD424, the input is either that same battery word, default ROM value 3000, or `floor(1200 * FullChargeCapacity / 1024)` (record +0x1E is SBS 0x10, FullChargeCapacity). This suggests a battery-dependent electrical threshold (the fallback can depend on actual reported full-charge capacity), distinct from CPU temperature; the peripheral type and units are not yet established. Standard SBS does not define the meaning of manufacturer-specific 0x2E here. Do not send manufacturer commands to a live battery based on this finding.

## Restoration is conditional

Recovered jump-table cases from dispatcher 0xD5E0 (table 0xD610). Group 0x25 includes this callback at table offset 0x21AA8. The event producer 0xE4B4 constructs the event record and calls group 0x25. A normal battery telemetry scan in 0x13CF4 emits event 3 at 0x13D98 after polling ten registers; initialization in 0x13F10 emits event 2. Battery removal/insertion paths 0x6D24/0x6DE4 emit events 0/1 respectively.

In event 3, 0xD5E0 requires the active battery pointer to match the event record, calls validation 0x123AC, and only invokes recovery function 0xD530 if validation passes AND reason mask 0x4F intersects GP+0x6E. 0xD530 itself requires power state 3 and no remaining reason bits after applying its mask. Thus periodic battery polling alone is not an unconditional restoration of a dynamically derated row; the derating function does not set that reason mask. Other events (2/4/5) can call 0xD560 to start the battery policy state machine. That state machine ultimately reinstalls the row via 0x12550 -> 0xA708, when the eligibility and manufacturer-command checks succeed. The timer after derating only re-arms the event; it does not restore the row.

This explains why a transient electrical condition could plausibly leave persistent reduced current even after conditions improve, but the live limit register and reason state must be measured to verify it. A battery with high nominal energy but degraded actual capacity is not proof of the cause, nor does high indicated SOC establish battery-assist eligibility.

## Non-flash diagnostic priorities

1. Capture the same short CPU-only load immediately after cold boot and later, with verified adapter status and a charged battery. Compare package power, EDP CURRENT, and temperatures.
2. Compare another cold boot on the recognized 180 W supply with the battery removed, and with a known-good compatible battery if available. The AC-only row is intentionally lower (55 raw ICCMAX versus 95 for eligible large battery); this is a distinction between policy states, not a way to increase performance.
3. Obtain BIOS A26 package or an existing read-only dump to verify whether it contains the same EC. No supported host interface to directly read the current EC policy row or restore it has been confirmed; the PECI read helper 0xCAF8 has one located direct caller which reads index 0x10 for thermal initialization, not the current limit. Raw-pointer search found no matching address for that helper in the ROM. This is not a completeness guarantee.

No EC or CPU limit writes, battery commands, or protection bypass have been performed on hardware.
