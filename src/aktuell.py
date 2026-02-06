from bf import Command, Part, Value, CENT, Decimal, XDecimal, DecimalZERO
import bf

import decimal
import functools

defs = bf.Definer()
init = defs.init

#def _gehaltsprognose(add=0, *a):
#	return (Part('DKB', Value('S', (XDecimal(a[1]) * (Decimal('10.9') - Decimal('.25') * XDecimal(a[2])) + add).quantize(CENT))),)
#def gehaltsprognose0(*a):
#	return _gehaltsprognose(0, *a)
#def gehaltsprognose(*a):
#	return _gehaltsprognose(Decimal('1409.3'), *a)
def gehaltsprognose(state, *a):
    full = XDecimal('2725,39')
    std, perc = tuple(XDecimal(i) for i in a[1:3])
    ratio = std / XDecimal("173.333333333333")
    none = full * perc / 100
    if std <= 0: # -> Fehlstunden. 0 tatsächliche Stunden ist hoffentlich selten.
        ratio = ratio + 1
    value = full * ratio + none * (1 - ratio)
    print(value)
    return (Part('DKB', Value('S', value.quantize(CENT))),)

# ################ #
# "Monatsprognose: #
# ################ #

def _ultimo(day):
    import datetime
    DAY = datetime.timedelta(days=1)
    first_day = day.replace(day=1)
    first_next_month = (first_day + 35 * DAY).replace(day=1)
    ultimo = first_next_month - DAY
    return ultimo

class CurrentDays:
    def __init__(self, ultimo, strict=False):
        import datetime
        try:
            state_ultimo = datetime.datetime.strptime(ultimo, "%Y%m%d").date()
        except Exception as e:
            errmsg = str(e)
            assert 'day is out of range for month' not in errmsg, errmsg + " (" + state.ultimo + ")"
            # unconverted data remains: 6
            # unconverted data remains: x
            # other format error?
            state_ultimo = None
        try:
            import os
            d = int(os.environ['D'])
        except:
            d = 0

        current_days = 0 # default

        if state_ultimo: # then use it. It is maybe the current month?
            # check ultimo, if given, is actually last of its month
            assert state_ultimo == _ultimo(state_ultimo), "Ultimo is set wrong %s <- %s" % (state_ultimo, _ultimo(state_ultimo))

            today = datetime.date.today()
            if state_ultimo == _ultimo(today): # current month?
                current_days = today.day

        # stricter: prevent any going back in time
        if strict and d < 0:
            d = 0

        current_days += d

        # applies only to non-strict:
        # go back to the state of the month
        if current_days < 0:
            current_days = 0

        self.current_days = current_days
        self.state_ultimo = state_ultimo

    def limit_ultimo(self, day):
        # number of days cannot be exceeded:
        if self.state_ultimo and day > self.state_ultimo.day:
            return self.state_ultimo.day
        else:
            return day

def tage_ab(state, name, konto, start_day_s, *a):
    current_days_mgr = CurrentDays(state.ultimo, strict=False)
    start_day = int(XDecimal(start_day_s))
    #last_day = current_days_mgr.limit_ultimo(start_day + len(a) - 1)
    #days = last_day - start_day + 1

    start_offset = current_days_mgr.current_days - start_day + 1 # + 1, weil an dem Tag soll das 1. schon weg sein.
    if start_offset < 0:
        aa = a[:]
    else:
        aa = a[start_offset:]
    s = sum((XDecimal(i) for i in aa), DecimalZERO)
#    print(current_days_mgr.current_days, start_day, last_day, days, start_offset, a, aa, s)
    yield Part(konto, Value('S', s.quantize(CENT)))

# geht noch net:
def tage_ab_2(state, name, konto, start_day_s, *a):
    current_days_mgr = CurrentDays(state.ultimo, strict=False)
    start_day = int(XDecimal(start_day_s))
    #last_day = current_days_mgr.limit_ultimo(start_day + len(a) - 1)
    #days = last_day - start_day + 1

    start_offset = current_days_mgr.current_days - start_day + 1 # + 1, weil an dem Tag soll das 1. schon weg sein.
    if start_offset < 0:
        aa = a[:]
        past = []
    else:
        aa = a[start_offset:]
        past = a[:start_offset]
    s = sum((XDecimal(i) for i in aa), DecimalZERO)
    s2 = sum((XDecimal(i) for i in past), DecimalZERO)
#    print(current_days_mgr.current_days, start_day, last_day, days, start_offset, a, aa, s)
    yield Part(konto, Value('S', s.quantize(CENT)))
    yield Part(konto2, Value('S', s2.quantize(CENT)))

