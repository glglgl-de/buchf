from bf import Command, Decimal, Part, Value
import bf

defs = bf.Definer()
init = defs.init

@defs("repeat")
@bf.define_tuples
def repeat(state, cmdname, num, *rest):
    for i in range(int(num)):
        yield rest

@Command.register("CHAIN")
def chain_cmd(cmd):
    name = cmd.args_tabs[0]
    targets = cmd.args_tabs[1:]

    with bf.defining(cmd.state) as my_defs:
        @my_defs(name)
        @bf.define_tuples
        def inner_chain(state, cmdname, *rest):
            for target in targets:
                yield ("!" + target,) + rest
        # TODO: inner_chain could be renamed somehow?

def pipejoin(*a):
    return '|'.join([''] + [i for i in a if i is not None])

def unpipe(state, kto, m, text=None):
    skip = m.group(3)
    span = m.group(4)
    newkto_base = m.group(5)
    if skip is None:
        skipno = 0
    else:
        skipno = int(skip)
    if skipno > 1:
        newskip = str(skipno - 1)
    else:
        newskip = None
    if skipno == 0:
        # |2|foo, |foo
        if span is None or span == '':
            # |foo
            spanno = 0
        else:
            # |2|foo
            spanno = int(span)
        if spanno > 1:
            newspan = str(spanno - 1)
        else:
            newspan = None
        if spanno == 0:
            return [newkto_base + ':Z']
        else:
            betrag = state.konten[kto].value()
            frac = betrag.decimal() * 1 / (spanno + 1)
            newkto = pipejoin(newspan, newkto_base)
            return [newkto + ':Z', newkto_base + ':S' + str(frac.quantize(bf.CENT))]
    else:
        newkto = pipejoin(newskip, span, newkto_base)
        # special case:
        if newskip == '1' is None and (span == '' or span == '0'):
            newkto = pipejoin(newkto_base)
        return [newkto + ':Z']

@defs("||")
@bf.define_tuples
def all_pipe(state, cmdname, text=None):
    """
    |2|2|foo:H200
    |1|2|foo:H200
    |2|foo:H200
    |1|foo:H100	foo:H100
    foo:H100	foo:H100
    """
    import re
    # Simple form: |, ||, ||| etc.
    r_simple = re.compile(r'\|(\|+[^|]*)')
    r = re.compile(r'\|(((\d+)\|)?(\d*)\|)?(.*)')
    for kto in list(state.konten): # list() in order to prevent change during iteration
        t = text or kto
        m_simple = r_simple.match(kto)
        if m_simple:
             newkto = m_simple.group(1)
             yield (t, kto + ':A', newkto + ':Z')
        else:
            m = r.match(kto)
            if m: # and (not extra or m.group(1) == extra):
                yield (t, kto + ':A') + tuple(unpipe(state, kto, m, text=text))

@defs("?!")
@bf.define_tuples
def ausruffrag(state, cmdname, text=None):
    import re
    r = re.compile(r'!(.*)')
    extra = cmdname[:-1]
    for kto in list(state.konten): # list() in order to prevent change during iteration
        m = r.match(kto)
        if m: # and (not extra or m.group(1) == extra):
            newkto = extra + m.group(1)
            t = text or (extra + kto)
            yield (t, kto + ':A', newkto + ':Z')

@defs("*!")
@defs("~!")
@defs("~~!")
@defs("~~~!")
@defs(":~!")
@defs(":~~!")
@defs(":~~~!")
@bf.define_tuples
def star(state, cmdname, *stickies):
    import re
    r = re.compile(r'(.*):(.*)')
    if cmdname[0] == ":":
        only_sticky = True
        extra = cmdname[1:-1]
        prefix = extra
    else:
        only_sticky = False
        extra = cmdname[:-1]
        prefix = extra + extra[0]
    # extra: das im Command-Namen
    # prefix: prefix before ":" im Konto
    if not only_sticky:
        for kto in list(state.konten): # list() in order to prevent change during iteration
            auf = None
            if extra:
                away = extra + ":"
                if kto.startswith(away):
                    auf = kto[len(away):]
            else:
                m = r.match(kto)
                if m and (not extra or m.group(1) == extra):
                    auf = m.group(2)
            if auf:
                t = kto + " auf " + auf
                yield (t, kto + ':A', auf + ':Z')
    for sticky in stickies:
        part1 = Part(sticky)
        newkto = prefix + ":" + part1.kto
        part2 = Part(newkto, -part1.value)
        text = prefix + " " + part1.kto
        yield (text, part1, part2)

@defs("verteil")
@defs("verteile")
@defs("verteilen")
@defs("verteilA")
@defs("verteileA")
@defs("verteilenA")
@defs("verteilA=")
@defs("verteileA=")
@defs("verteilenA=")
@bf.define_parts
def coalesce(state, cmdname, text, *args):
    betrag2 = None
    if cmdname.endswith("A="):
        quelle = Part(args[0])
        betrag = -state.konten[quelle.kto].value()
        konten = args[1:]
    elif cmdname.endswith("A"):
        betrag = -state.konten[args[0]].value()
        quelle = Part(args[0], betrag)
        konten = args[1:]
    else:
        quelle = Part(args[0])
        betrag = quelle.value
        konten = args[1:]

    yield text
    yield quelle
    left = -betrag # das zu Verteilende, vorzeichengetreu

    lastkto = konten[-1]
    for now in konten[:-1]:
        n = state.konten[now].value()
        if n.decimal() < 0 < left.decimal() or n.decimal() > 0 > left.decimal(): # opposite directions:
            amount = left.copy()
            if abs(amount.decimal()) > abs(n.decimal()):
                amount = -n
            yield Part(now, amount)
            left -= amount
    yield Part(lastkto, left)

def rex_values(rex, state):
    import re
    r = re.compile(rex)
    for kto in state.konten:
        m = r.match(kto)
        if m:
            yield state.konten[kto].value()

def tag_values(tag, state):
    for part in state.apply_tag(tag, state.total_b.as_parts().condensed):
        yield part.value

@Command.register("SUM")
def sum_cmd(cmd):
    if len(cmd.args_tabs) < 3:
        rex_tag, wert = cmd.args_tabs
        s = bf.Value.ZERO
    else:
        rex_tag, add, wert = cmd.args_tabs
        s = bf.Value("S", add)
    if cmd.starred:
        values = tag_values(rex_tag, cmd.state)
    else:
        values = rex_values(rex_tag, cmd.state)
    for value in values:
        s = s + value
    if s != bf.Value(wert):
        print("***** %% %s:" % rex_tag, s, "vs", wert)
        raise bf.VerifyMismatch()

if __name__ == '__main__':
    pass
    # tests?
    # test all pipe?
