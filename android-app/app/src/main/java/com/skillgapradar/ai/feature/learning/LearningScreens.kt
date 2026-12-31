package com.skillgapradar.ai.feature.learning

import android.content.Intent
import android.net.Uri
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
import com.skillgapradar.ai.feature.AppUiState

@Composable
fun LearningHubScreen(
    state: AppUiState,
    onLoadPremium: (Boolean?) -> Unit,
    onLoadYouTube: (String) -> Unit,
    onGenerateRoadmap: () -> Unit,
    onUpdateTask: (String, String) -> Unit,
    onOpenAssessment: (String) -> Unit,
    onSubmitAssessment: (String, Map<String, String>) -> Unit,
    onSimulate: (List<String>) -> Unit,
    onOpenUpgrade: () -> Unit
) {
    if (state.me?.user?.isPremium != true) {
        Box(Modifier.fillMaxSize().padding(20.dp), contentAlignment = Alignment.Center) {
            PremiumLockBanner(
                title = "Premium Learning Suite",
                subtitle = "Upgrade to unlock personalised courses, YouTube tutorial picks, dynamic prerequisite-ordered roadmaps, skill assessments, and the What-If Career Simulator.",
                onUpgradeClick = onOpenUpgrade
            )
        }
        return
    }

    LaunchedEffect(Unit) { onLoadPremium(null) }

    var tab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Roadmap", "Courses", "YouTube", "Quiz", "What-If")

    Column(Modifier.fillMaxSize()) {
        ScrollableTabRow(selectedTabIndex = tab, edgePadding = 8.dp) {
            tabs.forEachIndexed { idx, t ->
                Tab(selected = tab == idx, onClick = { tab = idx }, text = { Text(t) })
            }
        }
        when (tab) {
            0 -> RoadmapTab(state, onGenerateRoadmap, onUpdateTask)
            1 -> CoursesTab(state, onLoadPremium)
            2 -> YouTubeTab(state, onLoadYouTube)
            3 -> AssessmentsTab(state, onOpenAssessment, onSubmitAssessment)
            4 -> SimulatorTab(state, onSimulate)
        }
    }
}

