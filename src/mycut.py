#!/usr/bin/env python
#awk 'BEGIN { x=0; } { p=1; } /# START/ { x=1; p=0; } /# END/ { x=0; p=0; } { if (x && p) print bash }'

def cut(a, b, c, d, it):
    on = False
    for line in it:
        if a.match(line):
            on = True
            yield c
        elif b.match(line):
            on = False
            yield d
        elif on:
            yield line

def cutfile(a, b, fn):
    with open(fn) as f:
        for i in cut(a, b, (line.rstrip() for line in f)):
            yield i
def cutfile1(fn):
    import re
    return cutfile(re.compile('# CHECK2A'), re.compile('# CHECK2B'), fn)
def cutfile2(fn):
    import re
    return cutfile(re.compile('# CHECK1A'), re.compile('# CHECK1B'), fn)

def diff(it1, it2):
    import subprocess
    import os
    import itertools
    r1, w1 = os.pipe()
    r2, w2 = os.pipe()
    p = subprocess.Popen(['diff', '-u', '/dev/fd/%d' % r1, '/dev/fd/%d' % r2], pass_fds=[r1, r2], stdout=subprocess.PIPE)
    it = itertools.zip_longest(it1, it2)
    os.close(r1)
    os.close(r2)
    with os.fdopen(w1, 'w') as f1, os.fdopen(w2, 'w') as f2:
        for a, b in it:
            if a is not None:
                f1.write(a + '\n')
            if b is not None:
                f2.write(b + '\n')
    for i in p.stdout:
        yield i
    p.wait()

def mycut_main():
    import re
    import sys

    a = re.compile(sys.argv[1])
    b = re.compile(sys.argv[2])
    c = sys.argv[3] if len(sys.argv) > 3 else sys.argv[1]
    d = sys.argv[4] if len(sys.argv) > 4 else sys.argv[2]
    it = (line.rstrip() for line in sys.stdin)

    for outline in cut(a, b, c, d, it):
        print(outline)
