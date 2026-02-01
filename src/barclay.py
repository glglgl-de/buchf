from bf import Command, Part, Value, CENT
import bf

defs = bf.Definer()

def init(cmd):
    """wird beim Import der Datei mit dem Importkommando aufgerufen. Dieses übermittelt dann auch den state."""
    defs.rollout(cmd.state)
    # or defs.init(cmd)
    #cmd.state.add_tags('Barclaytest', 'Barclay', 'Barclay alt', 'Barclay neu', 'Barclay:Raten')
    cmd.state.add_tags('Barclaytest', 'Barclay.*')

def _drauf(state, betrag, konto, betrag2=None):
    yield '!_Barclay:drauf'
    if betrag2 is None:
        betrag2 = betrag
    yield Part(konto, -betrag2) # das Angegebene
    # betrag von konto auf Barclay überweisen, Verteilen zwischen den Zielkonten
    rest = betrag
    for kto in ['Barclay alt', 'Barclay', 'Barclay neu']:
        hierdrauf = -state.konten[kto].value()
        diff = rest - hierdrauf
        if diff.typ == rest.typ:
            # kein Vorzeichenwechsel
            jetzt = hierdrauf
        else:
            # kein Vorzeichenwechsel, Betrag war zu viel, nur den Rest nehmen
            jetzt = rest
        yield Part(kto, jetzt)
        rest = rest - jetzt # nicht "-="! Die scheiß Dinger sind mutable.
        if rest.decimal() == 0:
            break
    # Bleibt ein Rest, kommt dieser hier drauf.
    yield Part('Barclay', rest)

@defs('Barclay:drauf')
@bf.define_parts
def drauf(state, cmdname, betrag, konto='Transit'):
    # betrag von konto auf Barclay überweisen, Verteilen zwischen den Zeilkonten
    betrag = bf.Value('S', betrag)
    return _drauf(state, betrag, konto)

@defs('Barclay:draufA')
@bf.define_parts
def draufA(state, cmdname, konto='Transit'):
    # alles vom angegebenen Konto auf Barclay überweisen, Verteilen den Zeilkonten
    betrag = state.konten[konto].value()
    return _drauf(state, betrag, konto)

@defs('Barclay:draufA=')
@bf.define_parts
def draufAgleich(state, cmdname, betrag2, konto='Transit'):
    # alles vom angegebenen Konto auf Barclay überweisen, Verteilen zwischen den Zeilkonten
    betrag = state.konten[konto].value()
    betrag2 = bf.Value('S', betrag2)
    return _drauf(state, betrag, konto, betrag2)

#@defs('Barclay:draufX')
#@bf.define_parts
#def draufX(state, cmdname, *rest):
#    # alles von den angegebenen Konten/Parts auf Barclay überweisen, Verteilen zwischen "alt" und normal

#    Schön wäre, ginge das. Dann ginge 
#    Ultimo !Barclay:draufX	*:Barclay:A	*:DKB:H100 und es wird zusammengewürfelt.
#    Schade, aber passt so.

#    parts = [Part(i) for i in rest]
#    print(parts)
#    print([p.decimal() for p in parts])
#    betrag = state.konten[konto].value()
#    return _drauf(state, betrag, konto)

@defs('Barclay:Zyklus')
@defs('Barclay:Zyklus=')
@bf.define_parts
def drauf(state, cmdname, betrag=None):
    neu = state.konten['Barclay neu'].value()
    if cmdname.endswith("="):
        # gegebener Wert, Default = 0
        alt = Value('H', '0' if betrag is None else betrag)
    else:
        # gegebener "Value" (mit S/H), Default: Z
        alt = 'Z' if betrag is None else betrag
    # Komponenten:
    yield 'neuer Barclay-Zyklus'
    yield 'Barclay:AH'
    yield Part('Barclay alt', alt)
    yield Part('Barclay neu', -neu)
    yield Part('Barclay', neu)

@defs('Barclay:Rate=')
@bf.define_parts
def rate_auf(state, cmdname, ratensaldo, text, *rest):
    """
    "Rest" wird auf Raten gebucht und dort Saldo sichergestellt
    """
    # Komponenten:
    yield text
    yield Part('Barclay:Raten', Value('=H', ratensaldo))
    for x in rest:
        yield Part(x)

@defs('Barclay:Rate')
@bf.define_parts
def rate(state, cmdname, text, *rest):
    """
    "Rest" wird auf Raten gebucht (bzw. umgekehrt, je nach Vorzeichen halt)
    """
    # Komponenten:
    yield text
    yield 'Barclay:Raten:Z'
    for x in rest:
        yield Part(x)

def ratenname(i):
    return "Barclay:Raten:%u" % i

@defs('Barclay:Raten:neu')
@defs('Barclay:Raten:neu_preshift')
@bf.define_parts
def neu(state, cmdname, num_s, text, *parts):
    """
    Betrag wird verteilt
    """

    # Komponenten:
    yield text

    sum = --Value.ZERO
    for part in parts:
        yield part
        sum += Part(part).value

    preshift = cmdname.endswith("_preshift")
    add = 1 if preshift else 0

    num = int(num_s)
    auf = [ratenname(i + add) for i in range(num)]

    rate = (sum.value / num).quantize(CENT)
    rest = sum.value - rate * (num - 1)

    for k, v in zip(auf, [rate] * (num - 1) + [rest]):
        yield Part(k, Value(sum.typ, -v))

@defs('Barclay:Raten:Shift')
@bf.define_parts
def shift(state, cmdname, *parts):
    """
    Raten werden geshiftet: 2 -> 1 -> 0 -> angegebene Parts
    """
    import re
    r = re.compile("Barclay:Raten:(..?)")
    p = [(part, r.match(part.kto.name)) for part in state.total_b.as_parts()]
    mapping = [(part, int(m.group(1)) - 1) for part, m in p if m]
    # mapping is a list of part / new number pairs.

    yield "neue Barclay-Raten fällig stellen / Shift"
    for part, newnum in mapping:
        yield -part
        if newnum >= 0:
            yield Part(ratenname(newnum), part.value)
    for part in parts:
        yield part
