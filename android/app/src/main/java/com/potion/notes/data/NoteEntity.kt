package com.potion.notes.data

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val title: String,
    val markdown: String,
    val noteMeta: String = "{}",
    val updatedAt: Long = System.currentTimeMillis()
)