def monatsprognose(state, name, konto, *a):
    #print(name, a)
    align = len(a) // 2 * 2
    single_end = a[align:]
    pairs = a[:align]
    amounts = pairs[::2]
    days = pairs[1::2]

    if single_end and single_end[0]:
        #print(single_end)
        offset = XDecimal(single_end[0])
    else:
        offset = DecimalZERO

    current_days_mgr = CurrentDays(state.ultimo, strict=False)
    current_days = current_days_mgr.current_days

    for per_day_s, total_days_s in zip(amounts, days):
        per_day = XDecimal(per_day_s)
        total_days = current_days_mgr.limit_ultimo(XDecimal(total_days_s))

        if total_days != 0 and current_days <= total_days:
            yield Part(konto, Value('S', (per_day * (total_days - current_days)).quantize(CENT)))
    yield Part(konto, Value('S', offset.quantize(CENT)))

def monatsprognose3(state, name, konto, *a):
    #print(name, a)
    align = len(a) // 3 * 3
    uneven_end = a[align:]
    threes = a[:align]
    amounts = threes[::3]
    days_start = threes[1::3]
    days_end = threes[2::3]

    # uneven_end: evtl. mit Leerstrings?
    offset = sum((XDecimal(i) for i in uneven_end if i), DecimalZERO)

    current_days_mgr = CurrentDays(state.ultimo, strict=False)
    current_days = current_days_mgr.current_days

    for per_day_s, start_day_s, end_day_s in zip(amounts, days_start, days_end):
        per_day = XDecimal(per_day_s)
        start_day = int(XDecimal(start_day_s))
        end_day = current_days_mgr.limit_ultimo(XDecimal(end_day_s))

        if end_day != 0 and current_days <= end_day:
            if current_days < start_day - 1:
                days = end_day - start_day + 1
            else:
                days = end_day - current_days
            yield Part(konto, Value('S', (per_day * max(days, 0)).quantize(CENT)))
    yield Part(konto, Value('S', offset.quantize(CENT)))

def monatsprognose3_2(state, name, konto, konto2, *a):
    #print(name, a)
    align = len(a) // 3 * 3
    uneven_end = a[align:]
    threes = a[:align]
    amounts = threes[::3]
    days_start = threes[1::3]
    days_end = threes[2::3]

    # uneven_end: evtl. mit Leerstrings?
    # erster Wert: "noch zu verbrauchen". zweiter Wert: "bereits verbraucht". Beide positiv.
    uneven_values = [XDecimal(i) for i in uneven_end if i]
    offset = sum(uneven_values, DecimalZERO)

    current_days_mgr = CurrentDays(state.ultimo, strict=False)
    current_days = current_days_mgr.current_days

    for per_day_s, start_day_s, end_day_s in zip(amounts, days_start, days_end):
        per_day = XDecimal(per_day_s)
        start_day = int(XDecimal(start_day_s))
        end_day = current_days_mgr.limit_ultimo(XDecimal(end_day_s))

        if end_day != 0 and current_days <= end_day:
            if current_days < start_day - 1:
                days = end_day - start_day + 1
                off_days = 0
            else:
                days = end_day - current_days
                off_days = current_days - start_day + 1
            yield Part(konto, Value('S', (per_day * max(days, 0)).quantize(CENT)))
        else:
            off_days = end_day - start_day + 1
        # von konto auf konto2:
        yield Part(konto, Value('S', (per_day * max(off_days, 0)).quantize(CENT)))
        yield Part(konto2, Value('H', (per_day * max(off_days, 0)).quantize(CENT)))
    yield Part(konto, Value('S', offset.quantize(CENT)))
    if len(uneven_values) > 1:
        yield Part(konto2, Value('H', uneven_values[1].quantize(CENT)))

#@defs('Vorrat')
#@bf.define_tuples,
def vorrat(state, callname, name, a, b='1', c='0'):
    return [Part(callname + ":" + name, Value('H', (XDecimal(a) * XDecimal(b) + XDecimal(c)).quantize(CENT)))]

def reserviert(state, callname, name, a, b='1', c='0'):
    return [Part(callname + ":" + name, Value('S', (XDecimal(a) * XDecimal(b) + XDecimal(c)).quantize(CENT)))]

def afa_fix(state, callname, name, a, b='1', c='0'):
    return [Part("AfA:" + name, Value('H', (XDecimal(a) * XDecimal(b) + XDecimal(c)).quantize(Decimal(1))))]

def months(tdelta):
    return int(round(tdelta.days / 365.25 * 12))

def afa_helper(a, part, full, dd, ee):
    if part > full:
        part = full
    aa = a * (part - dd) / full + ee
    if (a > 0 and aa < 0) or (a < 0 and aa > 0): # changed sign
        aa = DecimalZERO
    return aa

