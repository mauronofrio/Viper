"""The interface of the expat parser. The parser itself is runtime/ext_xml.cpp."""
import sys
import types

import _xml

EXPAT_VERSION, version_info, native_encoding = "expat_2.6.4", (2, 6, 4), "UTF-8"
features = [("sizeof(XML_Char)", 1), ("sizeof(XML_LChar)", 1), ("XML_DTD", 0), ("XML_CONTEXT_BYTES", 1024), ("XML_NS", 0), ("XML_BLAP_MAX_AMP", 100), ("XML_BLAP_ACT_THRES", 8388608), ("XML_GE", 0)]
XML_PARAM_ENTITY_PARSING_NEVER, XML_PARAM_ENTITY_PARSING_UNLESS_STANDALONE, XML_PARAM_ENTITY_PARSING_ALWAYS = 0, 1, 2


class ExpatError(Exception):
    __module__ = "xml.parsers.expat"


error = ExpatError
_ERRORS = [
    ("NO_MEMORY", "out of memory"), ("SYNTAX", "syntax error"), ("NO_ELEMENTS", "no element found"), ("INVALID_TOKEN", "not well-formed (invalid token)"), ("UNCLOSED_TOKEN", "unclosed token"),
    ("PARTIAL_CHAR", "partial character"), ("TAG_MISMATCH", "mismatched tag"), ("DUPLICATE_ATTRIBUTE", "duplicate attribute"), ("JUNK_AFTER_DOC_ELEMENT", "junk after document element"),
    ("PARAM_ENTITY_REF", "illegal parameter entity reference"), ("UNDEFINED_ENTITY", "undefined entity"), ("RECURSIVE_ENTITY_REF", "recursive entity reference"), ("ASYNC_ENTITY", "asynchronous entity"),
    ("BAD_CHAR_REF", "reference to invalid character number"), ("BINARY_ENTITY_REF", "reference to binary entity"), ("ATTRIBUTE_EXTERNAL_ENTITY_REF", "reference to external entity in attribute"),
    ("MISPLACED_XML_PI", "XML or text declaration not at start of entity"), ("UNKNOWN_ENCODING", "unknown encoding"), ("INCORRECT_ENCODING", "encoding specified in XML declaration is incorrect"),
    ("UNCLOSED_CDATA_SECTION", "unclosed CDATA section"), ("EXTERNAL_ENTITY_HANDLING", "error in processing external entity reference"), ("NOT_STANDALONE", "document is not standalone"),
    ("UNEXPECTED_STATE", "unexpected parser state - please send a bug report"), ("ENTITY_DECLARED_IN_PE", "entity declared in parameter entity"), ("FEATURE_REQUIRES_XML_DTD", "requested feature requires XML_DTD support in Expat"),
    ("CANT_CHANGE_FEATURE_ONCE_PARSING", "cannot change setting once parsing has begun"), ("UNBOUND_PREFIX", "unbound prefix"), ("UNDECLARING_PREFIX", "must not undeclare prefix"), ("INCOMPLETE_PE", "incomplete markup in parameter entity"),
    ("XML_DECL", "XML declaration not well-formed"), ("TEXT_DECL", "text declaration not well-formed"), ("PUBLICID", "illegal character(s) in public id"), ("SUSPENDED", "parser suspended"), ("NOT_SUSPENDED", "parser not suspended"),
    ("ABORTED", "parsing aborted"), ("FINISHED", "parsing finished"), ("SUSPEND_PE", "cannot suspend in external parameter entity"),
    ("RESERVED_PREFIX_XML", "reserved prefix (xml) must not be undeclared or bound to another namespace name"), ("RESERVED_PREFIX_XMLNS", "reserved prefix (xmlns) must not be declared or undeclared"),
    ("RESERVED_NAMESPACE_URI", "prefix must not be bound to one of the reserved namespace names"), ("INVALID_ARGUMENT", "invalid argument"), ("NO_BUFFER", "a successful prior call to function XML_GetBuffer is required"),
    ("AMPLIFICATION_LIMIT_BREACH", "limit on input amplification factor (from DTD and entities) breached")]
errors = types.ModuleType("pyexpat.errors", "Constants used to describe error conditions.")
errors.codes, errors.messages = {}, {}
for _i, (_n, _t) in enumerate(_ERRORS, 1):
    setattr(errors, "XML_ERROR_" + _n, _t)
    errors.codes[_t], errors.messages[_i] = _i, _t
model = types.ModuleType("pyexpat.model", "Constants used to interpret content model information.")
for _i, _n in enumerate(("EMPTY", "ANY", "MIXED", "NAME", "CHOICE", "SEQ"), 1):
    setattr(model, "XML_CTYPE_" + _n, _i)
for _i, _n in enumerate(("NONE", "OPT", "REP", "PLUS")):
    setattr(model, "XML_CQUANT_" + _n, _i)
sys.modules["pyexpat.errors"], sys.modules["pyexpat.model"] = errors, model


def ErrorString(code, /): return errors.messages.get(code)


