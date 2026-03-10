package com.potion.notes.ui

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.potion.notes.data.AppDatabase
import com.potion.notes.data.NoteRepository
import com.potion.notes.viewmodel.NoteViewModel
import com.potion.notes.viewmodel.NoteViewModelFactory

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        val db = AppDatabase.getInstance(this)
        val repo = NoteRepository(db.noteDao())

        setContent {
            MaterialTheme {
                val vm: NoteViewModel = viewModel(factory = NoteViewModelFactory(repo))
                OfflineNotesScreen(vm)
            }
        }
    }
}

@Composable
private fun OfflineNotesScreen(vm: NoteViewModel) {
    val notes by vm.notes.collectAsState()
    val active by vm.active.collectAsState()

    var newTitle by remember { mutableStateOf("") }
    var titleDraft by remember { mutableStateOf("") }
    var markdownDraft by remember { mutableStateOf("") }

    Scaffold(modifier = Modifier.fillMaxSize()) { padding ->
        Column(modifier = Modifier.padding(padding).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = newTitle,
                    onValueChange = { newTitle = it },
                    modifier = Modifier.weight(1f),
                    label = { Text("New note title") }
                )
                Button(onClick = {
                    vm.createNote(newTitle)
                    newTitle = ""
                }) {
                    Text("Create")
                }
            }

            Text("Offline Notes", style = MaterialTheme.typography.titleLarge)

            LazyColumn(modifier = Modifier.weight(1f)) {
                items(notes) { note ->
                    Text(
                        text = "${note.id}: ${note.title}",
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable {
                                vm.selectNote(note.id)
                                titleDraft = note.title
                                markdownDraft = note.markdown
                            }
                            .padding(8.dp)
                    )
                }
            }

            if (active != null) {
                OutlinedTextField(
                    value = titleDraft,
                    onValueChange = { titleDraft = it },
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("Title") }
                )
                OutlinedTextField(
                    value = markdownDraft,
                    onValueChange = { markdownDraft = it },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 8,
                    label = { Text("Markdown") }
                )
                Button(onClick = { vm.saveActive(titleDraft, markdownDraft) }) {
                    Text("Save (Local Room DB)")
                }
            }
        }
    }
}
