package com.potion.notes.data

import kotlinx.coroutines.flow.Flow

class NoteRepository(private val dao: NoteDao) {
    fun observeNotes(): Flow<List<NoteEntity>> = dao.observeAll()

    suspend fun create(title: String): Long {
        return dao.insert(NoteEntity(title = title, markdown = "## New note", noteMeta = """{"version":1,"editorMode":"block","themeId":"default-study"}"""))
    }

    suspend fun update(note: NoteEntity) {
        dao.update(note.copy(updatedAt = System.currentTimeMillis()))
    }

    suspend fun getById(id: Long): NoteEntity? = dao.getById(id)
}