@Composable
private fun RoadmapTab(state: AppUiState, onGenerate: () -> Unit, onUpdateTask: (String, String) -> Unit) {
    val rm = state.roadmap
    LazyColumn(
        Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(rm?.title ?: "Adaptive Learning Roadmap", style = MaterialTheme.typography.titleLarge)
                    if (rm != null) {
                        Text(
                            "${rm.completionPct.toInt()}% done • ~${rm.estimatedWeeks} weeks (${rm.weeklyHours}h/wk) • ${rm.hoursLogged}h logged",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
                FilledTonalButton(onClick = onGenerate) { Text("Regenerate") }
            }
        }
        if (rm != null) {
            item {
                LinearProgressIndicator(
                    progress = { (rm.completionPct / 100.0).toFloat().coerceIn(0f, 1f) },
                    modifier = Modifier.fillMaxWidth().height(8.dp),
                    color = StatusVerifiedGreen
                )
            }
            rm.phases.forEach { phase ->
                item { Text(phase.title, style = MaterialTheme.typography.titleMedium, color = AccentBlue) }
                items(phase.tasks, key = { it.id }) { task ->
                    val color = when (task.status) {
                        "verified" -> StatusVerifiedGreen
                        "completed" -> AccentBlue
                        "needs_revision" -> StatusCriticalRed
                        "in_progress" -> StatusImproveAmber
                        else -> StatusOptionalSlate
                    }
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                        Column(Modifier.padding(14.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text("Wk ${task.weekNumber} • ${task.title}", style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                                StatusBadge(task.status.replace("_", " "), color)
                            }
                            Spacer(Modifier.height(4.dp))
                            Text(task.practicalExercise, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Spacer(Modifier.height(8.dp))
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                if (task.status != "completed" && task.status != "verified") {
                                    TextButton(onClick = { onUpdateTask(task.id, "in_progress") }) { Text("Start") }
                                    Button(onClick = { onUpdateTask(task.id, "completed") }) { Text("Complete") }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun CoursesTab(state: AppUiState, onFilter: (Boolean?) -> Unit) {
    val context = LocalContext.current
    var freeOnly by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(
                selected = freeOnly,
                onClick = { freeOnly = !freeOnly; onFilter(if (freeOnly) true else null) },
                label = { Text("Free only") }
            )
        }
        Spacer(Modifier.height(8.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(state.courses, key = { it.id }) { res ->
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                    Column(Modifier.padding(14.dp)) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(res.title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                            StatusBadge(if (res.isFree) "Free" else "₹${res.price?.toInt() ?: "?"}", if (res.isFree) StatusVerifiedGreen else StatusImproveAmber)
                        }
                        Text("${res.provider} • ${res.difficulty} • ${res.durationHours ?: "?"}h", style = MaterialTheme.typography.labelMedium, color = AccentBlue)
                        Spacer(Modifier.height(4.dp))
                        Text(res.description, maxLines = 3, style = MaterialTheme.typography.bodyMedium)
                        res.availabilityNote?.let {
                            Text(it, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Spacer(Modifier.height(8.dp))
                        Button(onClick = {
                            runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(res.url))) }
                        }) { Text("Open on ${res.provider}") }
                    }
                }
            }
        }
    }
}

@Composable
private fun YouTubeTab(state: AppUiState, onSearch: (String) -> Unit) {
    val context = LocalContext.current
    var skill by remember { mutableStateOf(state.gapAnalysis?.missingSkills?.firstOrNull()?.name ?: "Apache Spark") }

    Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(value = skill, onValueChange = { skill = it }, label = { Text("Skill") }, modifier = Modifier.weight(1f), singleLine = true)
            Button(onClick = { onSearch(skill) }) { Text("Find") }
        }
        val yt = state.youtubeResults
        if (yt != null) {
            if (!yt.message.isNullOrBlank()) {
                Text(yt.message, style = MaterialTheme.typography.labelMedium, color = StatusImproveAmber)
            }
            LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(yt.items) { item ->
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                        Column(Modifier.padding(14.dp)) {
                            Text(item.title, style = MaterialTheme.typography.titleMedium)
                            Text(item.provider + if (item.isSimulated) " • Search Link Fallback" else "", style = MaterialTheme.typography.labelMedium, color = AccentBlue)
                            Spacer(Modifier.height(4.dp))
                            Text(item.description, style = MaterialTheme.typography.bodyMedium)
                            Spacer(Modifier.height(8.dp))
                            Button(onClick = {
                                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(item.url))) }
                            }) { Text("Open on YouTube") }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun AssessmentsTab(
    state: AppUiState,
    onOpen: (String) -> Unit,
    onSubmit: (String, Map<String, String>) -> Unit
) {
    val active = state.activeAssessment
    val lastResult = state.lastAssessmentResult
    val answers = remember(active?.id) { mutableStateMapOf<String, String>() }

    if (active != null) {
        LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item { Text(active.title, style = MaterialTheme.typography.headlineMedium) }
            items(active.questions, key = { it.id }) { q ->
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                    Column(Modifier.padding(14.dp)) {
                        Text(q.prompt, style = MaterialTheme.typography.titleMedium)
                        Spacer(Modifier.height(6.dp))
                        q.options.forEach { opt ->
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                RadioButton(selected = answers[q.id] == opt, onClick = { answers[q.id] = opt })
                                Text(opt, style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                    }
                }
            }
            item {
                Button(onClick = { onSubmit(active.id, answers.toMap()) }, modifier = Modifier.fillMaxWidth()) {
                    Text("Submit Assessment")
                }
            }
        }
        return
    }

    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        if (lastResult != null) {
            item {
                Card(colors = CardDefaults.cardColors(containerColor = if (lastResult.passed) StatusVerifiedGreen.copy(alpha = 0.16f) else StatusCriticalRed.copy(alpha = 0.16f))) {
                    Column(Modifier.padding(16.dp)) {
                        Text(
                            "${lastResult.skillName}: ${lastResult.score.toInt()}% (${if (lastResult.passed) "PASSED & VERIFIED" else "Needs Revision"})",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        lastResult.recommendedRevision.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }
                    }
                }
            }
        }
        items(state.assessments, key = { it.id }) { a ->
            Card(onClick = { onOpen(a.id) }, colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(a.title, style = MaterialTheme.typography.titleMedium)
                        Text("${a.skillName} • ${a.questionCount} questions • Pass ${a.passingScore}%", style = MaterialTheme.typography.labelMedium, color = AccentBlue)
                    }
                    Icon(Icons.Default.ChevronRight, null)
                }
            }
        }
    }
}

@Composable
private fun SimulatorTab(state: AppUiState, onSimulate: (List<String>) -> Unit) {
    val candidates = ((state.gapAnalysis?.missingSkills ?: emptyList()) + (state.gapAnalysis?.skillsToImprove ?: emptyList())).distinctBy { it.skillId }
    val chosen = remember { mutableStateListOf<String>() }

    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            Text("What-If Career Simulator", style = MaterialTheme.typography.titleLarge)
            Text("Select skills you plan to learn to preview estimated job-match impact.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        item {
            Button(
                onClick = { onSimulate(chosen.toList()) },
                enabled = chosen.isNotEmpty(),
                modifier = Modifier.fillMaxWidth()
            ) { Text("Simulate ${chosen.size} Skill(s)") }
        }
        state.simulationResult?.let { sim ->
            item {
                Card(colors = CardDefaults.cardColors(containerColor = AccentBlue.copy(alpha = 0.14f))) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text("Current Match: ${sim.currentMatchScore.toInt()}% → Projected: ${sim.projectedMatchScore.toInt()}%", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text("Additional matching jobs: +${sim.additionalMatchingJobs} • Est. hours: ${sim.totalEstimatedHours}h • Min cost: ₹${sim.estimatedTotalMinCostInr.toInt()}")
                        sim.stepByStep.forEach { st ->
                            Text("  + ${st.skillName}: → ${st.projectedMatchScore.toInt()}% (+${st.incrementalGain}%)", style = MaterialTheme.typography.bodyMedium)
                        }
                        Text(sim.disclaimer, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
        items(candidates, key = { it.skillId }) { sk ->
            val checked = chosen.contains(sk.skillId)
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                Row(Modifier.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(checked = checked, onCheckedChange = { if (it) chosen.add(sk.skillId) else chosen.remove(sk.skillId) })
                    Text("${sk.name} (~${sk.estimatedHours}h)", style = MaterialTheme.typography.bodyLarge)
                }
            }
        }
    }
}
