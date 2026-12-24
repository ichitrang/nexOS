#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import pathlib, re, sys
def parse(p):
    result = {}
    for line in pathlib.Path(p).read_text().splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=",1); result[key] = value
        else:
            m = re.fullmatch(r"# (CONFIG_\w+) is not set", line)
            if m: result[m[1]] = "n"
    return result
actual, required = map(parse, sys.argv[1:])
# Dependencies and hidden symbols may be selected automatically; only fail on
# essential requirements. The complete config remains in out/kernel-build.
errors = [(k,v,actual.get(k,"n")) for k,v in required.items() if actual.get(k, '""' if v == '""' else "n") != v]
for k,v,a in errors: print(f"Config mismatch {k}: requested {v}; got {a}",file=sys.stderr)
if errors: sys.exit(1)
print(f"Verified {len(required)} kernel config requirements.")
