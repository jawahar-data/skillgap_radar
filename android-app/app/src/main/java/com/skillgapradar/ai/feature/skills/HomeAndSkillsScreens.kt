package com.skillgapradar.ai.feature.skills

import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.skillgapradar.ai.core.theme.*
import com.skillgapradar.ai.core.ui.*
import com.skillgapradar.ai.data.model.SkillGapItemDto
import com.skillgapradar.ai.feature.AppUiState

@Composable
fun HomeDashboardScreen(
    state: AppUiState,
    onRefresh: () -> Unit,
    onOpenSkills: () -> Unit,
    onOpenJobs: () -> Unit,
    onOpenResume: () -> Unit,
    onOpenUpgrade: () -> Unit
) {
    val gap = state.gapAnalysis
    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 16.dp),
        contentPadding = PaddingValues(vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        item {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Column {
                    Text(
                        "Hi, ${state.me?.user?.fullName?.split(" ")?.firstOrNull() ?: "Learner"}",
                        style = MaterialTheme.typography.headlineMedium
                    )
                    Text(
                        if (state.me?.user?.isPremium == true) "Premium Plan Active" else "Free Plan",
                        style = MaterialTheme.typography.labelMedium,
                        color = if (state.me?.user?.isPremium == true) StatusVerifiedGreen else MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                IconButton(onClick = onRefresh) { Icon(Icons.Default.Refresh, contentDescription = "Refresh") }
            }
        }

        if (state.isLoading && gap == null) {
            item { LoadingStateCard() }
        } else if (gap == null || gap.targetRoleTitle == null) {
            item {
                EmptyStateCard(
                    title = "Select your target career",
                    message = "Pick a role like Data Engineer or AI Engineer and add your skills to see your gap radar.",
                    actionLabel = "Choose Role",
                    onAction = onOpenSkills
                )
            }
        } else {
            item {
                ReadinessHeroCard(
                    roleTitle = gap.targetRoleTitle,
                    readinessPct = gap.readinessScore,
                    existingCount = gap.existingCount,
                    improveCount = gap.improveCount,
                    missingCount = gap.missingCount,
                    simulatedJobsCount = gap.simulatedJobsIncluded
                )
            }
        }

        item {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                QuickActionCard("Upload Resume", Icons.Default.UploadFile, Modifier.weight(1f), onOpenResume)
                QuickActionCard("Explore Jobs", Icons.Default.Work, Modifier.weight(1f), onOpenJobs)
            }
        }

        if (state.me?.user?.isPremium != true) {
            item {
                PremiumLockBanner(
                    title = "Unlock Adaptive Roadmap & Courses",
                    subtitle = "Get ranked free/paid courses, YouTube picks, detailed job-match percentages, assessments, and the What-If simulator.",
                    onUpgradeClick = onOpenUpgrade
                )
            }
        }

        val topPriorities = ((gap?.missingSkills ?: emptyList()) + (gap?.skillsToImprove ?: emptyList()))
            .sortedByDescending { it.priorityScore }
            .take(5)
        if (topPriorities.isNotEmpty()) {
            item { Text("Top Skills to Focus Next", style = MaterialTheme.typography.titleLarge) }
            items(topPriorities, key = { it.skillId }) { item ->
                SkillGapCard(item)
            }
        }
    }
}

@Composable
private fun QuickActionCard(
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    ElevatedCard(onClick = onClick, modifier = modifier, shape = RoundedCornerShape(16.dp)) {
        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, contentDescription = null, tint = AccentBlue)
            Spacer(Modifier.width(8.dp))
            Text(label, style = MaterialTheme.typography.titleMedium, maxLines = 1)
        }
    }
}

@Composable
fun SkillGapCard(item: SkillGapItemDto) {
    val (color, statusLabel) = when (item.status) {
        "existing" -> StatusVerifiedGreen to if (item.isVerified) "Verified" else "Ready"
        "improve" -> StatusImproveAmber to "Improve"
        "missing" -> StatusCriticalRed to "Missing Gap"
        else -> StatusOptionalSlate to "Optional"
    }
    Card(
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(Modifier.padding(14.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text(item.name, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                StatusBadge(statusLabel, color)
            }
            Spacer(Modifier.height(6.dp))
            LinearProgressIndicator(
                progress = { (item.currentProficiency / item.targetProficiency.coerceAtLeast(1).toFloat()).coerceIn(0f, 1f) },
                modifier = Modifier.fillMaxWidth().height(6.dp),
                color = color,
                trackColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.25f)
            )
            Spacer(Modifier.height(6.dp))
            Text(
                "Priority ${item.priorityScore.toInt()} • Demand ${item.marketDemandPct.toInt()}% • ~${item.estimatedHours}h",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(4.dp))
            Text(item.explanation, style = MaterialTheme.typography.bodyMedium)
            if (item.prerequisites.isNotEmpty()) {
                Spacer(Modifier.height(4.dp))
                Text(
                    "Prerequisites: ${item.prerequisites.joinToString(", ")}",
                    style = MaterialTheme.typography.labelMedium,
                    color = AccentBlue
                )
            }
        }
    }
}

