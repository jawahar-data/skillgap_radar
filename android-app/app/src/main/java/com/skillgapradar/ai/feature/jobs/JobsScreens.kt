package com.skillgapradar.ai.feature.jobs

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Verified
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.skillgapradar.ai.R
import com.skillgapradar.ai.core.theme.*
import com.skillgapradar.ai.core.ui.*
import com.skillgapradar.ai.data.model.PublicJobItemDto
import com.skillgapradar.ai.feature.AppUiState

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun JobsScreen(
    state: AppUiState,
    onSearch: (String?, String?, Boolean?, Boolean, Boolean) -> Unit,
    onOpenJobDetail: (String) -> Unit,
    onDismissJobModal: () -> Unit,
    onAnalyzeFromJob: (String, String) -> Unit,
    onOpenAnalyze: () -> Unit,
    onOpenResume: () -> Unit,
    onOpenProfile: () -> Unit,
    onOpenUpgrade: () -> Unit
) {
    var query by remember { mutableStateOf("") }
    var showSuggest by remember { mutableStateOf(false) }
    var employmentType by remember { mutableStateOf("") }
    var isRemote by remember { mutableStateOf<Boolean?>(null) }
    var verifiedOnly by remember { mutableStateOf(false) }
    var showAll by remember { mutableStateOf(false) }

    val roleSuggestions = remember(query, state.careers, state.overview) {
        if (query.isBlank()) emptyList()
        else {
            val fromRoles = state.careers.map { it.title }
            val fromLive = state.overview?.topRoles?.mapNotNull { it.title }.orEmpty()
            (fromRoles + fromLive).distinct().filter { it.contains(query, ignoreCase = true) }.take(5)
        }
    }

    val visibleJobs = if (showAll) state.publicJobs else state.publicJobs.take(10)
    val remaining = (state.publicJobs.size - visibleJobs.size).coerceAtLeast(0)

    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        // Editorial Top Header
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(MaterialTheme.colorScheme.surface)
                .padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("SKILLGAP RADAR", fontWeight = FontWeight.Black, fontSize = 15.sp, letterSpacing = 1.8.sp)
            Surface(
                modifier = Modifier.clickable(onClick = onOpenProfile),
                shape = EditorialShape,
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.primary)
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    InitialsBadge(state.me?.user?.fullName ?: "U", size = 22.dp, inverted = true)
                    Spacer(Modifier.width(7.dp))
                    Text(
                        (state.me?.user?.fullName ?: "Profile").substringBefore(" ").uppercase(),
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Bold
                    )
                }
            }
        }
        HorizontalDivider(color = MaterialTheme.colorScheme.outline)

        if (state.isOfflineJobs) OfflineBanner()

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(bottom = 24.dp)
        ) {
            // Hero Banner with bundled editorial photo (Option 1 — twilight glass architecture)
            item {
                Box(modifier = Modifier.fillMaxWidth().background(ObsidianInk)) {
                    Image(
                        painter = painterResource(R.drawable.hero_search_bg),
                        contentDescription = null,
                        contentScale = ContentScale.Crop,
                        alignment = Alignment.TopCenter,
                        modifier = Modifier.matchParentSize()
                    )
                    Box(
                        modifier = Modifier
                            .matchParentSize()
                            .background(
                                Brush.verticalGradient(
                                    colors = listOf(Color(0x990A0A0A), Color(0x880A0A0A), Color(0xC80A0A0A))
                                )
                            )
                    )
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 24.dp)
                    ) {
                    Text(
                        "BUILD A CAREER THE\nMARKET TRULY DEMANDS.",
                        color = PureWhite,
                        fontSize = 24.sp,
                        fontWeight = FontWeight.Black,
                        lineHeight = 28.sp
                    )
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "Explore live roles across verified global companies and map your exact skill gaps.",
                        color = Color(0xFFD4D4D4),
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Spacer(Modifier.height(16.dp))

                    OutlinedTextField(
                        value = query,
                        onValueChange = {
                            query = it
                            showSuggest = true
                        },
                        placeholder = { Text("Search job title, company, or skill…") },
                        leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                        singleLine = true,
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = PureWhite,
                            unfocusedContainerColor = PureWhite,
                            focusedTextColor = ObsidianInk,
                            unfocusedTextColor = ObsidianInk,
                            focusedBorderColor = PureWhite,
                            unfocusedBorderColor = HairlineLight
                        ),
                        modifier = Modifier.fillMaxWidth()
                    )

                    // Live role autocomplete popup
                    if (showSuggest && roleSuggestions.isNotEmpty()) {
                        Surface(color = PureWhite, border = BorderStroke(1.dp, ObsidianInk), modifier = Modifier.fillMaxWidth()) {
                            Column {
                                roleSuggestions.forEach { s ->
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clickable {
                                                query = s
                                                showSuggest = false
                                                showAll = false
                                                onSearch(s, employmentType, isRemote, verifiedOnly, false)
                                            }
                                            .padding(horizontal = 14.dp, vertical = 11.dp),
                                        horizontalArrangement = Arrangement.SpaceBetween
                                    ) {
                                        Text(s, color = ObsidianInk, fontWeight = FontWeight.SemiBold)
                                        Text("ROLE", style = MaterialTheme.typography.labelMedium, color = MutedGrey)
                                    }
                                    HorizontalDivider(color = HairlineLight)
                                }
                            }
                        }
                    }

                    Spacer(Modifier.height(10.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterTogglePill(
                            label = if (isRemote == true) "Remote" else if (isRemote == false) "Onsite" else "All Modes",
                            modifier = Modifier.weight(1f)
                        ) {
                            isRemote = when (isRemote) {
                                null -> true
                                true -> false
                                false -> null
                            }
                        }
                        FilterTogglePill(
                            label = when (employmentType) {
                                "full_time" -> "Full-Time"
                                "internship" -> "Internship"
                                "contract" -> "Contract"
                                else -> "All Types"
                            },
                            modifier = Modifier.weight(1f)
                        ) {
                            employmentType = when (employmentType) {
                                "" -> "full_time"
                                "full_time" -> "internship"
                                "internship" -> "contract"
                                else -> ""
                            }
                        }
                    }

                    Spacer(Modifier.height(10.dp))
                    EditorialPrimaryButton(
                        text = "Search Jobs",
                        modifier = Modifier.fillMaxWidth(),
                        containerColor = PureWhite,
                        contentColor = ObsidianInk,
                        onClick = {
                            showSuggest = false
                            showAll = false
                            onSearch(query, employmentType, isRemote, verifiedOnly, false)
                        }
                    )

                    Spacer(Modifier.height(12.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        EditorialOutlineButton(
                            "Upload Resume",
                            modifier = Modifier.weight(1f),
                            borderColor = Color(0x88FFFFFF),
                            contentColor = PureWhite,
                            onClick = onOpenResume
                        )
                        EditorialOutlineButton(
                            "Analyze JD",
                            modifier = Modifier.weight(1f),
                            borderColor = Color(0x88FFFFFF),
                            contentColor = PureWhite,
                            onClick = onOpenAnalyze
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        TextButton(onClick = {
                            query = ""
                            employmentType = ""
                            isRemote = null
                            verifiedOnly = false
                            showAll = false
                            onSearch(null, null, null, false, false)
                        }) { Text("✕ Clear Filters", color = Color(0xFFE5E5E5), fontSize = 11.sp) }
                        TextButton(onClick = {
                            showAll = false
                            onSearch(query, employmentType, isRemote, verifiedOnly, true)
                        }) { Text("↻ Refresh Live Jobs", color = Color(0xFFE5E5E5), fontSize = 11.sp) }
                    }
                    }
                }
            }

            // 2x2 Stats Strip
            item {
                val ov = state.overview
                Column(Modifier.fillMaxWidth()) {
                    Row(Modifier.fillMaxWidth()) {
                        StatCell("${ov?.liveJobsCount ?: state.publicJobs.size}", "Live Openings", Modifier.weight(1f))
                        StatCell("${ov?.companiesCount ?: 0}", "Hiring Companies", Modifier.weight(1f))
                    }
                    Row(Modifier.fillMaxWidth()) {
                        StatCell("${ov?.remoteJobsCount ?: 0}", "Remote Positions", Modifier.weight(1f))
                        StatCell("${ov?.verifiedJobsCount ?: 0}", "Verified Roles", Modifier.weight(1f))
                    }
                }
            }

            // Verified Global Employers Strip (strictly White & Black)
            val verifiedCompanies = state.overview?.verifiedCompanies.orEmpty()
            if (verifiedCompanies.isNotEmpty()) {
                item {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(MaterialTheme.colorScheme.surface)
                            .padding(vertical = 16.dp)
                    ) {
                        Text(
                            "VERIFIED GLOBAL EMPLOYERS HIRING",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.padding(horizontal = 16.dp)
                        )
                        Spacer(Modifier.height(10.dp))
                        Row(
                            modifier = Modifier
                                .horizontalScroll(rememberScrollState())
                                .padding(horizontal = 16.dp),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            verifiedCompanies.forEach { company ->
                                Surface(
                                    modifier = Modifier.clickable {
                                        query = company
                                        showAll = false
                                        onSearch(company, employmentType, isRemote, false, false)
                                    },
                                    shape = EditorialShape,
                                    color = PureWhite,
                                    border = BorderStroke(1.dp, ObsidianInk)
                                ) {
                                    Row(
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 7.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        CompanyLogoBadge(company, size = 24.dp)
                                        Spacer(Modifier.width(7.dp))
                                        Text(company, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = ObsidianInk)
                                    }
                                }
                            }
                        }
                    }
                    HorizontalDivider(color = MaterialTheme.colorScheme.outline)
                }
            }

            // Jobs Section Header
            item {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 14.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(Modifier.weight(1f)) {
                        SectionEyebrow("Live Opportunities")
                        Text(
                            if (query.isNotBlank()) "Results for \"$query\"" else "Open Positions",
                            style = MaterialTheme.typography.headlineMedium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            "Showing ${visibleJobs.size} of ${state.publicJobs.size} live listings",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MutedGrey
                        )
                    }
                    Surface(
                        modifier = Modifier.clickable {
                            verifiedOnly = !verifiedOnly
                            showAll = false
                            onSearch(query, employmentType, isRemote, verifiedOnly, false)
                        },
                        shape = EditorialShape,
                        color = if (verifiedOnly) ObsidianInk else PureWhite,
                        border = BorderStroke(1.dp, ObsidianInk)
                    ) {
                        Row(Modifier.padding(horizontal = 10.dp, vertical = 7.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Default.Verified, contentDescription = null, modifier = Modifier.size(14.dp), tint = if (verifiedOnly) PureWhite else ObsidianInk)
                            Spacer(Modifier.width(4.dp))
                            Text("VERIFIED", style = MaterialTheme.typography.labelMedium, color = if (verifiedOnly) PureWhite else ObsidianInk)
                        }
                    }
                }
            }

            if (state.isLoading && state.publicJobs.isEmpty()) {
                item { LoadingStateCard("Fetching live opportunities…") }
            } else if (visibleJobs.isEmpty()) {
                item {
                    Box(Modifier.padding(horizontal = 16.dp)) {
                        EmptyStateCard(
                            title = "No live jobs matched",
                            message = "Try clearing filters or refreshing live job feeds.",
                            actionLabel = "Refresh Live Jobs",
                            onAction = { onSearch(null, null, null, false, true) }
                        )
                    }
                }
            } else {
                items(visibleJobs, key = { it.id }) { job ->
                    Box(Modifier.padding(horizontal = 16.dp, vertical = 6.dp)) {
                        LiveJobCard(job = job, onClick = { onOpenJobDetail(job.id) })
                    }
                }
                if (remaining > 0) {
                    item {
                        Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                            EditorialOutlineButton(
                                text = "Show More Jobs ($remaining more) →",
                                onClick = { showAll = true },
                                modifier = Modifier.fillMaxWidth()
                            )
                        }
                    }
                }
            }
        }
    }

    // Full Job Description Modal
    val detail = state.selectedJobDetail
    if (detail != null) {
        val context = LocalContext.current
        Dialog(
            onDismissRequest = onDismissJobModal,
            properties = DialogProperties(usePlatformDefaultWidth = false)
        ) {
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(14.dp)
                    .heightIn(max = 680.dp),
                shape = EditorialShape,
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.primary)
            ) {
                Column(
                    modifier = Modifier
                        .verticalScroll(rememberScrollState())
                        .padding(20.dp)
                ) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        EditorialTag(detail.sourcePlatform, containerColor = Color(0xFFF0FDFA), contentColor = StatusVerifiedGreen)
                        IconButton(onClick = onDismissJobModal) { Icon(Icons.Default.Close, contentDescription = "Close") }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        CompanyLogoBadge(detail.company, detail.applicationUrl, detail.location, size = 48.dp)
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text(detail.title, style = MaterialTheme.typography.titleLarge)
                            Text("${detail.company} • ${detail.location}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    Spacer(Modifier.height(14.dp))

                    val match = state.selectedJobMatch
                    if (state.me?.user?.isPremium == true && match != null) {
                        InlineAlertBox(
                            "Skill Alignment: ${match.matchScore.toInt()}% (Req ${match.requiredCoverage.toInt()}% • Pref ${match.preferredCoverage.toInt()}%)\n${match.explanation}",
                            isError = false
                        )
                        Spacer(Modifier.height(12.dp))
                    } else if (state.me?.user?.isPremium != true) {
                        EditorialCard(containerColor = MaterialTheme.colorScheme.surfaceVariant, contentPadding = 12.dp) {
                            Text("Upgrade to Premium to view your weighted skill-match percentage and gap breakdown.", style = MaterialTheme.typography.bodyMedium)
                            Spacer(Modifier.height(8.dp))
                            EditorialPrimaryButton("View Plans", onClick = { onDismissJobModal(); onOpenUpgrade() })
                        }
                        Spacer(Modifier.height(12.dp))
                    }

                    if (detail.requiredSkills.isNotEmpty()) {
                        SectionEyebrow("Extracted Skills")
                        Spacer(Modifier.height(6.dp))
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            detail.requiredSkills.forEach { EditorialTag(it) }
                        }
                        Spacer(Modifier.height(14.dp))
                    }

                    SectionEyebrow("Full Employer Description")
                    Spacer(Modifier.height(6.dp))
                    Text(detail.description, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(18.dp))

                    EditorialPrimaryButton(
                        text = "Apply on ${detail.sourcePlatform} ↗",
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            runCatching {
                                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(detail.applicationUrl)))
                            }
                        }
                    )
                    Spacer(Modifier.height(8.dp))
                    EditorialOutlineButton(
                        text = "Analyze Skill Gap for This Role",
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            onDismissJobModal()
                            onAnalyzeFromJob(detail.title, detail.description)
                        }
                    )
                }
            }
        }
    }
}

