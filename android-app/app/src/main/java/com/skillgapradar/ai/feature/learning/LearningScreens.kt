package com.skillgapradar.ai.feature.learning

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.skillgapradar.ai.core.theme.*
import com.skillgapradar.ai.core.ui.*
import com.skillgapradar.ai.feature.AppUiState

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun LearningHubScreen(
    state: AppUiState,
    initialTab: Int = 0,
    onLoadData: () -> Unit,
    onGenerateRoadmap: () -> Unit,
    onClearRoadmap: () -> Unit,
    onCompleteTask: (String) -> Unit,
    onOpenAssessment: (String) -> Unit,
    onSubmitAssessment: (String, Map<String, String>) -> Unit,
    onDismissAssessmentModal: () -> Unit,
    onSimulate: (List<String>) -> Unit,
    onOpenAnalyze: () -> Unit,
    onOpenUpgrade: () -> Unit
) {
    var selectedTab by remember(initialTab) { mutableIntStateOf(initialTab) }
    val isPremium = state.me?.user?.isPremium == true
    val context = LocalContext.current

    LaunchedEffect(isPremium) {
        if (isPremium) onLoadData()
    }

    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        Column(Modifier.padding(horizontal = 16.dp, vertical = 14.dp)) {
            SectionEyebrow("Adaptive Learning")
            Text("Roadmap, Quizzes & Simulator", style = MaterialTheme.typography.headlineLarge)
        }

        if (!isPremium) {
            Box(Modifier.padding(16.dp)) {
                PremiumLockBanner(
                    title = "Premium Learning Workspace",
                    subtitle = "Unlock personalised prerequisite roadmaps, ranked courses, skill assessments, and the What-If Career Simulator.",
                    onUpgradeClick = onOpenUpgrade
                )
            }
            return@Column
        }

        TabRow(selectedTabIndex = selectedTab, containerColor = MaterialTheme.colorScheme.surface) {
            listOf("Roadmap", "Assessments", "Simulator").forEachIndexed { idx, label ->
                Tab(
                    selected = selectedTab == idx,
                    onClick = { selectedTab = idx },
                    text = { Text(label.uppercase(), style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold) }
                )
            }
        }

        when (selectedTab) {
            0 -> {
                val rm = state.roadmap
                if (rm == null) {
                    Box(Modifier.padding(16.dp)) {
                        EmptyStateCard(
                            title = "No Personalised Roadmap Yet",
                            message = "Analyze a real job description first to generate a tailored roadmap, ranked courses, and assessments strictly for that role.",
                            actionLabel = "Analyze a Job Description →",
                            onAction = onOpenAnalyze
                        )
                    }
                } else {
                    LazyColumn(
                        contentPadding = PaddingValues(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        item {
                            EditorialCard {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Text(rm.title, style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                                    TextButton(onClick = onClearRoadmap) { Text("CLEAR", color = EditorialCrimson, fontWeight = FontWeight.Bold) }
                                }
                                Text("${rm.completionPct.toInt()}% done • ~${rm.estimatedWeeks} weeks (${rm.weeklyHours}h/wk) • ${rm.totalEstimatedHours}h total", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                                Spacer(Modifier.height(8.dp))
                                EditorialProgressBar((rm.completionPct / 100.0).toFloat())
                                Spacer(Modifier.height(8.dp))
                                EditorialOutlineButton("Regenerate", onClick = onGenerateRoadmap)
                            }
                        }

                        rm.phases.forEach { phase ->
                            item {
                                Text(phase.title.uppercase(), style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(top = 6.dp))
                            }
                            items(phase.tasks, key = { it.id }) { task ->
                                EditorialCard(containerColor = MaterialTheme.colorScheme.surfaceVariant, contentPadding = 14.dp) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Text("Wk ${task.weekNumber}: ${task.title}", fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                                        EditorialTag(
                                            task.status,
                                            containerColor = if (task.status == "verified") Color(0xFFF0FDFA) else PureWhite,
                                            contentColor = if (task.status == "verified") StatusVerifiedGreen else ObsidianInk
                                        )
                                    }
                                    Spacer(Modifier.height(4.dp))
                                    Text(task.practicalExercise, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Spacer(Modifier.height(10.dp))
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        if (task.status != "completed" && task.status != "verified") {
                                            EditorialPrimaryButton("Mark Complete", onClick = { onCompleteTask(task.id) })
                                        }
                                        if (!task.skillName.isNullOrBlank()) {
                                            EditorialOutlineButton("YouTube ↗", onClick = {
                                                val url = "https://www.youtube.com/results?search_query=${Uri.encode(task.skillName + " tutorial")}"
                                                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
                                            })
                                        }
                                    }
                                }
                            }
                        }

                        if (state.courses.isNotEmpty()) {
                            item {
                                Spacer(Modifier.height(8.dp))
                                Text("RANKED LEARNING RESOURCES", style = MaterialTheme.typography.labelLarge)
                                Text("Ordered for: ${rm.title}", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                            }
                            items(state.courses.take(10), key = { it.id }) { c ->
                                EditorialCard(contentPadding = 14.dp, modifier = Modifier.clickable {
                                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(c.url))) }
                                }) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                        Text(c.title, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                                        EditorialTag(if (c.isFree) "Free" else "₹${c.price?.toInt() ?: "?"}")
                                    }
                                    Spacer(Modifier.height(2.dp))
                                    Text("${c.provider} • ${c.difficulty} • Match ${c.recommendationScore ?: "-"}", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                                }
                            }
                        }
                    }
                }
            }

            1 -> {
                if (state.assessments.isEmpty()) {
                    Box(Modifier.padding(16.dp)) {
                        EmptyStateCard(
                            title = "No Skill Assessments Queued",
                            message = "Analyze a job description first so targeted assessments are generated strictly for your missing skills.",
                            actionLabel = "Analyze a Job Description →",
                            onAction = onOpenAnalyze
                        )
                    }
                } else {
                    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        items(state.assessments, key = { it.id }) { a ->
                            EditorialCard(borderColor = MaterialTheme.colorScheme.primary) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(a.title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                                    EditorialTag("Current Goal", containerColor = Color(0xFFFAF6EF), contentColor = EditorialGold)
                                }
                                Spacer(Modifier.height(4.dp))
                                Text("${a.skillName} • ${a.questionCount} questions • Pass ${a.passingScore}%", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                                Spacer(Modifier.height(12.dp))
                                EditorialPrimaryButton("Start Quiz →", onClick = { onOpenAssessment(a.id) })
                            }
                        }
                    }
                }
            }

            2 -> {
                val candidates = remember(state.lastJdAnalysis, state.roadmap) {
                    val fromJd = state.lastJdAnalysis?.missingSkills?.map { it.skillId to it.name }.orEmpty()
                    val fromRm = state.roadmap?.phases?.flatMap { it.tasks }
                        ?.mapNotNull { t -> if (t.skillId != null && t.skillName != null) t.skillId to t.skillName else null }
                        .orEmpty()
                    (if (fromJd.isNotEmpty()) fromJd else fromRm).distinctBy { it.first }
                }
                var picked by remember(candidates) { mutableStateOf(candidates.map { it.first }.toSet()) }

                if (candidates.isEmpty()) {
                    Box(Modifier.padding(16.dp)) {
                        EmptyStateCard(
                            title = "No Job Description Analyzed Yet",
                            message = "Paste a job description first to simulate learning the exact missing skills for that role.",
                            actionLabel = "Analyze a Job Description →",
                            onAction = onOpenAnalyze
                        )
                    }
                } else {
                    Column(Modifier.verticalScroll(rememberScrollState()).padding(16.dp)) {
                        EditorialCard {
                            Text("What-If Skill Simulator", style = MaterialTheme.typography.titleLarge)
                            Spacer(Modifier.height(4.dp))
                            Text(
                                "Missing skills for ${state.lastJdAnalysis?.title ?: state.roadmap?.title ?: "your active role"}.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MutedGrey
                            )
                            Spacer(Modifier.height(12.dp))
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                candidates.forEach { (id, name) ->
                                    val selected = id in picked
                                    Surface(
                                        modifier = Modifier.clickable { picked = if (selected) picked - id else picked + id },
                                        shape = EditorialShape,
                                        color = if (selected) ObsidianInk else PureWhite,
                                        border = BorderStroke(1.dp, ObsidianInk)
                                    ) {
                                        Text(
                                            "${if (selected) "✓ " else ""}$name",
                                            color = if (selected) PureWhite else ObsidianInk,
                                            style = MaterialTheme.typography.bodyMedium,
                                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp)
                                        )
                                    }
                                }
                            }
                            Spacer(Modifier.height(16.dp))
                            EditorialPrimaryButton(
                                "Simulate Impact",
                                modifier = Modifier.fillMaxWidth(),
                                onClick = { onSimulate(picked.toList()) }
                            )
                            val sim = state.simulationResult
                            if (sim != null) {
                                Spacer(Modifier.height(14.dp))
                                InlineAlertBox(
                                    "Current Match: ${sim.currentMatchScore}% → Projected: ${sim.projectedMatchScore}%\n" +
                                        "+${sim.additionalMatchingJobs} matching live jobs • ~${sim.totalEstimatedHours}h • Min cost: ₹${sim.estimatedTotalMinCostInr.toInt()}",
                                    isError = false
                                )
                            }
                        }
                    }
                }
            }
        }
    }

    // Active Assessment Quiz Dialog
    val quiz = state.activeAssessment
    if (quiz != null) {
        val answers = remember(quiz.id) { mutableStateMapOf<String, String>() }
        Dialog(onDismissRequest = onDismissAssessmentModal, properties = DialogProperties(usePlatformDefaultWidth = false)) {
            Surface(
                modifier = Modifier.fillMaxWidth().padding(14.dp).heightIn(max = 650.dp),
                shape = EditorialShape,
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, ObsidianInk)
            ) {
                Column(Modifier.verticalScroll(rememberScrollState()).padding(20.dp)) {
                    Text(quiz.title, style = MaterialTheme.typography.titleLarge)
                    Text("Pass threshold: ${quiz.passingScore}%", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                    Spacer(Modifier.height(14.dp))
                    quiz.questions.forEachIndexed { i, q ->
                        Text("${i + 1}. ${q.prompt}", fontWeight = FontWeight.Bold)
                        q.options.forEach { opt ->
                            Row(
                                modifier = Modifier.fillMaxWidth().clickable { answers[q.id] = opt }.padding(vertical = 4.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                RadioButton(selected = answers[q.id] == opt, onClick = { answers[q.id] = opt })
                                Text(opt, style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                        Spacer(Modifier.height(10.dp))
                    }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        EditorialOutlineButton("Cancel", modifier = Modifier.weight(1f), onClick = onDismissAssessmentModal)
                        EditorialPrimaryButton("Submit Quiz", modifier = Modifier.weight(1f), onClick = { onSubmitAssessment(quiz.id, answers.toMap()) })
                    }
                }
            }
        }
    }

    // Assessment Result Dialog
    val result = state.lastAssessmentResult
    if (result != null) {
        Dialog(onDismissRequest = onDismissAssessmentModal) {
            EditorialCard(borderColor = if (result.passed) StatusVerifiedGreen else EditorialCrimson) {
                Text(if (result.passed) "Passed & Verified ✓" else "Needs Revision", style = MaterialTheme.typography.headlineMedium)
                Spacer(Modifier.height(6.dp))
                Text("Score: ${result.score.toInt()}% (Pass ${result.passingScore}%)", style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.height(10.dp))
                result.recommendedRevision.forEach { tip ->
                    Text("• $tip", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.height(16.dp))
                EditorialPrimaryButton("Done", modifier = Modifier.fillMaxWidth(), onClick = onDismissAssessmentModal)
            }
        }
    }
}
