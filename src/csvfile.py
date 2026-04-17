from bf import Command, XDecimal, Part, Value, CENT, print_to
import decimal
import bf
import re
import urllib.parse
import itertools

defs = bf.Definer()
init = defs.init

#@Command.register('CSV')
def csv(cmd):
    for _ in +cmd.state.mute:
        return
    # total merge over all accounts:
    mrg = Konto()
    file = cmd.state.outfile
    if cmd.starred and isinstance(file, Tee):
        # starred CSV only prints to file, but not to stdout.
        file = file.file
    with print_to(file=file) as myprint:
        #cmd.state.
        for k, v in sorted(cmd.state.konten.items()): # sort by name
            if not v.empty():
                # omit these which have been created,
                # but then not used due to an empty booking
                myprint()
                myprint(k)
                for p, bu in v:
                    myprint("\t".join(str(i) for i in (bu.datum, bu.text, p)))
                myprint(v, "=", v.decimal())
                mrg.merge(v)
        myprint("M", mrg.fullstr())

def part_str(p):
    return (("G" if str(p.kto).startswith("=") else "") + str(p.kto)) if p else "", str(p.value.value).replace(".",",") if p else ""

def outrows(buchung):
    b = buchung
    parts = list(b.condensed_sorted_parts())
    print(parts)
    parts_s = [p for p in parts if p.value.typ[0] == 'S']
    parts_h = [p for p in parts if p.value.typ[0] == 'H']
    assert len(parts) == len(parts_s) + len(parts_h)
    first = (b.datum, b.text)
    then = ("",) * len(first)
    for s, h in itertools.zip_longest(parts_s, parts_h):
        yield first + part_str(s) + part_str(h)
        first = then
    #datum_text = ["\t".join(str(i) for i in (self.datum, self.text))]
    #return "\n\t".join(map(str, datum_text + parts))

def mkcsv(*row):
     return ";".join('"' + str(i) + '"' for i in row)

def csv_hook(state):
    for _ in -state.mute:
        for row in outrows(state.last_b):
            print("#CSV", mkcsv(*row), file=state.outfile)
 
