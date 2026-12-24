// gradle run --args="khizana-lite.db ../words.txt"
package khizana

import java.io.File
import java.io.PrintStream
import java.sql.DriverManager
import org.sqlite.SQLiteConfig

/** For servers and desktop programs. Android has another driver: docs/DEVELOPERS.md. */
class JdbcDb(path: String) : Db {
    private val connection = DriverManager.getConnection("jdbc:sqlite:$path", SQLiteConfig().apply { setReadOnly(true) }.toProperties())

    override fun rows(sql: String, vararg args: Any): List<Map<String, Any?>> = connection.prepareStatement(sql).use { statement ->
        args.forEachIndexed { i, x -> statement.setObject(i + 1, x) }
        val result = statement.executeQuery()
        val columns = 1..result.metaData.columnCount
        buildList {
            while (result.next()) add(columns.associate { result.metaData.getColumnLabel(it) to long(result.getObject(it)) })
        }
    }

    /** JDBC gives small numbers as Int. */
    private fun long(x: Any?) = if (x is Int) x.toLong() else x
}

private fun ids(entries: List<Entry>) = entries.joinToString(" ") { it.id }

fun main(args: Array<String>) {
    System.setOut(PrintStream(System.out, true, "UTF-8"))
    val db = JdbcDb(args[0])
    for (word in File(args[1]).readLines()) {
        println("[$word]")
        println("  plain: ${plain(word)}")
        println("  keys: ${keys(word).joinToString(" ")}")
        for (root in roots(db, word)) println("  article $root: ${ids(article(db, root))}")
        for (prefix in listOf(false, true)) {
            val hits = search(db, word, prefix)
            println("  search ${fts(word, prefix)}: ${ids(hits)}")
            for (e in hits.take(3)) println("    ${e.title}, ${e.vol}/${e.page}: ${snippet(e.text, word, prefix)}")
        }
    }
    for (id in listOf("mukhtar-1673", "mukhtar-1", "tarifat-2083", "mukhtar-999999")) {
        val e = entry(db, id)
        println("$id -> " + if (e == null) "none" else "${e.id} ${e.head} | ${ids(neighbours(db, e))}")
    }
    for (b in books(db)) println("${b.grp} ${b.id} ${b.death_ah} ${b.entries}")
}
