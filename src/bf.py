from __future__ import print_function

from sys import stdout, stderr

from decimal import Decimal, DefaultContext, setcontext, ROUND_HALF_UP

from contextlib import contextmanager
from functools import wraps, total_ordering

import re

RE_BRACKETS = re.compile('\[(.*)\]')
RE_TAG  = re.compile('<(.*)>')
RE_CURLY = re.compile('\$\{(.*?)\}')
RE_POSITIONAL = re.compile('\$(.)')
RE_DATUM = re.compile('([^\d\[]+)(\[(.*?)\])?(.*)')

CENT = Decimal('0.01') # for .quantize(CENT)
DecimalZERO = Decimal("0.00")
XDecimal = lambda v: Decimal(v.replace(",", ".")) + DecimalZERO

BFContext = DefaultContext.copy()
BFContext.rounding = ROUND_HALF_UP
setcontext(BFContext)

def apply(method, *a, **k):
    # Call a method and return its self.
    # Useful for e.g. list.append etc.
    method(*a, **k)
    return method.__self__
    return method.im_self

@contextmanager
def print_to(file):
    """Creates a print function"""
    @wraps(print)
    def f(*a, **k):
        k.setdefault('file', file)
        return print(*a, **k)
    yield f

class Tee(object):
    def __init__(self, file):
        self.file = file
        self.stdout = stdout
    def close(self):
        self.file.close()
    def write(self, data):
        self.file.write(data)
        self.stdout.write(data)
    def flush(self):
        self.file.flush()
    def __enter__(self):
        self.file.__enter__()
        return self
    def __exit__(self, *x):
        return self.file.__exit__()

class Value(object):
    def __init__(self, typ=None, val=None):
        if val is None:
            if typ is None:
                self.value = DecimalZERO
                self.typ = 'S'
                return
            val = typ
        else:
            val = typ + str(val) # for now. Would maybe cleaner to retain the val if it is a Decimal?
        if val[0] in 'SH':
            self.typ = val[0] # S, H
            valstr = val[1:]
            if valstr and valstr != 'None':
                self.value = XDecimal(valstr)
            else:
                self.value = None
        elif val[:2] in ('=S', '=H'):
            self.typ = val[:2] # =S, =H
            valstr = val[2:]
            if valstr and valstr != 'None':
                self.value = XDecimal(valstr)
            else:
                self.value = None
        elif val.strip("=")[0] in 'AZ0':
            self.typ = val # A, Z, AS, AH, optionally prefixed with "=" for easing DEFINEs
            self.value = None
        else:
            raise RuntimeError("type not S, H, A, Z, =, 0", val)
    def decimal(self):
        return self.value * (1 if self.typ == 'S' or self.typ == '=S' else -1)
    #def __bool__(self):
    #    return self.value != 0
    #__nonzero__ = __bool__
    def __str__(self):
        # essentially, adjust type if value is negative
        if self.value is None:
            return self.typ
        if not self.value: # = 0
            return self.typ + str(self.value)
        # now, adjust the type
        value = self.decimal()
        typ = 'S' if value > 0 else 'H'
        return (self.typ[0] if self.typ[0] == '=' else '') + typ + str(abs(value))
    def __repr__(self):
        return 'Value(%r)' % str(self)
    def copy(self):
        newone = type(self)(str(self))
        return newone
    def _replace(self, value):
        self.typ = 'S' if value > 0 else 'H'
        self.value = abs(value)
    def __iadd__(self, other):
        if other.value is not None:
            if self.typ == other.typ:
                self.value += other.value
            else:
                self.value -= other.value
                if self.value < 0:
                    self.typ = other.typ
                    self.value = -self.value
        return self
    def __isub__(self, other):
        self += -other
        return self
    def __neg__(self):
        ret = self.copy()
        ret._replace(-ret.decimal())
        return ret
    def __add__(self, other):
        newone = self.copy()
        if other.value is not None:
            newone += other
        return newone
    def __sub__(self, other):
        newone = self.copy()
        if other.value is not None:
            newone -= other
        return newone
#    def __lt__(self, other):
#        return abs(self.decimal()) < abs(other.decimal())
    def __eq__(self, other):
        return self.decimal() == other.decimal()
    def __ne__(self, other):
        return other is None or self.decimal() != other.decimal()
    def absolute_sort_key(self):
        # order S before H
        return abs(self.decimal()) - Decimal(ord(self.typ) * 1E-10)
Value.ZERO = Value()

#from functools import total_ordering
#@total_ordering
class Part(object):
    # constructed while reading
    linked = False
    def __init__(self, *a):
        if not a:
            self.kto = None
            self.value = Value()
        elif len(a) == 1:
            self.kto, val = a[0].rsplit(":", 1)
            self.value = Value(val)
        else:
            self.kto, val = a
            if isinstance(val, Value):
                self.value = val
            else:
                self.value = Value(str(val))
    def decimal(self):
        return self.value.decimal()
    #def __bool__(self):
    #    return self.value != 0
    #__nonzero__ = __bool__
    def __str__(self):
        return str(self.kto) + ":" + str(self.value)
    def __repr__(self):
        return 'Part(%r)' % str(self)
    def copy(self):
        newone = type(self)(str(self))
        newone.kto = self.kto # object, not str (if link is applied)
        newone.value = self.value.copy()
        return newone
    def _replace(self, value, subtyp):
        if (subtyp != 'S' or value <= 0) and (subtyp != 'H' or value >= 0):
            self.value._replace(value)
        else:
            self.value._replace(value * 0)
    def link(self, konten, buchung):
        self.buchung = buchung
        self.konten = konten
        self.kto = self.konten[self.kto] # replace the string with the object
        self.linked = True
        if self.value.typ[0] == 'A':
            # empty the "Konto"...
            subtyp = self.value.typ[1:].strip()
            val = self.kto.decimal()
            self._replace(-val, subtyp)
        if self.value.typ[0] == '=' and self.value.typ[1] in 'SH':
            # set the "Konto"...
            val = self.kto.decimal()
            self._replace(self.value.decimal() - val, '')
        if self.value.typ[0] == '0': # ignore the rest of the line
            # set to 0
            val = self.kto.decimal()
            self._replace(val * 0, '')
    def link_step_2(self):
        # "Z" must be done here, after all "A" are processed.
        # Otherwise, Z won't work at the "beginning".
        # "Z" optionally prefixed with "=" for easing DEFINEs
        typ_s = self.value.typ.strip("=")
        if typ_s[0] == 'Z':
            subtyp = typ_s[1:].strip()
            val = self.buchung.balance()
            # do the balance over the Buchung
            self._replace(-val, subtyp)
    def match(self, regex):
        return self.kto.match(regex)
    def fullmatch(self, regex):
        return self.kto.fullmatch(regex)
    def __iadd__(self, other):
        self.value += other.value
        return self
    def __neg__(self):
        ret = self.copy()
        ret.value = -ret.value
        return ret
    def __add__(self, other):
        newone = self.copy()
        newone.value += other.value
        return newone
