package com.potion.notes.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.potion.notes.data.NoteEntity
import com.potion.notes.data.NoteRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NoteViewModel(private val repo: NoteRepository) : ViewModel() {
    val notes = repo.observeNotes().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    private val _active = MutableStateFlow<NoteEntity?>(null)
    val active: StateFlow<NoteEntity?> = _active.asStateFlow()

    fun createNote(title: String) {
        if (title.isBlank()) return
        viewModelScope.launch {
            val id = repo.create(title.trim())
            _active.value = repo.getById(id)
        }
    }

    fun selectNote(id: Long) {
        viewModelScope.launch {
            _active.value = repo.getById(id)
        }
    }

    fun saveActive(title: String, markdown: String) {
        val current = _active.value ?: return
        viewModelScope.launch {
            val updated = current.copy(title = title, markdown = markdown)
            repo.update(updated)
            _active.value = repo.getById(current.id)
        }
    }
}

class NoteViewModelFactory(private val repo: NoteRepository) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        return NoteViewModel(repo) as T
    }
}
