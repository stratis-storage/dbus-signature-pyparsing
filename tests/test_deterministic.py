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
Deterministic tests of signature parsing.
"""

import unittest

import pyparsing

from dbus_signature_pyparsing import Parser


class ParseTestCase(unittest.TestCase):
    """
    Test parsing various signatures.
    """

    _PARSER = Parser()

    def test_exception(self):
        """
        Test failure on some invalid strings.
        """
        parser = self._PARSER.PARSER
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("a", parseAll=True)
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("()", parseAll=True)
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("{}", parseAll=True)
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("{b}", parseAll=True)
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("a{b}", parseAll=True)
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("a{}", parseAll=True)
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("a{byy}", parseAll=True)
        with self.assertRaises(pyparsing.ParseException):
            parser.parseString("a{ayy}", parseAll=True)

    def test_length(self):
        """The limit counts ASCII type codes, not complete types."""
        parser = self._PARSER.PARSER
        for signature in ("i" * 255, "(" + "i" * 253 + ")"):
            with self.subTest(signature=signature):
                parser.parseString(signature, parseAll=True)
                with self.assertRaises(pyparsing.ParseException) as exc:
                    parser.parseString(signature + "i", parseAll=True)
                self.assertEqual(exc.exception.loc, 255)

    def test_depth(self):
        """Array and struct limits are independent and apply per branch."""
        parser = self._PARSER.PARSER
        arrays = "a" * 32 + "s"
        structs = "(" * 32 + "s" + ")" * 32
        for signature in (
            arrays + arrays,
            structs + structs,
            "a" * 32 + structs,
            "a(" + "a" * 31 + "i" + "a" * 31 + "s)",
            "a{s" * 32 + "v" + "}" * 32,
        ):
            with self.subTest(signature=signature):
                parser.parseString(signature, parseAll=True)
        for signature in (
            "a" + arrays,
            "(" + structs + ")",
            "a(i" + arrays + ")",
            "a{s" + arrays + "}",
            "a" * 254 + "s",
        ):
            with self.subTest(signature=signature):
                with self.assertRaises(pyparsing.ParseException):
                    parser.parseString(signature, parseAll=True)

    def test_embedded_parser(self):
        """Only check the signature, not surrounding text or rewritten tokens."""
        parser = Parser()
        parser.STRING.addParseAction(lambda: "replacement" * 255)
        prefix = "[" * 300
        suffix = "]" * 300
        wrapped = pyparsing.Literal(prefix) + parser.PARSER + suffix
        result = wrapped.parseString(prefix + "s" + suffix, parseAll=True)
        self.assertEqual(result[1], "replacement" * 255)
        parenthesized = "(" + parser.PARSER + ")"
        parenthesized.parseString("(" + "i " * 255 + ")", parseAll=True)