#    def __lt__(self, other):
#        return abs(self.decimal()) < abs(other.decimal())
    def __eq__(self, other):
        return other is not None and self.value == other.value
    def __ne__(self, other):
        return other is None or self.value != other.value
    def absolute_sort_key(self):
        # order S before H
        return (self.value.absolute_sort_key(), str(self.kto))

def sorted_group(it, key=None):
    """Sort and then group by the given key"""
    import itertools
    return itertools.groupby(sorted(it, key=key), key)

class Neutral(object):
    def __add__(self, other):
        return other

class DummyExecute(object):
    def execute(self, state):
        pass

class Buchung(object):
    def __init__(self, datum, text, *parts):
        self.datum = datum
        self.text = text.strip()
        self.parts = list(parts)
    def execute(self, state):
        state.buch(self)
    def balance(self):
        s = sum(self.parts, Part())
        return s.decimal()
    def sum(self):
        l = dict((k, sum(i.value.value for i in v)) for k, v in sorted_group(self.parts, lambda p: p.value.typ))
        v = list(l.values())
        if not v: return 0
        assert(all(i == v[0] for i in v[1:]))
        return v[0] 
    def ensure_balanced(self):
        """Ensure that the Buchung is balanced."""
        bal = self.balance()
        if bal:
            raise ValueError(str(bal) + " != 0: " + str(self))
    def __str__(self):
        datum_text = ["\t".join(str(i) for i in (self.datum, self.text))]
        parts = list(self.condensed_sorted_parts())
        return "\n\t".join(map(str, datum_text + parts))
    def sort_by_names(self):
        datum_text = ["\t".join(str(i) for i in (self.datum, self.text))]
        parts = list(self.condensed_sorted_parts_by_name())
        return "\n\t".join(map(str, datum_text + parts))
    def __repr__(self):
#        return str(self.balance()) + \
#            " " + ", ".join(str(part.kto) for part in self)
        return ", ".join(str(part) for part in self)
    def sorted_parts(self, parts=None):
        # iterate reverse-sorted parts
        if parts is None:
            parts = self.parts
        return iter(sorted(parts, reverse=True, key=Part.absolute_sort_key))
    def sorted_parts_by_name(self, parts=None):
        # iterate reverse-sorted parts
        if parts is None:
            parts = self.parts
        return iter(sorted(parts, reverse=False, key=lambda p: p.kto))
    def copy(self, datum, text=None):
        return type(self)(datum, text if text is not None else self.text, *self.parts)
    def grouped_parts(self, one_value=False):
        l = sorted_group(self.parts, lambda p: str(p.kto))
        # parts are parts which might be shared by this account
        n = Neutral()
        return (sum(parts, n) for kto, parts in l)
    def do_group(self):
        # e. g. for Korrektur
        grouped = list(self.grouped_parts())
        if len(grouped) != len(self.parts):
            # print("***** changed " + str(self.parts) + " to " + str(grouped), file=stderr)
            self.parts = grouped
    def condensed_parts(self):
        return [i for i in self.parts if i.value.value]
    def condensed_sorted_parts(self):
        return [i for i in self.sorted_parts(self.parts) if i.value.value]
    def condensed_sorted_parts_by_name(self):
        return [i for i in self.sorted_parts_by_name(self.parts) if i.value.value]
    def as_parts(self):
        return Parts(self.parts)
    def replace(self, konten):
        # Replace each part with a copy of it, linked to konten and to the Buchung.
        for i in range(len(self.parts)):
            self.parts[i] = apply(self.parts[i].copy().link, konten, self)
        for i in range(len(self.parts)):
            # Perform the second link step after everything is replaced
            self.parts[i].link_step_2()
        self.ensure_balanced()
        # print b.group()
        self.do_group()
        return self

class Parts(object):
    """helper for Buchung"""
    def __init__(self, parts):
        self.parts = list(parts)
    def __iter__(self):
        return iter(self.parts)
    @property
    def sorted(self):
        return Parts(sorted(parts, reverse=True, key=Part.absolute_sort_key))
    @property
    def sorted_by_name(self):
        return Parts(sorted(parts, reverse=False, key=lambda p: p.kto))
    @property
    def by_name(self):
        return {str(i.kto): i for i in self.parts}
    @property
    def condensed(self):
        return Parts(i for i in self.parts if i.value.value)
    def filter(self, check):
        return Parts(i for i in self.parts if check(i))

@total_ordering
class Konto(object):
    # has a list of Parts (for quicker access) and their Buchung.
    ZERO = DecimalZERO
    renamable = True # default, can be overridden instance-wise
    def __init__(self, name=None):
        self.name = name
        self.salden = {'S': self.ZERO, 'H': self.ZERO}
        self.buchungen = [] # tuples. #1 = part, #2 = all
        self.others = []
    def buch(self, part, buchung, take_name=False):
        if self == part.kto or self.name == str(part.kto) or self.name is None:
