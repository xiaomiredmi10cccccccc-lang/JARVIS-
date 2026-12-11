package com.sai.app.ui.components

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.min

// ==========================================
// S.A.I THEMES & ACCENTS
// ==========================================
enum class SAITheme(val accentColor: Color, val secondaryAccent: Color) {
    DARK_BLUE(Color(0xFF00D4FF), Color(0xFF00FF88)),
    TEAL(Color(0xFF14B8A6), Color(0xFF06B6D4)),
    PURPLE(Color(0xFF8B5CF6), Color(0xFFEC4899))
}

// ==========================================
// MENU ITEM DEFINITION
// ==========================================
data class SidebarMenuItem(
    val id: String,
    val titleTg: String,
    val titleRu: String,
    val titleEn: String,
    val icon: ImageVector,
    val badgeCount: Int? = null,
    val hasNotification: Boolean = false,
    val children: List<SidebarMenuItem> = emptyList()
)

fun getSAIMenuItems() = listOf(
    SidebarMenuItem("chat", "Ёрдамчӣ", "Помощник", "Assistant", Icons.Outlined.ChatBubbleOutline, hasNotification = true),
    SidebarMenuItem("voice", "Овоз", "Голос", "Voice Engine", Icons.Outlined.Mic),
    SidebarMenuItem("memory", "Хотира", "Память", "Memory", Icons.Outlined.Memory),
    SidebarMenuItem("files", "Файлҳо", "Файлы", "Files", Icons.Outlined.FolderOpen, badgeCount = 12),
    SidebarMenuItem("phone", "Идоракунии телефон", "Управление телефоном", "Phone Control", Icons.Outlined.PhoneAndroid),
    SidebarMenuItem("themes", "Мавзӯъҳо", "Темы", "Themes", Icons.Outlined.Palette),
    SidebarMenuItem("language", "Забон", "Язык", "Language", Icons.Outlined.Language),
    SidebarMenuItem("pin", "Қулфи PIN", "PIN-код", "PIN Lock", Icons.Outlined.Lock),
    SidebarMenuItem("settings", "Танзимот", "Настройки", "Settings", Icons.Outlined.Settings),
    SidebarMenuItem("about", "Дар бораи барнома", "О программе", "About", Icons.Outlined.Info)
)

