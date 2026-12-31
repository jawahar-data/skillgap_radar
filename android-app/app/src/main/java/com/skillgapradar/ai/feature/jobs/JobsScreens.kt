package com.skillgapradar.ai.feature.jobs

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
import com.skillgapradar.ai.data.model.JobListingDto
import com.skillgapradar.ai.feature.AppUiState

@Composable
fun JobsScreen(
    state: AppUiState,
    onSearch: (String?, String?, Boolean?) -> Unit,
    onInspectMatch: (String) -> Unit,
    onOpenUpgrade: () -> Unit
) {
    val context = LocalContext.current
    var query by remember { mutableStateOf("") }
    var remoteOnly by remember { mutableStateOf(false) }
    var internOnly by remember { mutableStateOf(false) }
    var showMatchSheet by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize()) {
        if (state.isOfflineJobs) OfflineBanner()
        Column(Modifier.padding(16.dp)) {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                label = { Text("Search jobs, companies, skills...") },
                trailingIcon = {
                    IconButton(onClick = { onSearch(query.ifBlank { null }, if (internOnly) "internship" else null, if (remoteOnly) true else null) }) {
                        Icon(Icons.Default.Search, contentDescription = "Search")
                    }
                },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = remoteOnly,
                    onClick = {
                        remoteOnly = !remoteOnly
                        onSearch(query.ifBlank { null }, if (internOnly) "internship" else null, if (remoteOnly) true else null)
                    },
                    label = { Text("Remote") }
                )
                FilterChip(
                    selected = internOnly,
                    onClick = {
                        internOnly = !internOnly
                        onSearch(query.ifBlank { null }, if (internOnly) "internship" else null, if (remoteOnly) true else null)
                    },
                    label = { Text("Internship") }
                )
            }
        }

        if (state.isLoading && state.jobs.isEmpty()) {
            LoadingStateCard("Fetching jobs...")
        } else if (state.jobs.isEmpty()) {
            Box(Modifier.padding(16.dp)) {
                EmptyStateCard("No matching jobs", "Try broadening your filters or check back after the next provider sync.")
            }
        } else {
            LazyColumn(
                Modifier.fillMaxSize().padding(horizontal = 16.dp),
                contentPadding = PaddingValues(bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                items(state.jobs, key = { it.id }) { job ->
                    JobCard(
                        job = job,
                        onOpenLink = {
                            runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(job.applicationUrl))) }
                        },
                        onMatchClick = {
                            if (job.matchLocked) onOpenUpgrade()
                            else {
                                onInspectMatch(job.id)
                                showMatchSheet = true
                            }
                        }
                    )
                }
            }
        }
    }

    if (showMatchSheet && state.selectedJobMatch != null) {
        val m = state.selectedJobMatch
        AlertDialog(
            onDismissRequest = { showMatchSheet = false },
            title = { Text("Match Analysis: ${m.matchScore.toInt()}%") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(m.jobTitle, fontWeight = FontWeight.SemiBold)
                    Text("Required coverage: ${m.requiredCoverage.toInt()}% • Preferred: ${m.preferredCoverage.toInt()}%")
                    Text("Experience fit: ${m.experienceScore.toInt()}% • Semantic fit: ${m.semanticScore.toInt()}%")
                    if (m.matchedSkills.isNotEmpty()) Text("Matched: ${m.matchedSkills.joinToString(", ")}", color = StatusVerifiedGreen)
                    if (m.missingRequired.isNotEmpty()) Text("Missing required: ${m.missingRequired.joinToString(", ")}", color = StatusCriticalRed)
                    Text(m.explanation, style = MaterialTheme.typography.bodyMedium)
                    Text(m.disclaimer, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            },
            confirmButton = { TextButton(onClick = { showMatchSheet = false }) { Text("Close") } }
        )
    }
}

@Composable
private fun JobCard(
    job: JobListingDto,
    onOpenLink: () -> Unit,
    onMatchClick: () -> Unit
) {
    Card(
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {
                Column(Modifier.weight(1f)) {
                    Text(job.title, style = MaterialTheme.typography.titleMedium)
                    Text("${job.company} • ${job.location}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (job.matchLocked) {
                    StatusBadge("Match", AccentViolet) { Icon(Icons.Default.Lock, null, tint = AccentViolet, modifier = Modifier.size(12.dp)) }
                } else if (job.matchScore != null) {
                    StatusBadge("${job.matchScore.toInt()}% fit", StatusVerifiedGreen)
                }
            }
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                StatusBadge(
                    label = if (job.isSimulated) "DEMO / Simulated" else job.sourcePlatform,
                    color = if (job.isSimulated) StatusImproveAmber else AccentBlue
                )
                StatusBadge(job.employmentType.replace("_", " "), StatusOptionalSlate)
                if (job.isRemote) StatusBadge("Remote", StatusVerifiedGreen)
            }
            Spacer(Modifier.height(8.dp))
            Text(job.description, maxLines = 3, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onMatchClick, modifier = Modifier.weight(1f)) {
                    Text(if (job.matchLocked) "Unlock Match" else "Match Analysis", maxLines = 1)
                }
                Button(onClick = onOpenLink, modifier = Modifier.weight(1f)) {
                    Text("Apply Source", maxLines = 1)
                }
            }
        }
    }
}
