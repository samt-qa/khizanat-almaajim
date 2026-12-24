// Look-up in the SQLite file of Khizanat al-Maajim. The SQL is explained in docs/DEVELOPERS.md.
// The other languages in examples/ have the same functions with the same results.
package khizana

import kotlin.math.max

/** The database driver. One small class for Android and one for the JVM: see docs/DEVELOPERS.md and Check.kt. */
interface Db {
    /** Column name to value: String, Long or null. */
    fun rows(sql: String, vararg args: Any): List<Map<String, Any?>>
}

class Entry(row: Map<String, Any?>) {
    val id: String by row
    val book: String by row
    val title: String by row
    val author: String by row
    val death_ah: Long? by row
    val pos: Long by row
    val root: String? by row
    val root_inferred: Long by row
    val head: String by row
    val text: String by row
    val vol: Long? by row
    val page: Long? by row
    val chapter: String? by row
    val section: Long by row
}

class Book(row: Map<String, Any?>) {
    val id: String by row
    val title: String by row
    val author: String by row
    val death_ah: Long? by row
    val grp: String by row
    val entries: Long by row
    val edition: String? by row
    val publisher: String? by row
}

private val MARKS = Regex("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")         // diacritics and tatweel
private val FOLD = "أإآٱىةؤئ".zip("اااايهوي").toMap()
private val HAMZA = "إآؤئءٱىیکة".zip("أأأأأاييكه").toMap()
private val WORD = Regex("[\\p{L}\\p{N}]+")

private const val ENTRY = """
    SELECT e.*, b.title, b.author, b.death_ah
    FROM entries e JOIN books b ON b.id = e.book"""

private fun String.swap(map: Map<Char, Char>) = map { map[it] ?: it }.joinToString("")

/** The spelling that the search index uses. Same as plain() in tools/build_sqlite.py. */
fun plain(text: String) = text.replace(MARKS, "").swap(FOLD)

private fun words(text: String) = WORD.findAll(plain(text).lowercase()).map { it.value }.toList()

/** What the user typed as an FTS5 query: every word quoted, all of them required. */
fun fts(text: String, prefix: Boolean = false): String {
    val w = words(text)
    val star = if (prefix && w.isNotEmpty() && w.last().codePointCount(0, w.last().length) > 2) "*" else ""
    return w.joinToString(" ") { "\"$it\"" } + star
}

/** The spellings that the root of a typed word may have in the table roots. */
fun keys(word: String): List<String> {
    val all = word.replace(MARKS, "").swap(HAMZA).filter { it in 'ء'..'ي' }
    return listOf(all, if (all.startsWith("ال")) all.drop(2) else "").filter { it.isNotEmpty() }.flatMap {
        val w = if (it[0] == 'ا') "أ" + it.drop(1) else it
        listOf(w) + when {
            w.length == 2 -> listOf(w + w[1])                                       // شد: شدد
            w.length == 3 && w[2] == 'ا' -> "ويأ".map { x -> w.take(2) + x }        // دعا: دعو
            w.length == 3 && w[1] == 'ا' -> "ويأ".map { x -> "${w[0]}$x${w[2]}" }   // قال: قول
            else -> listOf()
        }
    }
}

/** The roots that a typed word may stand for, the one with most entries first. */
fun roots(db: Db, word: String) = db.rows("""
    SELECT root FROM roots WHERE root IN (SELECT value FROM json_each(?))
    GROUP BY root ORDER BY count(*) DESC, root""", keys(word).joinToString(",", "[", "]") { "\"$it\"" }).map { it["root"] as String }

/** Everything said about a root, the oldest author first. */
fun article(db: Db, root: String) = db.rows("""$ENTRY
    WHERE e.n IN (SELECT n FROM roots WHERE root = ?)
    ORDER BY b.death_ah, e.n""", root).map(::Entry)

/** Entries that hold all the words, those with a word in the head first. Cut the text with snippet(). */
fun search(db: Db, text: String, prefix: Boolean = false, limit: Int = 20): List<Entry> {
    val query = fts(text, prefix)
    if (query.isEmpty()) return listOf()
    return db.rows("""$ENTRY
        JOIN (SELECT rowid AS n, bm25(search, 10, 1) AS score FROM search
              WHERE search MATCH ? ORDER BY score, rowid LIMIT ?) s ON s.n = e.n
        ORDER BY s.score, e.n""", query, limit.toLong()).map(::Entry)
}

/** A few words of the text around the first word that was searched for. */
fun snippet(text: String, query: String, prefix: Boolean = false, size: Int = 12): String {
    val parts = text.trim().split(Regex("\\s+"))
    val wanted = words(query)
    fun hit(w: String) = w in wanted || prefix && wanted.isNotEmpty() && w.startsWith(wanted.last())
    val start = max(0, parts.indexOfFirst { words(it).any(::hit) } - 4)
    return (if (start > 0) "… " else "") + parts.drop(start).take(size).joinToString(" ") +
        if (start + size < parts.size) " …" else ""
}

/** An entry by the id that the app has stored, also when a later release joined it to another. Null if unknown. */
fun entry(db: Db, id: String) = db.rows("""$ENTRY
    WHERE e.id = coalesce((SELECT new FROM moved WHERE old = ?), ?)""", id, id).firstOrNull()?.let(::Entry)

/** The entries before and after this one in the same dictionary. */
fun neighbours(db: Db, e: Entry) = db.rows("""$ENTRY
    WHERE e.book = ? AND e.pos IN (? - 1, ? + 1) ORDER BY e.pos""", e.book, e.pos, e.pos).map(::Entry)

fun books(db: Db) = db.rows("SELECT * FROM books ORDER BY grp, death_ah, id").map(::Book)
