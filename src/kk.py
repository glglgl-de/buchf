from bf import Command, Part, Value
import bf

defs = bf.Definer()

def init(cmd):
    """wird beim Import der Datei mit dem Importkommando aufgerufen. Dieses übermittelt dann auch den state."""
    defs.rollout(cmd.state)
    # or defs.init(cmd)

def pr(x):
	print(x)
	return x

def _drauf(state, cmd_text, betrag, karte, konto, betrag2=None):
    yield cmd_text
    if betrag2 is None:
        betrag2 = betrag
    yield Part(konto, -betrag2) # das Angegebene
    # betrag von konto auf Barclay überweisen, Verteilen zwischen den Zielkonten
    rest = betrag
    for kto in [karte + ' alt', karte, karte + ' neu']:
        hierdrauf = -state.konten[kto].value()
        diff = rest - hierdrauf
        if diff.typ == rest.typ and (rest.typ == hierdrauf.typ or hierdrauf.decimal() == 0):
            # kein "Vorzeichenwechsel", aber Abbau
            jetzt = hierdrauf
        else:
            # Vorzeichenwechsel, Betrag war zu viel, nur den Rest nehmen
            jetzt = rest
        yield Part(kto, jetzt)
        rest = rest - jetzt # nicht "-="! Die scheiß Dinger sind mutable.
        if rest.decimal() == 0:
            break
    # Bleibt ein Rest, kommt dieser hier drauf.
    yield Part(karte, rest)

@defs('KK:drauf')
@bf.define_parts
def drauf(state, cmdname, cmd_text, betrag, karte, konto):
    # betrag von konto auf Barclay überweisen, Verteilen zwischen den Zeilkonten
    betrag = bf.Value('S', betrag)
    return _drauf(state, cmd_text, betrag, karte, konto)

@defs('KK:draufA')
@bf.define_parts
def draufA(state, cmdname, cmd_text, karte, konto):
    # alles vom angegebenen Konto auf Barclay überweisen, Verteilen den Zeilkonten
    betrag = state.konten[konto].value()
    return _drauf(state, cmd_text, betrag, karte, konto)

@defs('KK:draufA=')
@bf.define_parts
def draufAgleich(state, cmdname, cmd_text, betrag2, karte, konto):
    # alles vom angegebenen Konto auf Barclay überweisen, Verteilen zwischen den Zeilkonten
    betrag = state.konten[konto].value()
    betrag2 = bf.Value('S', betrag2)
    return _drauf(state, cmd_text, betrag, karte, konto, betrag2)

@defs('KK:Zyklus')
@defs('KK:Zyklus=')
@bf.define_tuples
def drauf(state, cmdname, kto, betrag=None):
    neu = state.konten[kto + " neu"].value()
    if cmdname.endswith("="):
        # gegebener Wert, Default = 0
        alt = Value('H', '0' if betrag is None else betrag)
    else:
        # gegebener "Value" (mit S/H), Default: Z
        alt = 'Z' if betrag is None else betrag
        # Default: Normal-Saldo
        # alt = state.konten[kto].value() if betrag is None else Value('H', betrag)
    # Komponenten:
    yield ('%s alt leer' % kto, Part(kto + ' alt', 'AH')) # sicherstellen, dass leer
    yield ['neuer %s-Zyklus' % kto,
        Part(kto, 'AH'),
        Part(kto + ' alt', alt),  # das dann drauf
        Part(kto + ' neu', -neu),
        Part(kto, neu)
    ]