_HANDLERS = {n + "Handler": i for i, n in enumerate((
    "StartElement", "EndElement", "CharacterData", "Comment", "ProcessingInstruction", "StartNamespaceDecl", "EndNamespaceDecl", "StartCdataSection", "EndCdataSection", "XmlDecl", "StartDoctypeDecl", "EndDoctypeDecl",
    "ElementDecl", "AttlistDecl", "EntityDecl", "NotationDecl", "UnparsedEntityDecl", "SkippedEntity", "ExternalEntityRef", "Default", "NotStandalone"))}
_HANDLERS["DefaultHandlerExpand"] = _HANDLERS["DefaultHandler"]
_FLAGS = ("buffer_text", "namespace_prefixes", "ordered_attributes", "specified_attributes")


def _table(name):
    t = bytes(range(256)).decode(name, "replace")
    if len(t) != 256:
        raise ValueError("multi-byte encodings are not supported")
    return [c.encode() for c in t]


class XMLParserType:
    def __init__(self, encoding, sep, intern):
        d = self.__dict__
        d["_p"] = _xml.new(encoding, sep, _table)
        d["_args"], d["_base"], d["_defer"], d["_error"], d["intern"] = (sep,), None, True, None, intern
        d["buffer_size"] = 8192
        for n in _HANDLERS:
            d[n] = None
        for n in _FLAGS:
            d[n] = False

    def __setattr__(self, name, value):
        d = self.__dict__
        if name in _HANDLERS:
            _xml.set(self._p, _HANDLERS[name], value, name == "DefaultHandlerExpand")
        elif name in _FLAGS:
            value = bool(value)
            _xml.option(self._p, name, value)
        elif name == "buffer_size":
            if not isinstance(value, int):
                raise TypeError("buffer_size must be an integer")
            if value <= 0:
                raise ValueError("buffer_size must be greater than zero")
            _xml.option(self._p, name, value)
        elif name not in d:
            raise AttributeError(f"'pyexpat.xmlparser' object has no attribute '{name}'")
        d[name] = value

    def Parse(self, data, isfinal=False, /):
        if not isinstance(data, (str, bytes, bytearray, memoryview)):
            try:
                data = bytes(memoryview(data))
            except TypeError:
                raise TypeError(f"a bytes-like object is required, not '{type(data).__name__}'") from None
        code = _xml.parse(self._p, data, isfinal)
        if code:
            line, column, _ = _xml.where(self._p)
            self.__dict__["_error"] = code
            e = ExpatError(f"{errors.messages[code]}: line {line}, column {column}")
            e.code, e.lineno, e.offset = code, line, column
            raise e
        return 1

    def ParseFile(self, file, /):
        while True:
            data = file.read(2048)
            if not isinstance(data, (bytes, bytearray)):
                raise TypeError(f"read() did not return a bytes object (type={type(data).__name__})")
            r = self.Parse(data, not data)
            if not data:
                return r

    def SetBase(self, base, /):
        self.__dict__["_base"] = base
        _xml.option(self._p, "base", base)

    def GetBase(self): return self._base
    def GetInputContext(self): return _xml.context(self._p)
    def GetReparseDeferralEnabled(self): return self._defer

    def SetReparseDeferralEnabled(self, enabled, /):
        self.__dict__["_defer"] = bool(enabled)
        _xml.option(self._p, "defer", bool(enabled))

    def UseForeignDTD(self, flag=True, /): raise NotImplementedError("Viper: UseForeignDTD")

    def SetParamEntityParsing(self, flag, /):
        _xml.option(self._p, "pe", flag)
        return 1

    def ExternalEntityParserCreate(self, context, encoding=None, /):
        if context is None:
            raise NotImplementedError("Viper: parsing an external DTD")
        c = XMLParserType(encoding, *self._args, self.intern)
        for n in (*_FLAGS, "buffer_size"):
            setattr(c, n, getattr(self, n))
        for n in _HANDLERS:
            if self.__dict__[n] is not None:
                setattr(c, n, self.__dict__[n])
        _xml.child(self._p, c._p)
        return c

    @property
    def CurrentLineNumber(self): return _xml.where(self._p)[0]
    @property
    def CurrentColumnNumber(self): return _xml.where(self._p)[1]
    @property
    def CurrentByteIndex(self): return _xml.where(self._p)[2]
    ErrorLineNumber, ErrorColumnNumber, ErrorByteIndex = CurrentLineNumber, CurrentColumnNumber, CurrentByteIndex
    @property
    def ErrorCode(self): return self._error or 0
    @property
    def buffer_used(self): return _xml.used(self._p)


XMLParserType.__name__ = "xmlparser"
XMLParserType.__qualname__ = "xmlparser"
XMLParserType.__module__ = "pyexpat"


def ParserCreate(encoding=None, namespace_separator=None, intern=None):
    if encoding is not None and not isinstance(encoding, str):
        raise TypeError(f"ParserCreate() argument 'encoding' must be str or None, not {type(encoding).__name__}")
    if namespace_separator is not None:
        if not isinstance(namespace_separator, str):
            raise TypeError(f"ParserCreate() argument 'namespace_separator' must be str or None, not {type(namespace_separator).__name__}")
        if len(namespace_separator) > 1:
            raise ValueError("namespace_separator must be at most one character, omitted, or None")
    return XMLParserType(encoding, namespace_separator, {} if intern is None else intern)
