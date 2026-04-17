from bf import Command, XDecimal, Part, Value, CENT
import decimal
import bf
import re
import urllib.parse

defs = bf.Definer()
init = defs.init

#################
# https://chatgpt.com/c/69b42a2d-946c-8332-8c20-62ea90609ae1

_KEY_STR_BASE64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
_KEY_STR_URI = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-$"

_base_reverse_cache = {}


def _get_base_value(alphabet, character):
    if alphabet not in _base_reverse_cache:
        _base_reverse_cache[alphabet] = {c: i for i, c in enumerate(alphabet)}
    return _base_reverse_cache[alphabet][character]


class LZString:

    # -------------------------
    # public API
    # -------------------------

    @staticmethod
    def compress_to_base64(s):
        if s is None:
            return ""
        res = LZString._compress(s, 6, lambda a: _KEY_STR_BASE64[a])
        m = len(res) % 4
        if m == 0:
            return res
        if m == 1:
            return res + "==="
        if m == 2:
            return res + "=="
        if m == 3:
            return res + "="
    compressToBase64 = compress_to_base64

    @staticmethod
    def decompress_from_base64(s):
        if s is None:
            return ""
        if s == "":
            return None
        return LZString._decompress(
            len(s), 32, lambda i: _get_base_value(_KEY_STR_BASE64, s[i])
        )

    @staticmethod
    def compress_to_uri_component(s):
        if s is None:
            return ""
        return LZString._compress(s, 6, lambda a: _KEY_STR_URI[a])
    compressToEncodedURIComponent = compress_to_uri_component

    @staticmethod
    def decompress_from_uri_component(s):
        if s is None:
            return ""
        if s == "":
            return None
        s = s.replace(" ", "+")
        return LZString._decompress(
            len(s), 32, lambda i: _get_base_value(_KEY_STR_URI, s[i])
        )

    @staticmethod
    def compress(s):
        return LZString._compress(s, 16, chr)

    @staticmethod
    def decompress(s):
        if s is None:
            return ""
        if s == "":
            return None
        return LZString._decompress(len(s), 32768, lambda i: ord(s[i]))

    # -------------------------
    # compression
    # -------------------------

    @staticmethod
    def _compress(uncompressed, bits_per_char, get_char_from_int):
        if uncompressed is None:
            return ""

        dictionary = {}
        dictionary_to_create = {}

        c = ""
        wc = ""
        w = ""

        enlarge_in = 2
        dict_size = 3
        num_bits = 2

        data = []
        data_val = 0
        data_position = 0

        for ch in uncompressed:
            c = ch
            if c not in dictionary:
                dictionary[c] = dict_size
                dict_size += 1
                dictionary_to_create[c] = True

            wc = w + c
            if wc in dictionary:
                w = wc
            else:
                if w in dictionary_to_create:
                    if ord(w[0]) < 256:
                        for _ in range(num_bits):
                            data_val <<= 1
                            if data_position == bits_per_char - 1:
                                data_position = 0
                                data.append(get_char_from_int(data_val))
                                data_val = 0
                            else:
                                data_position += 1

                        value = ord(w[0])
                        for _ in range(8):
                            data_val = (data_val << 1) | (value & 1)
                            if data_position == bits_per_char - 1:
                                data_position = 0
                                data.append(get_char_from_int(data_val))
                                data_val = 0
                            else:
                                data_position += 1
                            value >>= 1
                    else:
                        value = 1
                        for _ in range(num_bits):
                            data_val = (data_val << 1) | value
                            if data_position == bits_per_char - 1:
                                data_position = 0
                                data.append(get_char_from_int(data_val))
                                data_val = 0
                            else:
                                data_position += 1
                            value = 0

                        value = ord(w[0])
                        for _ in range(16):
                            data_val = (data_val << 1) | (value & 1)
                            if data_position == bits_per_char - 1:
                                data_position = 0
                                data.append(get_char_from_int(data_val))
                                data_val = 0
                            else:
                                data_position += 1
                            value >>= 1

                    enlarge_in -= 1
                    if enlarge_in == 0:
                        enlarge_in = 2 ** num_bits
                        num_bits += 1

                    del dictionary_to_create[w]

                else:
                    value = dictionary[w]
                    for _ in range(num_bits):
                        data_val = (data_val << 1) | (value & 1)
                        if data_position == bits_per_char - 1:
                            data_position = 0
                            data.append(get_char_from_int(data_val))
                            data_val = 0
                        else:
                            data_position += 1
                        value >>= 1

                enlarge_in -= 1
                if enlarge_in == 0:
                    enlarge_in = 2 ** num_bits
                    num_bits += 1

                dictionary[wc] = dict_size
                dict_size += 1
                w = c

        if w:
            if w in dictionary_to_create:
                if ord(w[0]) < 256:
                    for _ in range(num_bits):
                        data_val <<= 1
                        if data_position == bits_per_char - 1:
                            data_position = 0
                            data.append(get_char_from_int(data_val))
                            data_val = 0
                        else:
                            data_position += 1

                    value = ord(w[0])
                    for _ in range(8):
                        data_val = (data_val << 1) | (value & 1)
                        if data_position == bits_per_char - 1:
                            data_position = 0
                            data.append(get_char_from_int(data_val))
                            data_val = 0
                        else:
                            data_position += 1
                        value >>= 1
                else:
                    value = 1
                    for _ in range(num_bits):
                        data_val = (data_val << 1) | value
                        if data_position == bits_per_char - 1:
                            data_position = 0
                            data.append(get_char_from_int(data_val))
                            data_val = 0
                        else:
                            data_position += 1
                        value = 0

                    value = ord(w[0])
                    for _ in range(16):
                        data_val = (data_val << 1) | (value & 1)
                        if data_position == bits_per_char - 1:
                            data_position = 0
                            data.append(get_char_from_int(data_val))
                            data_val = 0
                        else:
                            data_position += 1
                        value >>= 1

                enlarge_in -= 1
                if enlarge_in == 0:
                    enlarge_in = 2 ** num_bits
                    num_bits += 1

                del dictionary_to_create[w]
            else:
                value = dictionary[w]
                for _ in range(num_bits):
                    data_val = (data_val << 1) | (value & 1)
                    if data_position == bits_per_char - 1:
                        data_position = 0
                        data.append(get_char_from_int(data_val))
                        data_val = 0
                    else:
                        data_position += 1
                    value >>= 1

            enlarge_in -= 1
            if enlarge_in == 0:
                enlarge_in = 2 ** num_bits
                num_bits += 1

        value = 2
        for _ in range(num_bits):
            data_val = (data_val << 1) | (value & 1)
            if data_position == bits_per_char - 1:
                data_position = 0
                data.append(get_char_from_int(data_val))
                data_val = 0
            else:
                data_position += 1
            value >>= 1

        while True:
            data_val <<= 1
            if data_position == bits_per_char - 1:
                data.append(get_char_from_int(data_val))
                break
            else:
                data_position += 1

        return "".join(data)

    # -------------------------
    # decompression
    # -------------------------

    @staticmethod
    def _decompress(length, reset_value, get_next_value):

        dictionary = [0, 1, 2]
        enlarge_in = 4
        dict_size = 4
        num_bits = 3

        entry = ""
        result = []

        data_val = get_next_value(0)
        data_position = reset_value
        data_index = 1

        def read_bits(n):
            nonlocal data_val, data_position, data_index
            bits = 0
            maxpower = 2 ** n
            power = 1
            while power != maxpower:
                resb = data_val & data_position
                data_position >>= 1
                if data_position == 0:
                    data_position = reset_value
                    data_val = get_next_value(data_index)
                    data_index += 1
                bits |= (1 if resb > 0 else 0) * power
                power <<= 1
            return bits

        next_ = read_bits(2)

        if next_ == 0:
            c = chr(read_bits(8))
        elif next_ == 1:
            c = chr(read_bits(16))
        elif next_ == 2:
            return ""

        dictionary.append(c)
        w = c
        result.append(c)

        while True:
            if data_index > length:
                return ""

            c = read_bits(num_bits)

            if c == 0:
                dictionary.append(chr(read_bits(8)))
                c = dict_size
                dict_size += 1
                enlarge_in -= 1
            elif c == 1:
                dictionary.append(chr(read_bits(16)))
                c = dict_size
                dict_size += 1
                enlarge_in -= 1
            elif c == 2:
                return "".join(result)

            if enlarge_in == 0:
                enlarge_in = 2 ** num_bits
                num_bits += 1

            if c < len(dictionary):
                entry = dictionary[c]
            elif c == dict_size:
                entry = w + w[0]
            else:
                return None

            result.append(entry)

            dictionary.append(w + entry[0])
            dict_size += 1
            enlarge_in -= 1

            w = entry

            if enlarge_in == 0:
                enlarge_in = 2 ** num_bits
                num_bits += 1

############ /

MyLZString = LZString

@Command.register('SANKEY')
def sankey(cmd):
    for _ in -cmd.state.mute:
        collected = []
        name = cmd.get(0, "\n")
        for part in cmd.choose_b.condensed_sorted_parts():
            if part.kto != name:
                if part.value.typ == 'S':
                    line = '%s [%s] %s' % (part.kto, part.value.value, name)
                else:
                    line = '%s [%s] %s' % (name, part.value.value, part.kto)
                print(line)
                collected.append(line)
        try:
            from lzstring import LZString
        except ImportError:
            LZString = MyLZString
        s = LZString().compressToEncodedURIComponent("\n".join(collected))
        print("https://sankeymatic.com/build/?" + urllib.parse.urlencode(dict(i=s)))