@Composable
private fun FilterTogglePill(label: String, modifier: Modifier = Modifier, onClick: () -> Unit) {
    Surface(
        modifier = modifier.clickable(onClick = onClick),
        shape = EditorialShape,
        color = PureWhite,
        border = BorderStroke(1.dp, HairlineLight)
    ) {
        Text(
            label,
            color = ObsidianInk,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
            maxLines = 1
        )
    }
}

@Composable
private fun StatCell(value: String, label: String, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier,
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(0.5.dp, MaterialTheme.colorScheme.outline)
    ) {
        Column(Modifier.padding(vertical = 14.dp, horizontal = 12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(value, fontSize = 22.sp, fontWeight = FontWeight.Black)
            Text(label.uppercase(), style = MaterialTheme.typography.labelMedium, color = MutedGrey)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun LiveJobCard(job: PublicJobItemDto, onClick: () -> Unit) {
    val bgRes = remember(job.title, job.classifiedRoleTitle, job.isRemote) {
        jobBgDrawableRes("${job.title} ${job.classifiedRoleTitle.orEmpty()} ${job.skillsPreview.joinToString(" ")}", job.isRemote)
    }
    Surface(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        shape = EditorialShape,
        color = PureWhite,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline)
    ) {
        Box(modifier = Modifier.fillMaxWidth()) {
            Image(
                painter = painterResource(bgRes),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.matchParentSize()
            )
            Box(
                modifier = Modifier
                    .matchParentSize()
                    .background(
                        Brush.verticalGradient(
                            colors = listOf(Color(0xE8FFFFFF), Color(0xDDF5F4F2), Color(0xF5FFFFFF))
                        )
                    )
            )
            Column(modifier = Modifier.padding(16.dp)) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    if (job.isVerifiedEmployer) {
                        EditorialTag("✓ Verified Employer", containerColor = ObsidianInk, contentColor = PureWhite, borderColor = ObsidianInk)
                    } else {
                        EditorialTag("● ${job.sourcePlatform} Live", containerColor = Color(0xFFF0FDFA), contentColor = StatusVerifiedGreen, borderColor = StatusVerifiedGreen.copy(alpha = 0.4f))
                    }
                    EditorialTag(if (job.isRemote) "Remote" else job.employmentType.replace("_", " "))
                }
                Spacer(Modifier.height(12.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    CompanyLogoBadge(job.company, job.applicationUrl, job.location, size = 44.dp)
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(job.title, style = MaterialTheme.typography.titleMedium, color = ObsidianInk, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        Text(job.company, style = MaterialTheme.typography.bodyMedium, color = InkSoft, fontWeight = FontWeight.SemiBold)
                    }
                }
                Spacer(Modifier.height(8.dp))
                Text(job.location, style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                if (job.skillsPreview.isNotEmpty()) {
                    Spacer(Modifier.height(10.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        job.skillsPreview.forEach { EditorialTag(it, containerColor = Color(0xF2FFFFFF), contentColor = ObsidianInk, borderColor = HairlineLight) }
                    }
                }
                Spacer(Modifier.height(12.dp))
                HorizontalDivider(color = HairlineLight)
                Spacer(Modifier.height(10.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Full description ready", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                    EditorialPrimaryButton("View →", onClick = onClick)
                }
            }
        }
    }
}