def afa(state, callname, name, s_a, s_b, s_c, s_d='0', s_e='0'):
    import datetime
    # aufzuteilender Betrag:
    a = XDecimal(s_a)
    # erster Monat:
    b = datetime.datetime.strptime(s_b, "%Y%m").date()
    # letzter Monat:
    c = _ultimo(datetime.datetime.strptime(s_c, "%Y%m").date())
    # Monatsdelta: +1 = 1 Monat weiter
    d = XDecimal(s_d)
    # Betragsdelta: -1 = 1 € extra abgebaut bzw. 1 € weniger.
    e = XDecimal(s_e)
    u = datetime.datetime.strptime(state.ultimo, "%Y%m%d").date()

    d_n = d if d < 0 else 0
    e_p = e if e > 0 else 0
    #dd, ee = d_n, e_p
    #dd, ee = d, e
    try:
        # Wenn M gegeben wird und != 0, gehen nur Monatsschritte und Betragoffsets in die "günstige" Richtung, außer es startet mit '*'.
        import os
        m_s = os.environ['M']
        star = m_s.startswith("*")
        m = int(m_s[1 if star else 0:])
        if m > 0 and not star:
            dd, ee = d_n, e_p
        elif m < 0 and not star:
            dd, ee = d_p, e_n
        else:
            dd, ee = d, e
    except:
        m = 0
        dd, ee = d, e

    aa = afa_helper(a, months(c - u) - m, months(c - b), dd, ee)

    #print(a, b, c, u, aa.quantize(CENT / 100), aa.quantize(Decimal(1)), months(c - u), months(c - b))
    return [Part(callname + ":" + name, Value('H', aa.quantize(Decimal(1))))]

def afa_n(state, callname, name, s_a, s_b, s_c, s_d='0', s_e='0'):
    import datetime
    # aufzuteilender Betrag:
    a = XDecimal(s_a)
    # erster Monat:
    b = datetime.datetime.strptime(s_b, "%Y%m").date()
    # Anzahl Monate:
    c = XDecimal(s_c)
    # Monatsdelta: +1 = 1 Monat weiter
    d = XDecimal(s_d)
    # Betragsdelta: -1 = 1 € extra abgebaut bzw. 1 € weniger.
    e = XDecimal(s_e)
    u = datetime.datetime.strptime(state.ultimo, "%Y%m%d").date()

    d_n = d if d < 0 else 0
    e_p = e if e > 0 else 0
    #dd, ee = d_n, e_p
    #dd, ee = d, e
    try:
        # Wenn M gegeben wird und != 0, gehen nur Monatsschritte und Betragoffsets in die "günstige" Richtung, außer es startet mit '*'.
        import os
        m_s = os.environ['M']
        star = m_s.startswith("*")
        m = int(m_s[1 if star else 0:])
        if m > 0 and not star:
            dd, ee = d_n, e_p
        elif m < 0 and not star:
            dd, ee = d_p, e_n
        else:
            dd, ee = d, e
    except:
        m = 0
        dd, ee = d, e

    aa = afa_helper(a, c - months(u - b) - m, c, dd, ee)

    #print(a, b, c, u, aa.quantize(CENT / 100), aa.quantize(Decimal(1)), months(c - u), months(c - b))
    return [Part("AfA:" + name, Value('H', aa.quantize(Decimal(1))))]

@Command.register("RANGE")
def range_cmd(cmd):
    kto = cmd.args_tabs[0]
    lower = cmd.args_tabs[1]
    upper, = cmd.args_tabs[2:]

    all = cmd.state.total_b.as_parts().condensed
    d = all.filter(lambda i: i.kto == kto).by_name
    val = d.get(kto, Part(kto, bf.Value.ZERO)).value # .decimal()
    a = Value(lower)
    b = Value(upper)
    da = a.decimal()
    db = b.decimal()
    dv = val.decimal()
    if da <= dv <= db or db <= dv <= da:
        print("%r %r %r" % (a, val, b))
    else:
        print("***** %r %r %r" % (a, val, b))
        raise bf.VerifyMismatch()

@Command.register("RANGE_SUM")
def range_sum_cmd(cmd):
    rex_tag = cmd.args_tabs[0]
    lower = cmd.args_tabs[1]
    upper, = cmd.args_tabs[2:]

    if cmd.starred:
        from misc import tag_values
        values = tag_values(rex_tag, cmd.state)
    else:
        from misc import rex_values
        values = rex_values(rex_tag, cmd.state)
    val = bf.Value.ZERO
    for value in values:
        val = val + value

    a = Value(lower)
    b = Value(upper)
    da = a.decimal()
    db = b.decimal()
    dv = val.decimal()
    if da <= dv <= db or db <= dv <= da:
        print("%r %r %r" % (a, val, b))
    else:
        print("***** %r %r %r" % (a, val, b))
        raise bf.VerifyMismatch()