@Composable
fun SkillsHubScreen(
    state: AppUiState,
    onSelectRole: (String) -> Unit,
    onSaveSkills: (Map<String, Int>) -> Unit,
    onUploadResume: (ByteArray, String, String, Boolean) -> Unit,
    onConfirmResume: (String, List<Map<String, Any>>) -> Unit
) {
    var tab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Gap Radar", "Career Goal", "My Skills", "Resume")

    Column(Modifier.fillMaxSize()) {
        TabRow(selectedTabIndex = tab) {
            tabs.forEachIndexed { idx, title ->
                Tab(selected = tab == idx, onClick = { tab = idx }, text = { Text(title, maxLines = 1) })
            }
        }
        when (tab) {
            0 -> GapListTab(state)
            1 -> CareerSelectionTab(state, onSelectRole)
            2 -> ManualSkillsTab(state, onSaveSkills)
            3 -> ResumeUploadTab(state, onUploadResume, onConfirmResume)
        }
    }
}

@Composable
private fun GapListTab(state: AppUiState) {
    val gap = state.gapAnalysis
    if (gap == null || gap.targetRoleTitle == null) {
        Box(Modifier.padding(16.dp)) {
            EmptyStateCard("No analysis yet", "Switch to 'Career Goal' to choose a target role first.")
        }
        return
    }
    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 16.dp),
        contentPadding = PaddingValues(vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        item {
            ReadinessHeroCard(gap.targetRoleTitle, gap.readinessScore, gap.existingCount, gap.improveCount, gap.missingCount, gap.simulatedJobsIncluded)
        }
        if (gap.missingSkills.isNotEmpty()) {
            item { Text("Missing Skills (${gap.missingCount})", style = MaterialTheme.typography.titleLarge, color = StatusCriticalRed) }
            items(gap.missingSkills, key = { it.skillId }) { SkillGapCard(it) }
        }
        if (gap.skillsToImprove.isNotEmpty()) {
            item { Text("Skills to Improve (${gap.improveCount})", style = MaterialTheme.typography.titleLarge, color = StatusImproveAmber) }
            items(gap.skillsToImprove, key = { it.skillId }) { SkillGapCard(it) }
        }
        if (gap.existingSkills.isNotEmpty()) {
            item { Text("Existing Skills (${gap.existingCount})", style = MaterialTheme.typography.titleLarge, color = StatusVerifiedGreen) }
            items(gap.existingSkills, key = { it.skillId }) { SkillGapCard(it) }
        }
        if (gap.optionalSkills.isNotEmpty()) {
            item { Text("Optional Accelerators (${gap.optionalCount})", style = MaterialTheme.typography.titleLarge) }
            items(gap.optionalSkills, key = { it.skillId }) { SkillGapCard(it) }
        }
    }
}

