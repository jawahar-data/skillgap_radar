package com.skillgapradar.ai.feature.skills

import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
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
import androidx.compose.ui.unit.sp
import com.skillgapradar.ai.core.theme.*
import com.skillgapradar.ai.core.ui.*
import com.skillgapradar.ai.feature.AppUiState

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AnalyzeDescriptionScreen(
    state: AppUiState,
    onAnalyze: (String, String) -> Unit,
    onOpenRoadmap: () -> Unit,
    onOpenAssessments: () -> Unit,
    onOpenSimulator: () -> Unit
) {
    var title by remember(state.lastJdAnalysis?.title) { mutableStateOf(state.lastJdAnalysis?.title.orEmpty()) }
    var description by remember { mutableStateOf("") }
    val context = LocalContext.current

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        SectionEyebrow("Real-Time Intelligence")
        Text("Analyze Any Job Description", style = MaterialTheme.typography.headlineLarge)
        Text(
            "Paste any real job description below. We extract required skills, compare against your profile, and rebuild your Roadmap, Assessments, and Simulator.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        EditorialCard {
            OutlinedTextField(
                value = title,
                onValueChange = { title = it },
                label = { Text("Role / Job Title") },
                placeholder = { Text("e.g. Data Engineer") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(10.dp))
            OutlinedTextField(
                value = description,
                onValueChange = { description = it },
                label = { Text("Paste Full Job Description") },
                placeholder = { Text("Paste employer responsibilities, requirements, and tech stack…") },
                minLines = 5,
                maxLines = 10,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(14.dp))
            EditorialPrimaryButton(
                text = if (state.isLoading) "Analyzing…" else "Analyze Now →",
                enabled = !state.isLoading && description.trim().length >= 20,
                modifier = Modifier.fillMaxWidth(),
                onClick = { onAnalyze(title.ifBlank { "Target Position" }, description) }
            )
        }

        val res = state.lastJdAnalysis
        if (res != null) {
            EditorialCard(containerColor = MaterialTheme.colorScheme.surfaceVariant) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        SectionEyebrow("Live Analysis Result")
                        Text(res.title, style = MaterialTheme.typography.titleLarge)
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text("${res.matchPercentage}%", fontSize = 28.sp, fontWeight = FontWeight.Black)
                        Text("${res.matchedSkills.size}/${res.extractedSkillCount} matched", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                    }
                }
                Spacer(Modifier.height(10.dp))
                EditorialProgressBar((res.matchPercentage / 100.0).toFloat())
                Spacer(Modifier.height(14.dp))

                Text("MATCHED SKILLS", style = MaterialTheme.typography.labelMedium, color = StatusVerifiedGreen)
                Spacer(Modifier.height(6.dp))
                if (res.matchedSkills.isEmpty()) {
                    Text("No matches yet — add skills or upload a resume.", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                } else {
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        res.matchedSkills.forEach {
                            EditorialTag("${it.name} (${it.userProficiency}%)", containerColor = Color(0xFFF0FDFA), contentColor = StatusVerifiedGreen, borderColor = StatusVerifiedGreen.copy(alpha = 0.4f))
                        }
                    }
                }

                Spacer(Modifier.height(14.dp))
                Text("MISSING SKILLS", style = MaterialTheme.typography.labelMedium, color = EditorialCrimson)
                Spacer(Modifier.height(6.dp))
                if (res.missingSkills.isEmpty()) {
                    Text("You cover every extracted skill!", style = MaterialTheme.typography.bodyMedium, color = StatusVerifiedGreen)
                } else {
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        res.missingSkills.forEach {
                            EditorialTag(it.name, containerColor = Color(0xFFFDF2F2), contentColor = EditorialCrimson, borderColor = EditorialCrimson.copy(alpha = 0.4f))
                        }
                    }
                }

                if (res.recommendedResources.isNotEmpty()) {
                    Spacer(Modifier.height(16.dp))
                    Text("RECOMMENDED LEARNING RESOURCES", style = MaterialTheme.typography.labelMedium, color = MutedGrey)
                    Spacer(Modifier.height(8.dp))
                    res.recommendedResources.forEach { lr ->
                        EditorialCard(contentPadding = 12.dp, modifier = Modifier.padding(bottom = 8.dp).clickable {
                            runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(lr.url))) }
                        }) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(lr.title, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                                EditorialTag(if (lr.isFree) "Free" else "Paid")
                            }
                            Text("${lr.provider} • ${lr.difficulty}", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                        }
                    }
                }

                if (res.roadmapUpdated) {
                    Spacer(Modifier.height(10.dp))
                    InlineAlertBox(
                        "Personalised Roadmap, Assessments & Simulator rebuilt for \"${res.title}\".",
                        isError = false
                    )
                    Spacer(Modifier.height(10.dp))
                    EditorialPrimaryButton("Open My Roadmap →", modifier = Modifier.fillMaxWidth(), onClick = onOpenRoadmap)
                    Spacer(Modifier.height(6.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        EditorialOutlineButton("Assessments", modifier = Modifier.weight(1f), onClick = onOpenAssessments)
                        EditorialOutlineButton("Simulator", modifier = Modifier.weight(1f), onClick = onOpenSimulator)
                    }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ResumeAndSkillsScreen(
    state: AppUiState,
    onUploadResume: (ByteArray, String, String, Boolean) -> Unit,
    onConfirmResume: (String, List<Map<String, Any>>) -> Unit,
    onAddSkill: (String, Int) -> Unit,
    onClearAllSkills: () -> Unit
) {
    // Consent MUST start unchecked by default every time
    var consentChecked by remember { mutableStateOf(false) }
    var skillFilter by remember { mutableStateOf("") }
    var manualProf by remember { mutableStateOf("60") }
    val context = LocalContext.current

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            val mime = context.contentResolver.getType(uri) ?: "application/pdf"
            var name = "resume.pdf"
            context.contentResolver.query(uri, null, null, null, null)?.use { c ->
                val idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (c.moveToFirst() && idx >= 0) name = c.getString(idx)
            }
            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
            if (bytes != null) {
                onUploadResume(bytes, name, mime, consentChecked)
            }
        }
    }

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        item {
            SectionEyebrow("Resume Intelligence")
            Text("Resume & Skill Profile", style = MaterialTheme.typography.headlineLarge)
        }

        // Upload Resume Card
        item {
            EditorialCard {
                Text("Upload Resume (PDF / DOCX)", style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.height(4.dp))
                Text(
                    "Normalises aliases automatically (Postgres → PostgreSQL, Spark → Apache Spark, AWS → AWS). Nothing is saved until you confirm.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(Modifier.height(12.dp))
                Row(
                    modifier = Modifier.fillMaxWidth().clickable { consentChecked = !consentChecked },
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Checkbox(checked = consentChecked, onCheckedChange = { consentChecked = it })
                    Text("I consent to parsing my resume for skill extraction.", style = MaterialTheme.typography.bodyMedium)
                }
                Spacer(Modifier.height(10.dp))
                EditorialPrimaryButton(
                    text = if (state.isLoading) "Parsing…" else "Choose PDF / DOCX & Parse",
                    enabled = consentChecked && !state.isLoading,
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        picker.launch(
                            arrayOf(
                                "application/pdf",
                                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                            )
                        )
                    }
                )
                if (!consentChecked) {
                    Spacer(Modifier.height(6.dp))
                    Text("Tick the consent box above to enable resume parsing.", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                }

                // Extracted skills preview
                val resume = state.lastResume
                @Suppress("UNCHECKED_CAST")
                val extracted = (resume?.parsedData?.get("skills") as? List<Map<String, Any>>).orEmpty()
                if (resume != null && extracted.isNotEmpty()) {
                    Spacer(Modifier.height(14.dp))
                    InlineAlertBox("Extracted ${extracted.size} skill(s) from ${resume.originalFilename}. Confirm below to save.", isError = false)
                    Spacer(Modifier.height(10.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        extracted.forEach { sk ->
                            EditorialTag("${sk["name"]} (${sk["matched_term"]})")
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                    EditorialPrimaryButton(
                        text = "Confirm & Save to Profile",
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            val payload = extracted.mapNotNull { sk ->
                                val id = sk["skill_id"] as? String ?: return@mapNotNull null
                                mapOf("skill_id" to id, "proficiency_level" to 50)
                            }
                            onConfirmResume(resume.id, payload)
                        }
                    )
                }
            }
        }

        // Saved Skills Card
        item {
            EditorialCard {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Saved Skill Profile (${state.mySkills.size})", style = MaterialTheme.typography.titleLarge)
                    if (state.mySkills.isNotEmpty()) {
                        TextButton(onClick = onClearAllSkills) { Text("CLEAR ALL", color = EditorialCrimson, fontSize = 11.sp) }
                    }
                }
                Spacer(Modifier.height(8.dp))
                if (state.mySkills.isEmpty()) {
                    Text("No skills saved yet. Upload a resume or add skills manually below.", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                } else {
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        state.mySkills.forEach { s ->
                            EditorialTag(
                                text = "${s.name} ${s.proficiencyLevel}%${if (s.isVerified) " ✓" else ""}",
                                containerColor = if (s.isVerified) Color(0xFFF0FDFA) else MaterialTheme.colorScheme.surfaceVariant,
                                contentColor = if (s.isVerified) StatusVerifiedGreen else MaterialTheme.colorScheme.onSurface
                            )
                        }
                    }
                }
            }
        }

        // Add Skill Manually Card
        item {
            val myIds = state.mySkills.map { it.skillId }.toSet()
            val available = state.allSkills.filter {
                it.id !in myIds && (skillFilter.isBlank() || it.name.contains(skillFilter, ignoreCase = true))
            }.take(12)

            EditorialCard {
                Text("Add Skill Manually", style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.height(10.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = skillFilter,
                        onValueChange = { skillFilter = it },
                        label = { Text("Search skill") },
                        singleLine = true,
                        modifier = Modifier.weight(1f)
                    )
                    OutlinedTextField(
                        value = manualProf,
                        onValueChange = { manualProf = it.filter(Char::isDigit).take(3) },
                        label = { Text("%") },
                        singleLine = true,
                        modifier = Modifier.width(72.dp)
                    )
                }
                Spacer(Modifier.height(10.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    available.forEach { sk ->
                        Surface(
                            modifier = Modifier.clickable { onAddSkill(sk.id, manualProf.toIntOrNull() ?: 60) },
                            shape = EditorialShape,
                            color = MaterialTheme.colorScheme.surfaceVariant
                        ) {
                            Text("+ ${sk.name}", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp))
                        }
                    }
                }
            }
        }
    }
}
