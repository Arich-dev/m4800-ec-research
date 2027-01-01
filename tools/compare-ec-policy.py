"""Verify matching M4800 EC policy slices across known A11/A14 images; offline."""
import argparse
import hashlib
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('ec_a11', type=Path)
p.add_argument('ec_a14', type=Path)
a = p.parse_args()
old, new = a.ec_a11.read_bytes(), a.ec_a14.read_bytes()
for data, expected in ((old, '3585b43ed9b12d302db6c12c213f236e17fcf06acdc0d3993cc06224e6f3b2c2'),
                       (new, 'a3646d0a9ed1e28b5d28dce53d116764aa5b4131317806b5e95c9be725d27061')):
    if hashlib.sha256(data).hexdigest() != expected:
        p.error('Unknown firmware revision; expected exact EC A11 and A14 hashes.')
for label, x, y, n in [('37 W rows', 0x22884, 0x2293c, 104),
                        ('47 W rows', 0x22a24, 0x22adc, 104),
                        ('57 W rows', 0x22bc4, 0x22c7c, 104),
                        ('adapter thresholds', 0x23c30, 0x23c9c, 72),
                        ('battery thresholds', 0x23c78, 0x23ce4, 40),
                        ('derating instruction body', 0xd7a4, 0xd7d4, 60)]:
    if old[x:x+n] != new[y:y+n]:
        raise SystemExit(f'MISMATCH: {label}')
    print(f'MATCH {label}: {n} bytes, A11 {x:#x}, A14 {y:#x}')
