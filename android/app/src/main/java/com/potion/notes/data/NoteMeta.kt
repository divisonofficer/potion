package com.potion.notes.data

data class BlockStyleRef(
    val blockId: String,
    val blockType: String,
    val fontToken: String,
)

data class NoteMeta(
    val version: Int = 1,
    val editorMode: String = "block",
    val themeId: String = "default-study",
    val noteFontToken: String = "body.nanum-gothic",
    val blockOrder: List<String> = emptyList(),
    val blockStyles: List<BlockStyleRef> = emptyList(),
)
