from bf import Command, XDecimal, Part, Value, CENT
import decimal
import bf
import re

defs = bf.Definer()
init = defs.init

@defs('SELL')
@bf.define_parts
def sell(state, cmdname, text, num, acc1, rate1, acc2, rate2, *rest):
    yield '!Erträge'
    yield text
    n = XDecimal(num)
    yield Part(acc1, Value('H', (n * XDecimal(rate1)).quantize(CENT)))
    yield Part(acc2, Value('S', (n * XDecimal(rate2)).quantize(CENT)))
    yield from rest

@defs('SELL4')
@bf.define_parts
def sell4(state, cmdname, text, num, acc1, rate1, *rest):
    yield '!Erträge'
    yield text
    n = XDecimal(num)
    yield Part(acc1, Value('H', (n * XDecimal(rate1)).quantize(CENT)))
    yield from rest

@defs(':+')
@defs(':=')
@bf.define_parts
def langfristiger(state, cmdname, *rest):
    target = cmdname[-1]
    yield ': -> ' + target
    for part in rest:
        # part is a string
        yield part
        p = Part(part)
        a = p.kto
        aa = a[0].replace(":", target) + a[1:]
        yield Part(aa, -p.value)

#@defs('TRKarte')
@bf.define_parts
def TRKarte(state, cmdname, faktor, text, betrag, cbquote='1'):
    # Betrag von := auf :
    # Rundmach von := auf ISIN
    # Cashback von Ertrag auf ISIN
    intvalue = decimal.Decimal('1')
    yield text
    b = XDecimal(betrag).quantize(CENT)
    # 1%, kaufmännisch auf Cent:
    cashback = b * XDecimal(cbquote) / 100
    cb = cashback.quantize(CENT, context=decimal.Context(rounding=decimal.ROUND_HALF_UP))
    # auf nächsten Euro, mit Faktor
    up = (b + 1).quantize(intvalue, context=decimal.Context(rounding=decimal.ROUND_DOWN))
    rd = (up - b) * XDecimal(faktor).quantize(intvalue)
    yield Part(':', Value('S', b))
    yield Part('Erträge', Value('H', cb))
    yield Part('Depot:TR:=', Value('H', b + rd))
    yield Part('Depot:TR:Roundup', Value('S', rd))
    yield Part('Depot:TR:Saveback', Value('S', cb))

#@defs('TRKarte_RS')
@bf.define_parts
def TRKarte_raw(state, cmdname, betrag, roundup, saveback):
    yield 'TR-Kartennutzung'
    b = XDecimal(betrag).quantize(CENT)
    r = XDecimal(roundup).quantize(CENT)
    s = XDecimal(saveback).quantize(CENT)
    yield Part(':', Value('S', b))
    yield Part('Erträge', Value('H', s))
    yield Part('Depot:TR:=', Value('H', b + r))
    yield Part('Depot:TR:Roundup', Value('S', r))
    yield Part('Depot:TR:Saveback', Value('S', s))

#@defs('TRKarte_R')
@bf.define_parts
def TRKarte_raw_r(state, cmdname, betrag, roundup):
    yield 'TR-Kartennutzung'
    b = XDecimal(betrag).quantize(CENT)
    r = XDecimal(roundup).quantize(CENT)
    yield Part(':', Value('S', b))
    yield Part('Depot:TR:=', Value('H', b + r))
    yield Part('Depot:TR:Roundup', Value('S', r))

#@defs('TRRoundup')
#@defs('TRSaveback')
@bf.define_parts
def TR_RU_CB(state, cmdname, isin):
    action = cmdname[2:]
    yield action
    yield Part('Depot:TR:' + action, 'A')
    yield Part('Depot:TR:' + isin, 'Z')

@defs('Stückzins')
@bf.define_parts
def Styckzins(state, cmdname, text, kto, base, interest, days):
    yield '!Erträge'
    yield cmdname + ' ' + text
    value = XDecimal(base) * XDecimal(interest) * XDecimal(days) / 365 / 100
    yield Part(kto, Value('S', value.quantize(CENT)))

@Command.register("Quote")
@Command.register("-Quote")
@Command.register("+Quote")
def quote_cmd(cmd):
    kto1, kto2, wert = cmd.args_tabs
    all = cmd.state.total_b.as_parts().condensed
    #k1 = list(all.filter(lambda i: i.kto == kto1))
    #k2 = list(all.filter(lambda i: i.kto == kto2))
    #assert len(k1) == 1 and len(k2) == 1
    d = all.filter(lambda i: i.kto in (kto1, kto2)).by_name
    v1 = d.get(kto1, Part(kto1, bf.Value.ZERO)).decimal()
    v2 = d.get(kto2, Part(kto2, bf.Value.ZERO)).decimal()

    if cmd.cmd.startswith('+'):
        q = -round(v1 * 100 / v2, 1)
    elif cmd.cmd.startswith('-'):
        q = round(v1 * 100 / v2, 1)
    else:
        q = round(abs(v1 * 100 / v2), 1)
    expected = round(XDecimal(wert), 1)

    if q != expected:
        print("***** quote %s/%s:" % (kto1, kto2), q, "vs", expected)
        raise bf.VerifyMismatch()

@Command.register("%")
def percent_cmd(cmd):
    kto, full, wert = cmd.args_tabs
    all = cmd.state.total_b.as_parts().condensed
    #k1 = list(all.filter(lambda i: i.kto == kto1))
    #k2 = list(all.filter(lambda i: i.kto == kto2))
    #assert len(k1) == 1 and len(k2) == 1
    d = all.filter(lambda i: i.kto == kto).by_name
    val = d.get(kto, bf.Value.ZERO).decimal()

    q = round(abs(val * 100 / XDecimal(full)), 1)
    expected = round(XDecimal(wert), 1)

    if q != expected:
        print("***** %% %s/%s:" % (kto, full), q, "vs", expected)
        raise bf.VerifyMismatch()

@Command.register("%%")
def percent2_cmd(cmd):
    kto, perc, wert = cmd.args_tabs
    all = cmd.state.total_b.as_parts().condensed
    #k1 = list(all.filter(lambda i: i.kto == kto1))
    #k2 = list(all.filter(lambda i: i.kto == kto2))
    #assert len(k1) == 1 and len(k2) == 1
    d = all.filter(lambda i: i.kto == kto).by_name
    val = d.get(kto, bf.Value.ZERO).decimal()

    v = round(abs(val * XDecimal(perc) / 100), 2)
    expected = XDecimal(wert)

    if v != expected:
        print("***** %%%% %s/%s:" % (kto, val), v, "vs", expected)
        raise bf.VerifyMismatch()

@defs('tag2kto')
@bf.define_tuples
def tag2kto(state, cmdname, regex):
    r = re.compile(regex)
    tagnames = [i for i in state.tags.keys() if r.match(i)]
    print(tagnames)
    for tag in tagnames:
        parts = tuple(-part for part in state.apply_tag(tag, state.total_b.as_parts().condensed))
        yield('tag2kto %s' % tag, Part(tag, 'Z')) + parts
