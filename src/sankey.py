from bf import Command, XDecimal, Part, Value, CENT
import decimal
import bf
import re

defs = bf.Definer()
init = defs.init

@Command.register('SANKEY')
def sankey(cmd):
    for _ in -cmd.state.mute:
        name = cmd.get(0, "\n")
        for part in cmd.choose_b.condensed_sorted_parts():
            if part.kto != name:
                if part.value.typ == 'S':
                    print('%s [%s] %s' % (part.kto, part.value.value, name))
                else:
                    print('%s [%s] %s' % (name, part.value.value, part.kto))