#            self.salden.setdefault(part.typ, self.ZERO)
            self.salden[part.value.typ] += part.value.value
            self.buchungen.append((part, buchung))
            if take_name: self.name = str(part.kto)
    def saldo(self, *a):
        salden = {'S': self.ZERO, 'H': self.ZERO}
        for p, b in self.buchungen: # part, buchung
            salden[p.value.typ] += p.value.value
        for o in self.others:
            for k, v in o.saldo().items():
                salden[k] += v
        if a:
            return tuple(salden[t] for t in a)
        else:
            return salden
    def merge(self, kto):
        self.others.append(kto)
    def __repr__(self):
        return '<Konto(%r) %s>' % (self.name, self.decimal())
    def __str__(self):
        return str(self.name)
    def fullstr(self):
        salden = self.saldo()
        return str(self.name) + "\t" + "\t".join(k + ":" + str(v) for k, v in sorted(salden.items(), reverse=True))
    def decimal(self):
        s, h = self.saldo('S', 'H')
        return s - h
    def value(self):
        return Value('S', self.decimal())
    def empty(self):
        return not self.buchungen
    def __nonzero__(self):
        return self.decimal() != 0.0
    __bool__ = __nonzero__
    def absstr(self):
        a = self.decimal()
        if a > 0:
            return "S" + str(a)
        else:
            return "H" + str(-a)
    def __getitem__(self, item):
        return self.buchungen[item]
    def to_part(self):
        # create a Part from the current value
        return Part(str(self) + ":" + self.absstr())
    def match(self, regex):
        """return matching part of regex"""
        s = str(self)
        m = regex.match(s)
        # Match can even be true if no "complete" match is given, so double check:
        if m and s == m.group(0): return s
    def fullmatch(self, regex):
        """return matching part of regex"""
        s = str(self)
        m = regex.fullmatch(s) # untested!
        # Match can even be true if no "complete" match is given, so double check:
        if m and s == m.group(0): return s
    def __eq__(self, other):
        return self.name == str(other)
    def __ne__(self, other):
        return self.name != str(other)
    def __lt__(self, other):
        return self.name < str(other)

class Konten(dict):
    def add(self, konto):
        self[konto.name] = konto
        konto.renamable = False
    def __missing__(self, ktoname):
        kto = Konto(ktoname)
        self[ktoname] = kto
        return kto
    def XX__getitem__(self, ktoname):
        try:
            kto = super(Konten, self).__getitem__(ktoname)
        except KeyError:
            kto = Konto(ktoname)
            self[ktoname] = kto
        return kto

def split_2way(s):
    """Split a string in two different ways:
    First, split up its first part, which can be separated with any whitespace.
    Then, split the remainder, which is tab-separated.
    Return a list of the first part and the remaining parts.
    Example: split_2way("a b\tc d\te") = ["a", "b", "c d", "e"]).
    """
    split = s.split(None, 1)
    part1 = split[0:1]
    if len(split) > 1:
        rest = split[1].split('\t')
    else:
        rest = []
    return part1 + rest

class Command(object):
    cmdmap = {}
    def __init__(self, cmd):
        split = split_2way(cmd)
        self.cmd = split[0]
        self.args_tabs = split[1:]
        self.starred = self.cmd.startswith("*")
        if self.starred:
            self.cmd = self.cmd[1:]
    def check(self):
        return self.cmd in self.cmdmap
    @classmethod
    def register(cls, name, *a, **k):
        def wrap(func):
            cls.cmdmap[name] = lambda cmd: func(cmd, *a, **k)
            return func
        return wrap
    def __nonzero__(self):
        return self.check()
    def get(self, idx, default):
        if idx >= len(self.args_tabs):
            return default
        else:
            return self.args_tabs[idx]
    def __repr__(self):
        return "<Command " + self.cmd + \
                ((" " + str(self.args_tabs)) if self.args_tabs else "") + ">"
    def execute(self, state):
        # if self.cmd in self.cmdmap:
            self.state = state
            self.cmdmap[self.cmd](self)
    @property
    def choose_b(self):
        return self.state.choose_b(self.starred)

# A definition is essentially "expand" which yields a number of "line"s.

class Definition(object):
    def __init__(self, state, command, *args):
        self.state = state
        self.command = command
        self.text = "\t".join(args)
    def __repr__(self):
        return '<Definition %s %r>' % (self.command, self.text)
    def expand(self, state, *args):
        """Expand the definition with the given arguments."""
        replaced_text = self.replace_all(self.text, *args)
        yield replaced_text
    def replace(self, a, *args):
        item = a.group(1)
        item, *default_tuple = item.split("?", 1)
        # default_tuple is empty if "?" is absent.
        # Generate the replacement string:
        default = default_tuple[0] if default_tuple else a.group(0)
        try:
            real_args = (self.command,) + args
            item, *func = item.split("%", 1)
            if func:
                if func[0].startswith("%"):
                    s_function = self.state.resolve_module(func[0][1:])
                else:
                    s_function = eval("lambda x:" + func[0]) # TODO: add state here as well?
                s_func_dec = lambda value: str(s_function(XDecimal(value if value else default)))
            else:
                s_func_dec = lambda value: value
            if not item: # i. e., ${%(func)}
                # Pass all our arguments to the function which returns an iterable of strings or values or decimals or whatever.
                if func[0].startswith("%"):
                    a_function = self.state.resolve_module(func[0][1:])
                else:
                    a_function = eval("lambda state, *a: " + func[0])
                return "\t".join(str(s) for s in a_function(self.state, *real_args))
            elif item.endswith(":"):
                values = real_args[int(item[:-1]):]
                # won't work probably
                return "\t".join(s_func_dec(value) for value in values)
            else:
                value = real_args[int(item)]
                return s_func_dec(value)
        except (ValueError, IndexError) as e:
            # Fallback to returning the full group if something goes wrong.
            if not isinstance(e, (ValueError, IndexError)): print(e)
            return default
    def replace_all(self, s, *args):
        repl = lambda a: self.replace(a, *args)
        s = RE_CURLY.sub(repl, s)
        s = RE_POSITIONAL.sub(repl, s)
        return s

