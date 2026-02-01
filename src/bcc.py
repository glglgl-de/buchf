from bf import Command, Decimal, Part, Value
import bf

defs = bf.Definer()
init = defs.init

def betrag(num, count):
    """num: Bezeichner der BCC-Karte, z. B. 55 oder 70
    count: Anzahl der Löcher; jedes reduziert den Wert der Karte um 10% des Nennwertes"""
    return str((Decimal("11.00") - Decimal(count)) * Decimal(num) / 10)

def value(num, count):
    return Value('S', betrag(num, count))

#@defs('BCCtest')
@defs('BCCTest')
@bf.define_tuples
def bcctest(state, cmdname, num, count):
    yield (cmdname + num,
        Part("Gutscheine:BCC" + num, value(num, count)),
        Part("Gutscheine:BCC" + num, 'AS'))

@Command.register("BCCTest")
@Command.register("BCCtest")
def bcctest_cmd(cmd):
    num = cmd.args_tabs[0]
    count = cmd.args_tabs[1]
    ktoname = 'Gutscheine:BCC' + num
    expected = bf.Part(ktoname, value(num, count))

    #b = cmd.state.total_b.condensed_parts()
    #corresponding = [i for i in b if i.kto == ktoname]
    corresponding = list(cmd.state.total_b.as_parts().condensed.filter(lambda i: i.kto == ktoname))
    if len(corresponding) != 1:
        # No corresponding.
        ref = bf.Part(ktoname, 'S0')
    else:
        ref = corresponding[0]
    if expected != ref:
        print("*****", ref, "vs", expected)
        raise bf.VerifyMismatch()
