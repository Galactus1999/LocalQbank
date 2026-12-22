#!/usr/bin/env python3
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one source anchor, found {count} in {path}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


def write_new_or_verify(path: Path, content: str, label: str) -> None:
    if path.exists():
        if path.read_text(encoding="utf-8") != content:
            raise SystemExit(f"FATAL {label}: existing file differs from expected content: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def patch(root: Path) -> None:
    base = root / "app/src/main/java/com/localqbank/library"
    parser = base / "StaticJsDataLiteralParser.kt"
    replace_once(
        parser,
        "    private var index = 0\n",
        "    private var index = 0\n    private var parsedNodes = 0\n",
        "parser node budget state",
    )
    replace_once(
        parser,
        "    fun parse(): Any? {\n        val value = parseValue(0)\n",
        "    fun parse(): Any? {\n        require(source.length <= MAX_SOURCE_CHARS) { \"JavaScript data source limit exceeded\" }\n        val value = parseValue(0)\n",
        "parser source-size bound",
    )
    replace_once(
        parser,
        "    private fun parseValue(depth: Int): Any? {\n        require(depth <= MAX_DEPTH) { \"JavaScript data nesting limit exceeded\" }\n",
        "    private fun parseValue(depth: Int): Any? {\n        require(depth <= MAX_DEPTH) { \"JavaScript data nesting limit exceeded\" }\n        parsedNodes++\n        require(parsedNodes <= MAX_NODES) { \"JavaScript data node limit exceeded\" }\n",
        "parser total-node bound",
    )
    replace_once(
        parser,
        "            skipTrivia()\n            val key = if (index < source.length",
        "            require(result.size < MAX_ITEMS) { \"JavaScript object member limit exceeded\" }\n            skipTrivia()\n            val key = if (index < source.length",
        "parser object-member bound",
    )
    replace_once(
        parser,
        "                result.append(c)\n                continue\n",
        "                result.append(c)\n                require(result.length <= MAX_STRING_CHARS) { \"JavaScript string limit exceeded\" }\n                continue\n",
        "parser unescaped-string bound",
    )
    replace_once(
        parser,
        "        private const val MAX_DEPTH = 64\n        private const val MAX_ITEMS = 250_000\n",
        "        private const val MAX_DEPTH = 64\n        private const val MAX_SOURCE_CHARS = 40 * 1024 * 1024\n        private const val MAX_NODES = 500_000\n        private const val MAX_ITEMS = 250_000\n",
        "parser aggregate resource limits",
    )

    sanitizer = base / "HtmlImportSanitizer.kt"
    replace_once(
        sanitizer,
        "            frame.removeAttr(\"src\")\n            frame.removeAttr(\"srcset\")\n",
        "            frame.removeAttr(\"src\")\n            frame.removeAttr(\"srcset\")\n            // Preserve parent DOM access for offline srcdoc extraction, but never execute\n            // provider-authored scripts or allow forms/popups in nested documents.\n            frame.attr(\"sandbox\", \"allow-same-origin\")\n",
        "nested iframe sandbox",
    )

    activity = base / "HtmlImportActivity.kt"
    replace_once(
        activity,
        "frame-src 'self'",
        "connect-src 'none'; form-action 'none'; object-src 'none'; frame-src 'self'",
        "HTML importer CSP form/object/connect restrictions",
    )

    tests = root / "app/src/test/java/com/localqbank/library"
    write_new_or_verify(
        tests / "StaticJsDataLiteralParserResourceLimitTest.kt",
        '''package com.localqbank.library

import org.junit.Assert.assertTrue
import org.junit.Test

class StaticJsDataLiteralParserResourceLimitTest {
    private fun assertRejected(source: String, message: String) {
        var rejected = false
        try {
            StaticJsDataLiteralParser(source).parse()
        } catch (_: IllegalArgumentException) {
            rejected = true
        }
        assertTrue(message, rejected)
    }

    @Test
    fun rejectsOversizedUnescapedStrings() {
        assertRejected("\\\"" + "a".repeat(1_000_001) + "\\\"", "Unescaped strings must obey MAX_STRING_CHARS")
    }

    @Test
    fun rejectsObjectsWithTooManyMembers() {
        val source = buildString {
            append('{')
            repeat(250_001) { index ->
                if (index > 0) append(',')
                append('k').append(index).append(':').append(index)
            }
            append('}')
        }
        assertRejected(source, "Object member count must be bounded")
    }

    @Test
    fun acceptsOrdinaryQBankDataLiterals() {
        val value = StaticJsDataLiteralParser("{tests:[{title:'Anatomy',questions:[{question:'Stem',options:['A','B'],},],}],}").parse()
        assertTrue(value is Map<*, *>)
    }
}
''',
        "parser resource regression tests",
    )
    write_new_or_verify(
        tests / "HtmlImportSanitizerEdgeCaseTest.kt",
        '''package com.localqbank.library

import org.jsoup.Jsoup
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class HtmlImportSanitizerEdgeCaseTest {
    @Test
    fun removesEntityEncodedJavascriptAndMalformedScriptEndTagVariants() {
        val html = """<a id="encoded" href="java&#x73;cript:alert(1)">open</a><script>window.pwned=true</script/>"""
        val document = Jsoup.parse(HtmlImportSanitizer.sanitize(html, "https://rovex.invalid/"))
        assertFalse(document.selectFirst("#encoded")!!.hasAttr("href"))
        assertTrue(document.select("script").isEmpty())
    }

    @Test
    fun nestedSrcdocFramesAreSandboxedWithoutScriptPermission() {
        val html = """<iframe srcdoc="&lt;div&gt;offline question&lt;/div&gt;"></iframe>"""
        val frame = Jsoup.parse(HtmlImportSanitizer.sanitize(html, "https://rovex.invalid/")).selectFirst("iframe")!!
        assertEquals("allow-same-origin", frame.attr("sandbox"))
        assertFalse(frame.attr("sandbox").contains("allow-scripts"))
        assertTrue(Jsoup.parse(frame.attr("srcdoc")).text().contains("offline question"))
    }
}
''',
        "HTML sanitizer edge-case tests",
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_p1_resource_guard_overlay.py <source-root>")
    patch(Path(sys.argv[1]))
    print("PASS: P1 HTML parser resource and nested-frame guards applied")
