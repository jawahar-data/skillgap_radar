package com.skillgapradar.ai.feature.subscription

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.skillgapradar.ai.core.theme.*
import com.skillgapradar.ai.core.ui.*
import com.skillgapradar.ai.data.model.NotificationPrefsDto
import com.skillgapradar.ai.feature.AppUiState

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ProfileAndSettingsScreen(
    state: AppUiState,
    onEditPreferences: () -> Unit,
    onOpenPlans: () -> Unit,
    onExportData: () -> Unit,
    onToggleDarkMode: () -> Unit,
    onUpdatePrefs: (NotificationPrefsDto) -> Unit,
    onLogout: () -> Unit,
    onDeleteAccount: () -> Unit
) {
    var confirmDelete by remember { mutableStateOf(false) }
    val me = state.me
    val u = me?.user
    val p = me?.profile

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        SectionEyebrow("Account")
        Text("My Profile", style = MaterialTheme.typography.headlineLarge)

        // User Info Card
        EditorialCard {
            Row(verticalAlignment = Alignment.CenterVertically) {
                InitialsBadge(u?.fullName ?: u?.email ?: "U", size = 60.dp, inverted = true)
                Spacer(Modifier.width(14.dp))
                Column(Modifier.weight(1f)) {
                    Text(u?.fullName ?: "Member", style = MaterialTheme.typography.titleLarge)
                    Text(u?.email ?: "", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                    Spacer(Modifier.height(6.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        EditorialTag(
                            if (u?.isPremium == true) "Premium • ${me?.subscriptionPlanCode}" else "Free Plan",
                            containerColor = if (u?.isPremium == true) ObsidianInk else MaterialTheme.colorScheme.surfaceVariant,
                            contentColor = if (u?.isPremium == true) PureWhite else MaterialTheme.colorScheme.onSurface
                        )
                        if (u?.isVerified == true) {
                            EditorialTag("✓ Verified Email")
                        }
                    }
                }
            }
        }

        // Stats Row
        Row(Modifier.fillMaxWidth()) {
            ProfileStat("${me?.skillsCount ?: 0}", "Saved Skills", Modifier.weight(1f))
            ProfileStat("${me?.verifiedSkillsCount ?: 0}", "Verified", Modifier.weight(1f))
            ProfileStat("${p?.weeklyHours ?: 10}h", "Weekly Goal", Modifier.weight(1f))
        }

        // Details & Quick Actions
        EditorialCard {
            Text("Career & Account Details", style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(10.dp))
            DetailRow("Country", u?.country ?: "—")
            DetailRow("Language", u?.preferredLanguage ?: "English")
            DetailRow("Target Role", p?.targetRoleTitle ?: "Not selected")
            DetailRow("Location", p?.preferredLocation ?: "Any")
            DetailRow("Work Mode", p?.workMode?.replaceFirstChar(Char::uppercase) ?: "Any")
            DetailRow("Education", p?.education ?: "Not added")
            Spacer(Modifier.height(12.dp))
            EditorialOutlineButton("Edit Career Preferences", modifier = Modifier.fillMaxWidth(), onClick = onEditPreferences)
            Spacer(Modifier.height(8.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                EditorialOutlineButton("Plans", modifier = Modifier.weight(1f), onClick = onOpenPlans)
                EditorialOutlineButton("Export Data", modifier = Modifier.weight(1f), onClick = onExportData)
            }
        }

        // Appearance & Notifications
        EditorialCard {
            Text("Preferences", style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(8.dp))
            ToggleRow("Dark Mode", state.darkMode) { onToggleDarkMode() }
            ToggleRow("New Matching Job Alerts", state.notificationPrefs.jobAlerts) {
                onUpdatePrefs(state.notificationPrefs.copy(jobAlerts = !state.notificationPrefs.jobAlerts))
            }
            ToggleRow("Learning Reminders", state.notificationPrefs.learningReminders) {
                onUpdatePrefs(state.notificationPrefs.copy(learningReminders = !state.notificationPrefs.learningReminders))
            }
            ToggleRow("Assessment Reminders", state.notificationPrefs.assessmentReminders) {
                onUpdatePrefs(state.notificationPrefs.copy(assessmentReminders = !state.notificationPrefs.assessmentReminders))
            }
        }

        // Sign Out & Delete Account at the bottom
        EditorialCard(containerColor = MaterialTheme.colorScheme.surfaceVariant) {
            EditorialPrimaryButton("Sign Out", modifier = Modifier.fillMaxWidth(), onClick = onLogout)
            Spacer(Modifier.height(8.dp))
            TextButton(
                onClick = { confirmDelete = true },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("DELETE ACCOUNT & DATA", color = EditorialCrimson, fontWeight = FontWeight.Bold, fontSize = 12.sp)
            }
        }
        Spacer(Modifier.height(16.dp))
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Delete Account?") },
            text = { Text("This permanently deletes your profile, saved skills, resumes, and progress. This cannot be undone.") },
            confirmButton = {
                TextButton(onClick = { confirmDelete = false; onDeleteAccount() }) {
                    Text("DELETE", color = EditorialCrimson, fontWeight = FontWeight.Bold)
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmDelete = false }) { Text("CANCEL") }
            }
        )
    }
}