@Composable
private fun CareerSelectionTab(state: AppUiState, onSelectRole: (String) -> Unit) {
    val currentId = state.me?.profile?.targetRoleId
    LazyColumn(
        Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        items(state.careers, key = { it.id }) { role ->
            val selected = role.id == currentId
            Card(
                onClick = { onSelectRole(role.id) },
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(
                    containerColor = if (selected) AccentBlue.copy(alpha = 0.2f) else MaterialTheme.colorScheme.surfaceVariant
                ),
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(role.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        Text("${role.category} • ${role.skillCount} mapped skills", style = MaterialTheme.typography.labelMedium, color = AccentBlue)
                        Spacer(Modifier.height(4.dp))
                        Text(role.description, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (selected) Icon(Icons.Default.CheckCircle, contentDescription = "Selected", tint = AccentBlue)
                }
            }
        }
    }
}

@Composable
private fun ManualSkillsTab(state: AppUiState, onSaveSkills: (Map<String, Int>) -> Unit) {
    var search by remember { mutableStateOf("") }
    val selected = remember(state.mySkills) {
        mutableStateMapOf<String, Int>().apply {
            state.mySkills.forEach { put(it.skillId, it.proficiencyLevel) }
        }
    }
    val filtered = state.allSkills.filter {
        search.isBlank() || it.name.contains(search, ignoreCase = true) || it.category.contains(search, ignoreCase = true)
    }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        OutlinedTextField(
            value = search,
            onValueChange = { search = it },
            label = { Text("Search skills...") },
            leadingIcon = { Icon(Icons.Default.Search, null) },
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(8.dp))
        Button(
            onClick = { onSaveSkills(selected.toMap()) },
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Save ${selected.size} Selected Skill(s)")
        }
        Spacer(Modifier.height(8.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(filtered, key = { it.id }) { skill ->
                val isChecked = selected.containsKey(skill.id)
                val level = selected[skill.id] ?: 50
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                    Column(Modifier.padding(12.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(
                                checked = isChecked,
                                onCheckedChange = { checked ->
                                    if (checked) selected[skill.id] = 50 else selected.remove(skill.id)
                                }
                            )
                            Column(Modifier.weight(1f)) {
                                Text(skill.name, style = MaterialTheme.typography.titleMedium)
                                Text(skill.category, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            if (isChecked) Text("$level%", fontWeight = FontWeight.Bold, color = AccentBlue)
                        }
                        if (isChecked) {
                            Slider(
                                value = level.toFloat(),
                                onValueChange = { selected[skill.id] = it.toInt() },
                                valueRange = 10f..100f
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ResumeUploadTab(
    state: AppUiState,
    onUploadResume: (ByteArray, String, String, Boolean) -> Unit,
    onConfirmResume: (String, List<Map<String, Any>>) -> Unit
) {
    val context = LocalContext.current
    var consentChecked by remember { mutableStateOf(state.me?.profile?.resumeConsent == true) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri != null && consentChecked) {
            val mime = context.contentResolver.getType(uri) ?: "application/pdf"
            var filename = "resume.pdf"
            context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
                val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (idx >= 0 && cursor.moveToFirst()) filename = cursor.getString(idx)
            }
            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
            if (bytes != null) onUploadResume(bytes, filename, mime, true)
        }
    }

    LazyColumn(
        Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant), shape = RoundedCornerShape(16.dp)) {
                Column(Modifier.padding(16.dp)) {
                    Text("Upload PDF or DOCX Resume", style = MaterialTheme.typography.titleLarge)
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "Resumes are parsed only after your consent to extract and normalise technical skills (e.g. Postgres → PostgreSQL, Spark → Apache Spark). You confirm everything before saving.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(Modifier.height(10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(checked = consentChecked, onCheckedChange = { consentChecked = it })
                        Text("I consent to parsing my resume for skill extraction.", style = MaterialTheme.typography.bodyMedium)
                    }
                    Spacer(Modifier.height(8.dp))
                    Button(
                        enabled = consentChecked && !state.isLoading,
                        onClick = {
                            picker.launch(
                                arrayOf(
                                    "application/pdf",
                                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                                )
                            )
                        },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Icon(Icons.Default.UploadFile, null)
                        Spacer(Modifier.width(8.dp))
                        Text("Choose Resume File")
                    }
                }
            }
        }

        val parsed = state.lastResume
        if (parsed != null) {
            @Suppress("UNCHECKED_CAST")
            val extracted = (parsed.parsedData?.get("skills") as? List<Map<String, Any>>) ?: emptyList()
            item {
                Card(colors = CardDefaults.cardColors(containerColor = StatusVerifiedGreen.copy(alpha = 0.12f))) {
                    Column(Modifier.padding(16.dp)) {
                        Text("Extracted ${extracted.size} skill(s) from ${parsed.originalFilename}", style = MaterialTheme.typography.titleMedium)
                        Spacer(Modifier.height(8.dp))
                        extracted.forEach { sk ->
                            Text("• ${sk["name"]} (matched '${sk["matched_term"]}')", style = MaterialTheme.typography.bodyMedium)
                        }
                        Spacer(Modifier.height(12.dp))
                        Button(
                            onClick = {
                                val confirmed = extracted.map {
                                    mapOf("skill_id" to (it["skill_id"] ?: ""), "proficiency_level" to 50)
                                }
                                onConfirmResume(parsed.id, confirmed)
                            },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text("Confirm & Save Skills to Profile")
                        }
                    }
                }
            }
        }
    }
}
