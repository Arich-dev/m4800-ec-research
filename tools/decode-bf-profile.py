"""Decode the A25 DellThrottlingDriver BF argument offline. No MSR or EC writes."""
import argparse

def decode(cpuid, msr_1a2, msr_606, msr_614):
    model = cpuid & 0x0fff0ff0
    t = (msr_1a2 >> 16) & 0xff
    if model == 0x106e0:
        low = 2
    elif model == 0x20650:
        low = 3 if t == 90 else 1
    elif model == 0x206a0:
        low = 4 + (t == 85)
    elif model == 0x306a0:
        low = 6 + (t == 105)
    elif model == 0x306c0 or 0x4064f < model <= 0x40651:
        low = 4
    else:
        low = 0
    watts = ((msr_614 & 0x7fff) >> (msr_606 & 0xf)) & 0xff
    high = {37: 0x10, 47: 0x20, 57: 0x30, 15: 0x40}.get(watts, 0)
    return watts, high | low

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('cpuid', 'msr_1a2', 'msr_606', 'msr_614'):
        p.add_argument(name, type=lambda s: int(s, 0))
    a = p.parse_args()
    watts, arg = decode(a.cpuid, a.msr_1a2, a.msr_606, a.msr_614)
    print(f'BIOS power SKU integer: {watts}; predicted BF argument: 0x{arg:02X}')