@Composable
private fun ProfileStat(value: String, label: String, modifier: Modifier = Modifier) {
    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surface, border = BorderStroke(0.5.dp, MaterialTheme.colorScheme.outline)) {
        Column(Modifier.padding(vertical = 12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(value, fontSize = 20.sp, fontWeight = FontWeight.Black)
            Text(label.uppercase(), style = MaterialTheme.typography.labelMedium, color = MutedGrey)
        }
    }
}

@Composable
private fun DetailRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(label.uppercase(), style = MaterialTheme.typography.labelMedium, color = MutedGrey)
        Text(value, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun ToggleRow(label: String, checked: Boolean, onToggle: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(vertical = 2.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = MaterialTheme.typography.bodyMedium)
        Switch(checked = checked, onCheckedChange = { onToggle() })
    }
}

@Composable
fun SubscriptionPlansScreen(
    state: AppUiState,
    onUpgradeSandbox: (String) -> Unit,
    onBack: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        val allowSandbox = state.subscriptionStatus?.billingEnv == "sandbox" && state.me?.user?.role == "admin"
        TextButton(onClick = onBack) { Text("← BACK") }
        SectionEyebrow("Membership & Billing")
        Text("Subscription Plans", style = MaterialTheme.typography.headlineLarge)
        InlineAlertBox(
            if (allowSandbox) {
                "Admin Test Mode: sandbox activation charges ₹0 (disabled for regular users in production)."
            } else {
                "Paid subscriptions are billed securely through Google Play Billing when purchased on Google Play."
            },
            isError = false
        )

        state.plans.forEach { plan ->
            val isCurrent = state.me?.subscriptionPlanCode == plan.code
            EditorialCard(
                borderColor = if (plan.code == "premium_annual") MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
            ) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text(plan.name, style = MaterialTheme.typography.titleLarge)
                    Text(
                        if (plan.price == 0.0) "Free" else "₹${plan.price.toInt()}/${if (plan.billingPeriod == "annual") "yr" else "mo"}",
                        fontWeight = FontWeight.Black,
                        fontSize = 18.sp
                    )
                }
                Spacer(Modifier.height(4.dp))
                Text(plan.description, style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                Spacer(Modifier.height(10.dp))
                plan.features.forEach { f ->
                    Text("• $f", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(vertical = 2.dp))
                }
                Spacer(Modifier.height(14.dp))
                when {
                    isCurrent -> EditorialTag("Active Plan", containerColor = ObsidianInk, contentColor = PureWhite)
                    plan.code != "free" && allowSandbox -> EditorialPrimaryButton(
                        text = if (state.isLoading) "Activating…" else "Activate (Admin Test)",
                        modifier = Modifier.fillMaxWidth(),
                        onClick = { onUpgradeSandbox(plan.code) }
                    )
                    plan.code != "free" -> EditorialTag("Available via Google Play")
                }
            }
        }
        Spacer(Modifier.height(16.dp))
    }
}
