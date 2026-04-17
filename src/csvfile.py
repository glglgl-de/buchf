from bf import Command, XDecimal, Part, Value, CENT, print_to
import decimal
import bf
import re
import urllib.parse
import itertools

defs = bf.Definer()
init = defs.init

def part_str(p):
    return (("G" if str(p.kto).startswith("=") else "") + str(p.kto)) if p else "", str(p.value.value).replace(".",",") if p else ""

def outrows(buchung):
    b = buchung
    parts = list(b.condensed_sorted_parts())
    parts_s = [p for p in parts if p.value.typ[0] == 'S']
    parts_h = [p for p in parts if p.value.typ[0] == 'H']
    assert len(parts) == len(parts_s) + len(parts_h)
    first = (b.datum, b.text)
    then = ("",) * len(first)
    for s, h in itertools.zip_longest(parts_s, parts_h):
        yield first + part_str(s) + part_str(h)
        first = then

def mkcsv(*row):
     return ";".join('"' + str(i) + '"' for i in row)

def csv_hook(state):
    for _ in -state.mute:
        for row in outrows(state.last_b):
            print("#CSV", mkcsv(*row), file=state.outfile)
 