// ==========================================
// GLASSY SIDEBAR COMPOSABLE
// ==========================================
@Composable
fun GlassSidebar(
    currentTheme: SAITheme = SAITheme.DARK_BLUE,
    currentLanguage: String = "tg", // "tg", "ru", "en"
    selectedItemId: String = "chat",
    onItemSelected: (String) -> Unit,
    onActionClicked: (String) -> Unit,
    onDismiss: () -> Unit
) {
    var isExpanded by remember { mutableStateOf(true) }
    var searchQuery by remember { mutableStateOf("") }
    val haptic = LocalHapticFeedback.current

    val allItems = remember { getSAIMenuItems() }
    val filteredItems = remember(searchQuery) {
        if (searchQuery.isBlank()) allItems
        else allItems.filter {
            when (currentLanguage) {
                "ru" -> it.titleRu.contains(searchQuery, ignoreCase = true)
                "en" -> it.titleEn.contains(searchQuery, ignoreCase = true)
                else -> it.titleTg.contains(searchQuery, ignoreCase = true)
            }
        }
    }

    val targetWidth = if (isExpanded) 300.dp else 64.dp
    val animatedWidth by animateDpAsState(
        targetValue = targetWidth,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessMedium)
    )

    Box(
        modifier = Modifier
            .fillMaxHeight()
            .width(animatedWidth)
            .background(
                brush = Brush.verticalGradient(
                    colors = listOf(
                        Color.White.copy(alpha = 0.16f),
                        Color.White.copy(alpha = 0.06f)
                    )
                ),
                shape = RoundedCornerShape(topStart = 28.dp, bottomStart = 28.dp)
            )
            .border(
                width = 1.dp,
                brush = Brush.verticalGradient(
                    colors = listOf(
                        Color.White.copy(alpha = 0.4f),
                        Color.White.copy(alpha = 0.08f)
                    )
                ),
                shape = RoundedCornerShape(topStart = 28.dp, bottomStart = 28.dp)
            )
            .shadow(blurRadius = 24.dp, spread = 0.dp, color = Color.Black.copy(alpha = 0.35f))
            .padding(8.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            // Header / Logo
            Spacer(modifier = Modifier.height(12.dp))
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = if (isExpanded) Arrangement.SpaceBetween else Arrangement.Center
            ) {
                Box(
                    modifier = Modifier
                        .size(if (isExpanded) 40.dp else 48.dp)
                        .background(currentTheme.accentColor.copy(alpha = 0.2f), CircleShape)
                        .border(1.dp, currentTheme.accentColor.copy(alpha = 0.6f), CircleShape)
                        .pointerInput(Unit) {
                            detectTapGestures(
                                onTap = {
                                    haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                    isExpanded = !isExpanded
                                }
                            )
                        },
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "S",
                        color = Color.White,
                        fontSize = 18.sp
                    )
                }

                AnimatedVisibility(
                    visible = isExpanded,
                    enter = fadeIn() + expandHorizontally(),
                    exit = fadeOut() + shrinkHorizontally()
                ) {
                    Column(modifier = Modifier.padding(start = 8.dp).weight(1f)) {
                        Text(
                            text = "S.A.I",
                            color = Color.White.copy(alpha = 0.9f),
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = when (currentLanguage) {
                                "ru" -> "Личный помощник"
                                "en" -> "Personal assistant"
                                else -> "Ёрдамчии шахсӣ"
                            },
                            color = Color.White.copy(alpha = 0.6f),
                            fontSize = 12.sp
                        )
                    }
                }

                AnimatedVisibility(
                    visible = isExpanded,
                    enter = fadeIn(),
                    exit = fadeOut()
                ) {
                    IconButton(onClick = { isExpanded = false }) {
                        Icon(
                            imageVector = Icons.Default.ChevronLeft,
                            contentDescription = "Collapse",
                            tint = Color.White.copy(alpha = 0.7f)
                        )
                    }
                }
            }

            // Search Field (Expanded only)
            AnimatedVisibility(
                visible = isExpanded,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                Column {
                    Spacer(modifier = Modifier.height(16.dp))
                    OutlinedTextField(
                        value = searchQuery,
                        onValueChange = { searchQuery = it },
                        placeholder = {
                            Text(
                                text = when (currentLanguage) {
                                    "ru" -> "Поиск..."
                                    "en" -> "Search..."
                                    else -> "Ҷустуҷӯ…"
                                },
                                color = Color.White.copy(alpha = 0.4f),
                                fontSize = 14.sp
                            )
                        },
                        leadingIcon = {
                            Icon(Icons.Default.Search, contentDescription = null, tint = Color.White.copy(alpha = 0.6f))
                        },
                        shape = RoundedCornerShape(14.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = Color.White.copy(alpha = 0.08f),
                            unfocusedContainerColor = Color.White.copy(alpha = 0.08f),
                            focusedBorderColor = currentTheme.accentColor.copy(alpha = 0.5f),
                            unfocusedBorderColor = Color.Transparent,
                            focusedTextColor = Color.White,
                            unfocusedTextColor = Color.White
                        ),
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(44.dp),
                        singleLine = true
                    )
                }
            }

            Spacer(modifier = Modifier.height(16.dp))

            // Menu Items List
            filteredItems.forEach { item ->
                val isSelected = item.id == selectedItemId
                SidebarRow(
                    item = item,
                    isExpanded = isExpanded,
                    isSelected = isSelected,
                    accentColor = currentTheme.accentColor,
                    currentLanguage = currentLanguage,
                    onClick = {
                        haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        onItemSelected(item.id)
                    }
                )
                Spacer(modifier = Modifier.height(6.dp))
            }

            Spacer(modifier = Modifier.weight(1f))

            // Bottom Card
            AnimatedVisibility(
                visible = isExpanded,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                Column(modifier = Modifier.fillMaxWidth()) {
                    Spacer(modifier = Modifier.height(12.dp))
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(Color.White.copy(alpha = 0.08f), RoundedCornerShape(20.dp))
                            .padding(12.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Box(
                                    modifier = Modifier
                                        .size(36.dp)
                                        .background(currentTheme.accentColor.copy(alpha = 0.3f), CircleShape),
                                    contentAlignment = Alignment.Center
                                ) {
                                    CircularProgressIndicator(
                                        progress = { 0.85f },
                                        modifier = Modifier.size(28.dp),
                                        color = currentTheme.accentColor,
                                        trackColor = Color.White.copy(alpha = 0.1f),
                                        strokeWidth = 3.dp,
                                    )
                                }
                                Spacer(modifier = Modifier.width(10.dp))
                                Column {
                                    Text(
                                        text = "S.A.I Core 2026",
                                        color = Color.White.copy(alpha = 0.9f),
                                        fontSize = 13.sp,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    Text(
                                        text = "Active • v2.6",
                                        color = Color.White.copy(alpha = 0.5f),
                                        fontSize = 11.sp
                                    )
                                }
                            }

                            IconButton(onClick = { onActionClicked("reset") }) {
                                Icon(
                                    imageVector = Icons.Default.Refresh,
                                    contentDescription = "Reset",
                                    tint = Color.White.copy(alpha = 0.7f),
                                    modifier = Modifier.size(20.dp)
                                )
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(12.dp))
        }
    }
}