# Define-Functions can have several ways of returning their results:
# 1. They yield several strings, each representing a Buchung (w/o date)
# 2. They yield several iterables, each combining the parts of a Buchung
# 3. They yield several parts of a buchung

# 1. is the "normal" format, but gets a mapper nevertheless
# 1. define_lines
# 2. define_tuples
# 3. define_parts

def stringify_parts(*items):
    return "\t".join(str(i) for i in items)

def define_mapper(mapfunc):
    from functools import wraps
    @wraps(mapfunc)
    def deco(func):
        """Create a function which yields *one* Buchungsline out of the yielded components."""
        @wraps(func)
        def wrap(state, command, *args):
            return mapfunc(func(state, command, *args))
            # formerly yield "\t".join(str(i) for i in func(state, command, *args))
        return wrap
    #deco.map = mapfunc
    return deco

@define_mapper
def define_lines(it):
    return it

@define_mapper
def define_tuples(it):
    for i in it:
        yield stringify_parts(*i)

@define_mapper
def define_parts(it):
    yield stringify_parts(*tuple(it))

# only usable with define_tuples in a 2nd step: more or less nonsense.
@define_mapper
def define_parts_only(it):
    yield tuple(it)

class FunctionDefinition(object):
    # the same as Definition above, but w/o replacing (curly and positional).
    def __init__(self, command, function):
        self.command = command
        self.function = function
    def expand(self, state, *args):
        """Expand the definition with the given arguments."""
        # The function can yield strings or objects which can be converted to strings.
        # Each function yields a number of lines. For now.
        for bu in self.function(state, self.command, *args):
            yield bu

class Definer(object):
    def __init__(self):
        self.defines = []
    def init(self, cmd):
        """can be used in a module as init function, which is called on import of the file with the import command, which as well communicates the state."""
        self.rollout(cmd.state)
    def __call__(self, command, check=True):
        def deco(function):
            self.defines.append((FunctionDefinition(command, function), check))
            return function
        return deco
    def rollout(self, state):
        for definition, check in self.defines:
            state.define(definition, check=check)

@contextmanager
def defining(state):
    d = Definer()
    yield d
    d.rollout(state) # only if there was no exception, so no try: / finally: here

@contextmanager
def file_or_stdin(fname=None):
    if fname is None:
        import sys
        yield sys.stdin
    else:
        with open(fname) as f:
            yield f

def iterfilter(filter):
    def deco(func):
        @wraps(func)
        def wrapper(*a, **k):
            for i in func(*a, **k):
                print(i, filter(i))
                if filter(i): yield i
        return wrapper
    return deco

def resultmap(map):
    def deco(func):
        @wraps(func)
        def wrapper(*a, **k):
            return map(func(*a, **k))
        return wrapper
    return deco

# @iterfilter(lambda line: line)
@resultmap(lambda res: (i for i in res if i))
def filelines(fname=None):
    """Read lines out of a file."""
    with file_or_stdin(fname) as f:
        all = []
        for line in f:
            l = line.replace("\n", "").split("#")[0]
            if not l: continue
            if not (l.startswith("\t") or l.startswith(" ")):
                yield "".join(all).strip()
                del all[:]
            all.append(l)
        yield "".join(all).strip()


def parts_from_stringparts(parts):
    return [Part(p) for p in parts if p]

def str2cmd(line, outfile=stdout):
    if not line:
        yield DummyExecute()
        return
    command = None
    prefix = ''
    if line.startswith('!'):
        command = Command(line[1:])
        prefix = '!'
    else:
        # Legacy: Command w/o !
        command = Command(line)
        if not command.check():
            command = None
    if command is not None:
        if 0: print (prefix + "CMD " + str(command), file=outfile)
        yield command

def _get_terminal_size_windows():
    try:
        import struct
        from ctypes import windll, create_string_buffer
        # stdin handle is -10
        # stdout handle is -11
        # stderr handle is -12
        h = windll.kernel32.GetStdHandle(-12)
        csbi = create_string_buffer(22)
        res = windll.kernel32.GetConsoleScreenBufferInfo(h, csbi)
        if res:
            (bufx, bufy, curx, cury, wattr,
             left, top, right, bottom,
             maxx, maxy) = struct.unpack("hhhhHhhhhhh", csbi.raw)
            sizex = right - left + 1
            sizey = bottom - top + 1
            return sizex, sizey
    except:
        raise # pass

DUMMY_TERMINAL_SIZE = 132, None

def terminal_size():
    try:
        import fcntl, termios, struct
    except ImportError:
        return _get_terminal_size_windows() or DUMMY_TERMINAL_SIZE
    try:
        h, w, hp, wp = struct.unpack('HHHH',
            fcntl.ioctl(2, termios.TIOCGWINSZ,
            struct.pack('HHHH', 0, 0, 0, 0)))
    except OSError as e:
        import errno
        if e.errno == errno.ENOTTY: # [Errno 25] Inappropriate ioctl for device
            return DUMMY_TERMINAL_SIZE
        else:
            raise e
    return w, h

