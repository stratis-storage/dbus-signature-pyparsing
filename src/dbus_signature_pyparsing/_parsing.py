# Copyright 2016 Red Hat, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""
pyparsing based module for parsing a dbus method input or output signature.
"""

from pyparsing import Empty, Forward, Literal, OneOrMore, ParseException, ZeroOrMore

_MAX_LENGTH = 255
_MAX_DEPTH = 32


def _check_limits(source, start, _tokens):
    """Bound recursion before parsing, independently of user parse actions."""
    # Each scope remembers its enclosing array and struct depths. A new
    # member starts at those depths, not at the depth of its previous sibling.
    scopes = [(0, 0)]
    arrays = size = 0
    for index in range(start, len(source)):
        code = source[index]
        if code in " \n\r\t":
            continue  # Match pyparsing's default whitespace handling.
        if code not in "ybnqiuxtdhsogva(){}" or (code in ")}" and len(scopes) == 1):
            break  # The signature may be part of a larger expression.
        size += 1
        if size > _MAX_LENGTH:
            raise ParseException(
                source, index, f"Signature exceeds {_MAX_LENGTH} bytes"
            )
        if code == "a":
            arrays += 1
            if arrays > _MAX_DEPTH:
                raise ParseException(
                    source, index, f"Array nesting exceeds {_MAX_DEPTH}"
                )
            continue
        if code in "({":
            structs = scopes[-1][1] + (code == "(")
            if structs > _MAX_DEPTH:
                raise ParseException(
                    source, index, f"Struct nesting exceeds {_MAX_DEPTH}"
                )
            scopes.append((arrays, structs))
        elif code in ")}":
            scopes.pop()
        arrays = scopes[-1][0]


class Parser:
    """
    Parse a dbus signature using pyparsing.
    """

    def __init__(self):
        """
        Initializer.

        Instantiates the entire parser.

        All productions are public instance attributes.
        """
        self.BYTE = Literal("y")("BYTE")
        self.BOOLEAN = Literal("b")("BOOLEAN")
        self.INT16 = Literal("n")("INT16")
        self.UINT16 = Literal("q")("UINT16")
        self.INT32 = Literal("i")("INT32")
        self.UINT32 = Literal("u")("UINT32")
        self.INT64 = Literal("x")("INT64")
        self.UINT64 = Literal("t")("UINT64")
        self.DOUBLE = Literal("d")("DOUBLE")
        self.UNIX_FD = Literal("h")("UNIX_FD")

        self.STRING = Literal("s")("STRING")
        self.OBJECT_PATH = Literal("o")("OBJECT_PATH")
        self.SIGNATURE = Literal("g")("SIGNATURE")

        self.VARIANT = Literal("v")("VARIANT")

        self.CODE = (
            self.BYTE
            ^ self.BOOLEAN
            ^ self.DOUBLE
            ^ self.INT16
            ^ self.UINT16
            ^ self.INT32
            ^ self.UINT32
            ^ self.INT64
            ^ self.UINT64
            ^ self.UNIX_FD
            ^ self.STRING
            ^ self.OBJECT_PATH
            ^ self.SIGNATURE
            ^ self.VARIANT
        )

        self.COMPLETE = Forward()

        self.DICT_ENTRY = Literal("{") + self.CODE + self.COMPLETE + Literal("}")
        self.DICT_ENTRY.setName("DICT_ENTRY")

        # Recursive alternatives have distinct first characters. Longest-match
        # (^) would reparse each nested element to select an alternative.
        self.ARRAY = Literal("a") + (self.COMPLETE | self.DICT_ENTRY)
        self.ARRAY.setName("ARRAY")

        self.STRUCT = Literal("(") + OneOrMore(self.COMPLETE) + Literal(")")
        self.STRUCT.setName("STRUCT")

        self.COMPLETE <<= self.CODE | self.ARRAY | self.STRUCT
        limits = Empty().setParseAction(_check_limits, callDuringTry=True)
        self.PARSER = limits + ZeroOrMore(self.COMPLETE)
