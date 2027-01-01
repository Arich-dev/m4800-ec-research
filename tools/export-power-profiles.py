"""Extract and decode M4800 EC A14 power-policy table, offline; no hardware I/O."""
import argparse, csv, hashlib, struct
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('firmware',type=Path)
p.add_argument('--out',type=Path,default=Path('power-profiles.csv'))
a=p.parse_args()
rom=a.firmware.read_bytes()
expected='a3646d0a9ed1e28b5d28dce53d116764aa5b4131317806b5e95c9be725d27061'
if hashlib.sha256(rom).hexdigest()!=expected: raise SystemExit('Not the verified A14 image; offsets may differ.')
adapter=struct.unpack_from('<18I',rom,0x23c9c)
secondary=struct.unpack_from('<10I',rom,0x23ce4)
with a.out.open('w',newline='') as f:
 w=csv.writer(f)
 w.writerow(['bf_profile','variant','rom_offset','adapter_class','secondary_class','adapter_watts_key','secondary_key','pl1_raw','pl2_raw','pl3_raw_candidate','iccmax_raw'])
 for profile in range(3):
  for variant in range(2):
   off=struct.unpack_from('<I',rom,0x22db4+8*profile+4*variant)[0]
   for i in range(128):
    pos=off+6*i
    row=rom[pos:pos+6]
    if len(row)!=6: raise ValueError('truncated table')
    if row[:3]==b'\0\0\0': break
    c,s,*limits=row
    w.writerow([profile,variant,f'0x{pos:x}',c,s,adapter[c],secondary[s],*limits])
   else: raise ValueError('unterminated table')