def barpart(part, w, s):
    length = int(part.value.value * int(w * .9) / s)
    kto = str(part.kto) + ' ' + str(part.value.value)
    if length == 0:
        return ""
    if length < 1:
        return "."
    if length < 5:
        return '-' * (length - 1) + '|'
    leftframe = '-' * ((length - len(kto)) // 2 - 1) + ' '
    rightframe = ' ' + '-' * (length - len(kto) - len(leftframe) - 1)
    return leftframe + kto[:length - 1] + rightframe + '|'

def print_bar(buchung, file=stdout, terminal_size=terminal_size):
    if buchung is None:
        return
    if isinstance(file, Tee):
        # no raw bar
        # print_raw_bar(buchung, file.file)
        file = file.stdout

    w, _ = terminal_size()
    d = {}
    for part in buchung.condensed_sorted_parts():
        d.setdefault(part.value.typ, []).append(part)
    for typ in sorted(d, reverse=True): # S, H
        l = d[typ]
        s = sum(i.value.value for i in l)
        if s:
            bar = ''.join(barpart(part, w, s) for part in l)
        else:
            bar = './.'
        print(typ + " " + bar + " " + str(len(bar)), file=file)

def print_raw_account(buchung, file):
    d = {}
    for part in buchung.condensed_sorted_parts():
        d.setdefault(part.value.typ, []).append(part)
    with print_to(file) as myprint:
        for typ in sorted(d, reverse=True): # S, H
            myprint(typ)
            l = d[typ]
            valsum = 0
            for part in l:
                value = part.value.value
                valsum += value
                # print("\t" + str(part.kto) + "\t" + str(value) + "\t" + str(valsum), file=file)
                myprint("\t" + str(part.kto) + "\t" + str(value))

def print_t_account(buchung, file=stdout, terminal_size=terminal_size):
    if buchung is None:
        return
    if isinstance(file, Tee):
        print_raw_account(buchung, file.file)
        file = file.stdout

    w, _ = terminal_size()
    d = {}
    for part in buchung.condensed_sorted_parts():
        d.setdefault(part.value.typ, []).append(part)
    assert(not (set(d) - {'S', 'H'}))
    l = w // 2 - 2
    with print_to(file) as myprint:
        myprint("-" * l, "+", "-" * l)
        try:
            from itertools import zip_longest
        except ImportError:
            from itertools import izip_longest as zip_longest
        twosides = zip_longest(d.get('S', []), d.get('H', []))
        def partstr(part, sum, total):
            if part:
                perc1 = (part.value.value / total * 100).quantize(Decimal(".1"))
                perc2 = (sum.value / total * 100).quantize(Decimal("1"))
                return str(part.kto).ljust(l - 29) + str(part.value.value).rjust(10) + str(sum.value).rjust(10) + str(perc1).replace("100.0", "XX.X").rjust(5) + str(perc2).rjust(4)
            else:
                return "".ljust(l)
        leftsum = Value('S0')
        rightsum = Value('S0')
        total = buchung.sum()
        for left, right in twosides:
             if left: leftsum += left.value
             if right: rightsum += right.value
             myprint(partstr(left, leftsum, total), "|", partstr(right, rightsum, total))
        myprint("-" * l, "+", "-" * l)
#        myprint(str(buchung.sum()).rjust(l), "|", str(buchung.sum()).rjust(l))
#        myprint("-" * l, "+", "-" * l)

@Command.register('DUMP')
def dump(cmd):
    for _ in +cmd.state.mute:
        return
    # total merge over all accounts:
    mrg = Konto()
    #for k, v in sorted(state.konten.items(), key=lambda x: x[1].decimal(), reverse=True):
    file = cmd.state.outfile
    if cmd.starred and isinstance(file, Tee):
        # starred DUMP only prints to file, but not to stdout.
        file = file.file
    with print_to(file=file) as myprint:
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

@Command.register('FOLD', sort=False)
def fold_s(cmd, sort):
    last_b = cmd.state.total_b.copy(cmd.get(0, cmd.state.ultimo))
    # clear all accts and only add this one.
    cmd.state.fold(last_b)
    cmd.state.last_b = last_b

@Command.register('END', sort=False) # always sorted…
@Command.register('ENDS', sort=False)
@Command.register('ENDK', sort=True)
def end_s(cmd, sort):
    datum = cmd.get(0, cmd.state.ultimo)
    datum = cmd.state.convert_datum(datum)
    last_b = cmd.state.total_b.copy(datum, 'Bestand')
    if sort:
        prstr = last_b.sort_by_names()
    else:
        prstr = last_b
    for _ in -cmd.state.mute:
        print(prstr, file=cmd.state.outfile)
    if not cmd.starred:
        # keep original behaviour: reset the last_b and the konten
        cmd.state.fold(last_b)
    cmd.state.last_b = last_b

@Command.register('BAR')
def bar(cmd):
    for _ in -cmd.state.mute:
        # last_b comes from "normal iteration" or END.
        print_bar(cmd.choose_b, file=cmd.state.outfile)

@Command.register('T')
def t(cmd):
    for _ in -cmd.state.mute:
        # last_b comes from "normal iteration" or END.
        print_t_account(cmd.choose_b, file=cmd.state.outfile)

class ExpectedError(RuntimeError):
    pass

class VerifyMismatch(ExpectedError):
    pass

@Command.register('VERIFY', full=False)
@Command.register('VERIFY_ALL', full=True)
@Command.register('VERIFY_ALL_RE', full=True, how=1)
@Command.register('VERIFY_ALL_TAG', full=True, how=2)
def verify(cmd, full, how=0):
    b = list(cmd.choose_b.condensed_parts())
    if how:
        part1 = cmd.args_tabs[0]
        values = parts_from_stringparts(cmd.args_tabs[1:])
        check_remove = lambda b: False
        if how == 1:
            r = re.compile(part1)
            keep = lambda b: r.fullmatch(str(b.kto))
        if how == 2:
            tag = part1
            keep = cmd.state.apply_tag(tag)
            # parts = cmd.state.apply_tag(tag, b)
            # keep = lambda b: b in parts
        b = [i for i in b if keep(i)]
    else:
        values = parts_from_stringparts(cmd.args_tabs)
    equal = True
    for part in values:
        corresponding = [(n, i) for n, i in enumerate(b) if i.kto == part.kto]
        if len(corresponding) != 1:
            # No corresponding.
            match = part.decimal() == 0
            ref = 0
        else:
            index, ref = corresponding[0]
            match = part == ref
            del b[index]
        #print("part", part, "corresponding", corresponding, "match", match)
        if not match:
            print("*****", ref, "vs", part)
            equal = False
    if full and b:
        print("not all checked", b)
        equal = False
    if equal:
        for _ in -cmd.state.mute:
            print("ok:", values)
    else:
        raise VerifyMismatch()

@Command.register('DEFINE')
def define(cmd):
    cmd.state.define(Definition(cmd.state, *cmd.args_tabs), check=True)

@Command.register('REDEFINE')
def define(cmd):
    cmd.state.define(Definition(cmd.state, *cmd.args_tabs), check=False)

@Command.register('UNDEFINE')
@Command.register('UNDEF')
def undefine(cmd):
    for arg in cmd.args_tabs:
        del cmd.state.definitions[arg]

@Command.register('DEFINE_FROM')
def define_from(cmd):
    for file in cmd.args_tabs:
        with cmd.state.filecontextstack as (oldcontext, newcontext):
            absfile = newcontext(oldcontext.absolute(file))
            for line in filelines(absfile):
                if not line: continue
                cmd2 = iters(str2cmd(line), str2cmd("!DEFINE " + line))
                # 2nd case: line doesn't start with "!"
                for i in cmd2:
                    i.execute(cmd.state)

@Command.register('INCLUDE')
def define_from(cmd):
    for subfile in cmd.args_tabs:
        cmd.state.process_file(subfile)

@Command.register('IGNORE')
def ignore(cmd):
    return

def split_regex_matcher(m, basetext=None, group=None):
    """Split a base text with a match object into three parts (before the match object, covered by the match object and after the match object.
    Example:
    a = "blaAAfooBBtest"
    split_regex_matcher(re.compile("AA(.*)BB").search(a), a, group=1)
    -> ('bla', 'foo', 'test')
    split_regex_matcher(re.compile("AA(.*)BB").search(a), group=1) # the same
    -> ('bla', 'foo', 'test')
    """
    if basetext is None:
        basetext = m.string
    ostart, oend = m.span()
    if group is None:
        istart, iend = m.span()
    else:
        istart, iend = m.span(group)
    start = basetext[:ostart]
    between = basetext[istart: iend]
    end = basetext[oend:]
    return start, between, end

class RecursiveTagMatcher(object):
    def __init__(self, state, other_tag):
        self.state = state
        self.other_tag = other_tag
    def __call__(self, k):
        return self.state.apply_tag(self.other_tag)(k) # lazy recursion!
    def __repr__(self):
        return "%s(…, %r)" % (self.__class__.__name__, self.other_tag)

class StraightTagMatcher(object):
    def __init__(self, r):
        self.r = r
    def __call__(self, k):
        # Konto-match-protocol: returns the matching part, if there is any.
        return k.fullmatch(self.r)
    def __repr__(self):
        return "%s(%r)" % (self.__class__.__name__, self.r)

@Command.register('TAG')
def tag(cmd):
    tag = cmd.args_tabs[0]
    tag_contents = cmd.args_tabs[1:]
    cmd.state.add_tags(tag, *tag_contents)

@Command.register('ECHO')
@Command.register('PRINT')
def echo(cmd):
    for _ in +cmd.state.mute:
        return
    import operator, functools
    group1 = operator.methodcaller("group", 1)
    varget = functools.partial(operator.getitem, cmd.state.vars)

    def compose(*funcs): # from Wikipedia
        """ Compose a group of functions (h(g(f(...)))) into a single composite func. """
        return functools.reduce(lambda g, f: lambda *args, **kwargs: g(f(*args, **kwargs)), funcs)

    repl = compose(str, varget, group1)

    #def repl(match):
    #    return cmd.state.vars[match.group(1)]
    with print_to(file=cmd.state.outfile) as myprint:
        string = "\t".join(cmd.args_tabs)
        string = RE_CURLY.sub(repl, string)
        myprint(string)

@Command.register('SLEEP')
def echo(cmd):
    import time
    time.sleep(float(cmd.args_tabs[0]))

@Command.register('PAUSE')
def pause(cmd):
    #if isinstance(cmd.state.outfile, Tee):
        # just tells if we have a file and stdout or only stdout.
        # Probably, the former is always the case.
    import sys
    if sys.stdin.isatty():
        sys.stdin.readline()

@Command.register('MUTE')
def mute(cmd):
    # permanent if starred, temporary if not
    cmd.state.mute.mute(cmd.starred)

@Command.register('UNMUTE')
def unmute(cmd):
    # permanent if starred, temporary if not
    cmd.state.mute.unmute(cmd.starred)

def getktos(cmd, names):
    for name in names:
        neg = name.startswith("-")
        name = name[1 if neg else 0:]
        var = name.startswith("@")
        name = name[1 if var else 0:]
        if var:
            value = cmd.state.vars[name]
            yield value.copy() if not neg else -value
        else:
            expanded = cmd.state.do_regex(name)
            for n in expanded:
                parts = list(filter(lambda p: str(p.kto) == n, cmd.choose_b.parts))
                if parts:
                    part, = parts # error if length != 1
                    value = part.value
                else:
                    value = Value.ZERO
                yield value.copy() if not neg else -value

def total_ktos(cmd, args):
    return sum(getktos(cmd, args), Value.ZERO)

@Command.register('SET')
@Command.register('SETVAR')
@Command.register('VAR')
def setvar(cmd):
    varname = cmd.args_tabs[0]
    cmd.state.vars[varname] = total_ktos(cmd, cmd.args_tabs[1:])

@Command.register('ADDVAR')
@Command.register('VARADD')
def addvar(cmd):
    varname = cmd.args_tabs[0]
    cmd.state.vars[varname] += total_ktos(cmd, cmd.args_tabs[1:])

@Command.register('SUBVAR')
@Command.register('VARSUB')
def subvar(cmd):
    varname = cmd.args_tabs[0]
    cmd.state.vars[varname] -= total_ktos(cmd, cmd.args_tabs[1:])

@Command.register('CLEAR_TAGS')
@Command.register('CLEARTAGS')
@Command.register('CLEAR_TAG')
@Command.register('CLEARTAG')
def clear_tags(cmd):
    for kto in cmd.args_tabs:
        del cmd.state.tags[kto][:]

@Command.register('STORNO')
def storno(cmd):
    b = cmd.state.last_b
    strparts = [str(-p) for p in b.parts]
    parts = parts_from_stringparts(strparts)
    storno = Buchung(b.datum, "Storno " + b.text, *parts)
    cmd.state.buch(storno)

@Command.register('ULTIMO')
def clear_tags(cmd):
    cmd.state.ultimo = cmd.args_tabs[0]

@Command.register('IMPORT')
def import_cmd(cmd):
    import importlib
    with cmd.state.filecontextstack as (oldcontext, newcontext):
        import os.path, sys
        dummy_name = cmd.args_tabs[0]
        path = os.path.dirname(oldcontext.absolute(dummy_name))
        sys.path.insert(0, path)
        module = importlib.import_module(*cmd.args_tabs)
        try:
            init = module.init
        except AttributeError:
            pass
        else:
            init(cmd)
        cmd.state.modules[module.__name__] = module
        sys.path.remove(path)

@Command.register('HOOK')
def hook(cmd):
    cmd.state.hooks.append(cmd.state.resolve_module(cmd.args_tabs[0]))

class Mute(object):
    def __init__(self):
        self._mute = False
        self._temp_mute = False
        self._temp_unmute = False
    def mute(self, permanent):
        if permanent:
            self._mute = True
        else:
            self._temp_mute = True
    def unmute(self, permanent):
        if permanent:
            self._mute = False
        else:
            self._temp_unmute = True
    def __enter__(self):
        """Context manager whose context value tells if mute and removes the temp states afterwards."""
        mute = (not self._temp_unmute) if self._mute else self._temp_mute
        return mute
    def __exit__(self, *x):
        self._temp_mute = False
        self._temp_unmute = False
    def __neg__(self):
        """For loop which yields once if not mute"""
        with self as mute:
            if not mute:
                yield
    def __pos__(self):
        """For loop which yields once if mute"""
        with self as mute:
            if mute:
                yield

def iters(*args):
    """Return the first iterator which is not empty."""
    import itertools
    empty = object()
    for it in args:
        if it is None: continue
        it = iter(it)
        first = next(it, empty)
        if first is empty:
            continue
        # it has some data. Return an iterator which contains the first one and the remainder.
        return itertools.chain((first,), it)
    # last resort: Return an empty iterator.
    return iter(())

class FileContext(object):
    def __init__(self, default_root):
        self.root = default_root
    def __repr__(self):
        return 'FileContext(%r)' % self.root
    def __call__(self, file):
        self.root = file
        return file
    def absolute(self, relpath):
        import os.path
        rootabsdir = os.path.dirname(os.path.abspath(self.root))
        return os.path.join(rootabsdir, relpath)

class FileContextStack(object):
    def __init__(self):
        self.stack = [FileContext('./dummy')]
    def __enter__(self):
        oldcontext = self.stack[-1]
        newcontext = FileContext(oldcontext.root)
        self.stack.append(newcontext)
        return oldcontext, newcontext
    def __exit__(self, *x):
        del self.stack[-1]
    def absolute(self, relpath):
        return self.stack[-1].absolute(relpath)

class State(object):
    def __init__(self, outfile):
        self.last_b = None
        self.total_b = None
        self.konten = Konten()
        self.definitions = {}
        self.outfile = outfile
        self.tags = {}
        self.vars = {}
        self.modules = {}
        self.hooks = []
        self.filecontextstack = FileContextStack()
        self.mute = Mute()
        self.ultimo = '20YYMMDD'
    def choose_b(self, starred):
        # choose the right Buchung according to the starred flag.
        # starred commands (!*T) refer to total_b,
        # non-starred ones (!T) refer to last_b.
        return self.total_b if starred else self.last_b
    def fold(self, last_b):
        # clear all accts and only add this one.
        self.konten.clear()
        for p in last_b.sorted_parts():
            k = self.konten[str(p.kto)] = Konto()
            k.buch(p, last_b, take_name=True)
    # TODO: Extend State class by e. g. expand() for definitions? And others?
    def do_expand(self, part, regex, matcher_creator):
        """Expand the given part if it matches the given regex."""
        m = regex.search(part)
        konten = self.konten.values()
        if m and konten:
            start, between, end = split_regex_matcher(m, group=1)
            # Create an account matcher for the "between" text.
            matcher = matcher_creator(between)
            matching = [matcher(konto) for konto in konten]
            parts = [start + str(inner) + end for inner in matching if inner]
            # print("***** Parts:", parts)
            return parts
    def apply_tag(self, tag, it=None, filter=lambda x: x):
        """Return a matcher to test if an account matches to the tag."""
        neg = tag[0] == '!'
        if neg:
            tag = tag[1:]
        m = RE_BRACKETS.fullmatch(tag)
        if m:
            inner_regex = m.group(1) # <[tag.*]> → tag.*?
            r = re.compile(inner_regex)
            tagnames = [i for i in self.tags.keys() if r.fullmatch(i)]
        else:
            tagnames = [tag]

        tag_matchers = sum((self.tags.get(tag1, []) for tag1 in tagnames), []) # list of tag matchers
        if neg:
            applier = lambda k: k if not any(m(k) for m in tag_matchers) else None
        else:
            applier = lambda k: k if any(m(k) for m in tag_matchers) else None
        if it is None:
            return applier
        return (i for i in it if applier(filter(i)))
    def expand(self, part):
        """Apply the regex mechanisms to a part."""
        def apply_regex(regex):
            """Return a matcher to test if an account matches to the regex."""
            r = re.compile(regex)
            # Konto-match-protocol: returns the matching part, if there is any.
            return lambda k: k.fullmatch(r)
            # We could even do
            # return StraightTagmatcher(r)
        parts = self.do_expand(part, RE_BRACKETS, apply_regex)
        if parts is not None:
            return parts
        parts = self.do_expand(part, RE_TAG, self.apply_tag)
        if parts is not None:
            return parts
        return [part]
    def do_regex(self, *strings):
        return [item for string in strings for item in self.expand(string)]
    def do_regex_parts(self, *parts):
        # TODO: If all parts are already Part()s, we could omit creating new Part()s.
        myparts = [str(item) for part in parts for item in self.expand(part)]
        values = parts_from_stringparts(myparts)
        return values
    def convert_datum(self, datum):
        match = RE_DATUM.fullmatch(datum)
        if not match:
            return datum
        name = match.group(1)
        name_lower = name.lower()
        indexes = match.group(3)
        digits = match.group(4)
        if not name:
            return digits # can that happen?

        ult = self.ultimo
        if name_lower == 'ultimo' and indexes is None: # special case for ultimo w/o "[]"
            if digits:
                return ult[:int(digits)] # e. g. 'Ultimo6'
            else:
                return ult

        # name = # ym etc., ultimo, mon, etc.
        if name_lower.startswith("mon"):
            base = ult[:len('YYYYMM')]
        else:
            subst = dict(
                ultimo=ult,
                ym=ult[:6],
                yyyymm=ult[:6],
                y=ult[:4],
                yyyy=ult[:4],
            )
            if name_lower not in subst:
                # no known "substitution command"
                return datum
            base = subst[name_lower]
        if indexes:
            if ':' in indexes:
                a, b = indexes.split(':')
                frm = int(a or 0)
                to = int(b or len(base))
                result = base[frm:to]
            else:
                result = base
        else:
            result = base
        return result + digits
    def str2buch_split(self, datum, text, *moreparts):
        import itertools
        if text.startswith('!'):
            # interpret define
            defname = text[1:]  # base name of a define
            for suffix in itertools.chain([''], ('_%d' % i for i in itertools.count(1))):
                key = defname + suffix
                if suffix and key not in self.definitions:
                    # The base one must be present!
                    break
                for line in self.definitions[key].expand(self, *moreparts):
                    # This allows for nested definitions (definitions can call other definitions now!):
                    for i in self.str2buch_d(datum, line): yield i
                    #for i in self.str2buch_split(datum, *newparts): yield i -> later?
        else:
            # Part can either have a real value,
            # or A for all off this account
            # or Z for "zeroize" Buchung
            yield Buchung(datum, text, *self.do_regex_parts(*moreparts))
    def str2buch_d(self, datum, line):
        parts = line.split("\t")    # same as 2way, but only last split
        # the following must be executed lazily! line could be in a wrong format for us.
        for i in self.str2buch_split(datum, *parts):
            yield i
    def str2buch(self, line):
        parts = split_2way(line)
        datum = self.convert_datum(parts[0])
        # the following must be executed lazily! line could be in a wrong format for us.
        for i in self.str2buch_split(datum, *parts[1:]):
            yield i
    def str2buchcmds(self, line):
        """Convert lines to Command()s or Buchung()en."""
        # command = str2cmd(line, outfile=self.outfile)
        return iters(str2cmd(line), self.str2buch(line))
    def totalize(self):
        # totalize:
        parts = [kto.to_part() for kto in self.konten.values() if kto]
        self.total_b = Buchung('total', 'Zwischenbestand', *parts)
        self.total_b.replace(self.konten)
    def buch(self, buchung):
        buchung.replace(self.konten)
        if buchung.sum() != 0:
            # Omit a non-existing entry.
            for _ in -self.mute:
                print(buchung, file=self.outfile)
            # But: the accounts have been created! Take care of that somewhere else.
            for p in buchung.parts:
                # A is handled by the account. .buch() returns a "replacement"
                # part.
                if p.decimal():
                    p.kto.buch(p, buchung, take_name=True)
        self.last_b = buchung   # even empty ones…
        self.totalize()
        for hook in self.hooks:
            hook(self)
    def process_file(self, file=None):
        with self.filecontextstack as (oldcontext, newcontext):
            absfile = newcontext(oldcontext.absolute(file))
            for line in filelines(absfile):
                if not line: continue
                # print(repr(line))
                for buchcmd in self.str2buchcmds(line):
                    # buchcmd is either DummyExecute, Command or Buchung, all of which having an ".execute()".
                    buchcmd.execute(self)
    def resolve_module(self, name):
        spl = name.split(".")
        f = self.modules[spl[0]]
        for ref in spl[1:]:
            f = getattr(f, ref)
        return f
    def define(self, definition, check=True):
        if check and (definition.command in self.definitions):
            raise RuntimeError(definition.command + " already defined")
        self.definitions[definition.command] = definition
    def create_tag_matcher(self, tag):
        match_tag = RE_TAG.fullmatch(tag)
        if match_tag:
            # given tag refers to other tag
            _, other_tag, _ = split_regex_matcher(match_tag, group=1)
            # Create a tag matcher which, upon being called, calls the respective tag matchers for the referred tag.
            return RecursiveTagMatcher(self, other_tag)
        else:
            r = re.compile(tag)
            return StraightTagMatcher(r)
    def add_tag_matchers(self, tag, *matchers):
        self.tags.setdefault(tag, []).extend(matchers)
    def add_tags(self, tag, *tag_contents): # for !TAG command
        self.add_tag_matchers(tag, *[self.create_tag_matcher(tag) for tag in tag_contents])

class AttrDict(dict):
    def __init__(self, *args, **kwargs):
        super(AttrDict, self).__init__(*args, **kwargs)
        self.__dict__ = self

def main():
    from collections import defaultdict
    konten = Konten()
    import sys
    args = sys.argv[1:]
    if args:
        outfile = Tee(open(args[0] + ".out", "w"))
    else:
        outfile = stdout
    with outfile:
        state = State(outfile)
        try:
            state.process_file(*args)
        except ExpectedError as e:
            print(repr(e))
            #print(e)
            raise e.with_traceback(None)

if __name__ == '__main__':
    import sys
    if 'bf' not in sys.modules:
        sys.modules['bf'] = sys.modules['__main__']
    main()