// ==========================================
// SIDEBAR ROW COMPOSABLE
// ==========================================
@Composable
fun SidebarRow(
    item: SidebarMenuItem,
    isExpanded: Boolean,
    isSelected: Boolean,
    accentColor: Color,
    currentLanguage: String,
    onClick: () -> Unit
) {
    val backgroundColor = if (isSelected) Color.White else Color.White.copy(alpha = 0.08f)
    val contentColor = if (isSelected) Color(0xFF0B1220) else Color.White.copy(alpha = 0.9f)
    val iconTint = if (isSelected) Color(0xFF0B1220) else Color.White.copy(alpha = 0.8f)

    val title = when (currentLanguage) {
        "ru" -> item.titleRu
        "en" -> item.titleEn
        else -> item.titleTg
    }

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(48.dp)
            .clip(RoundedCornerShape(16.dp))
            .background(backgroundColor)
            .clickable(onClick = onClick)
            .padding(horizontal = if (isExpanded) 12.dp else 0.dp),
        contentAlignment = if (isExpanded) Alignment.CenterStart else Alignment.Center
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = if (isExpanded) Arrangement.Start else Arrangement.Center,
            modifier = Modifier.fillMaxWidth()
        ) {
            Box(contentAlignment = Alignment.TopEnd) {
                Icon(
                    imageVector = item.icon,
                    contentDescription = title,
                    tint = iconTint,
                    modifier = Modifier.size(22.dp)
                )
                if (item.hasNotification && !isExpanded) {
                    Box(
                        modifier = Modifier
                            .size(8.dp)
                            .background(Color(0xFFFF9800), CircleShape)
                    )
                }
            }

            AnimatedVisibility(
                visible = isExpanded,
                enter = fadeIn() + expandHorizontally(),
                exit = fadeOut() + shrinkHorizontally()
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(start = 12.dp),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = title,
                        color = contentColor,
                        fontSize = 15.sp,
                        fontWeight = if (isSelected) FontWeight.Medium else FontWeight.Normal,
                        maxLines = 1,
                        modifier = Modifier.weight(1f)
                    )

                    if (item.badgeCount != null) {
                        Badge(
                            containerColor = accentColor.copy(alpha = 0.3f),
                            contentColor = Color.White
                        ) {
                            Text(text = item.badgeCount.toString(), fontSize = 11.sp)
                        }
                    } else if (item.hasNotification) {
                        Box(
                            modifier = Modifier
                                .size(8.dp)
                                .background(Color(0xFFFF9800), CircleShape)
                        )
                    }
                }
            }
        }
    }
}
