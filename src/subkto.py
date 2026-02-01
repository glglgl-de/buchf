from bf import Command, Part
import bf

defs = bf.Definer()
init = defs.init

class Looper(object):
    def __iter__(self):
        self.flag = True
        while flag:
            self.flag = False
            yield self # might set the flag to True again
    def __call__(self):
        self.flag = True

def helper(state, arg=None, break_after_first=False):
    while True:
        parts = list(state.total_b.as_parts().condensed)
        if arg:
            parts = [p for p in parts if str(p).startswith(arg + ":")]
        candidates = []
        # Store the parts whose Konto name has at least a ":" 
        for p in parts:
            n = str(p.kto).count(":")
            if n < 1:
                continue
            while len(candidates) < n:
                candidates.append([])
            candidates[n - 1].append(p)
        while candidates and not candidates[-1]:
            candidates.pop(-1)
        if not candidates:
            break
        # Take the ones with the highest number of ":"s.
        # They might create new accounts with less ":"s, so the main loop of this function re-acquires the candidates over and over again.
        # (They must be kept, however.)
        c = candidates.pop(-1)
        d = {}
        for i in c:
            a, b = str(i.kto).rsplit(":", 1)
            d.setdefault(a, []).append(b)
        for k, v in d.items():
            parts = [Part(k, "Z")] + [Part(k + ":" + i, "A") for i in v]
            yield k, parts
        if break_after_first:
            break

@defs(":")
@bf.define_tuples
def fold_def(state, cmdname, arg=None):
    tup = lambda *a: a
    for k, parts in helper(state, arg):
        yield tup("fold " + k + ":*", *parts)

@Command.register(":")
def subkonto_fold(cmd):
    arg, = cmd.args_tabs or [None]
    for k, parts in helper(cmd.state, arg):
        buchung = bf.Buchung(cmd.state.total_b.datum, "fold " + k + ":*", *parts)
        cmd.state.buch(buchung)

@defs(":1")
@bf.define_tuples
def fold_def(state, cmdname, arg=None):
    tup = lambda *a: a
    for k, parts in helper(state, arg, break_after_first=True):
        yield tup("fold " + k + ":*", *parts)

@Command.register(":1")
def subkonto_fold(cmd):
    arg, = cmd.args_tabs or [None]
    for k, parts in helper(cmd.state, arg, break_after_first=True):
        buchung = bf.Buchung(cmd.state.total_b.datum, "fold " + k + ":*", *parts)
        cmd.state.buch(buchung)
