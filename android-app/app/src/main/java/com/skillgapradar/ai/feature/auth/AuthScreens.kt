package com.skillgapradar.ai.feature.auth

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.skillgapradar.ai.R
import com.skillgapradar.ai.core.storage.SavedOnboardingPrefs
import com.skillgapradar.ai.core.theme.*
import com.skillgapradar.ai.core.ui.*
import com.skillgapradar.ai.data.model.CareerRoleDto
import com.skillgapradar.ai.data.model.SkillDto
import com.skillgapradar.ai.feature.AppUiState
import com.skillgapradar.ai.feature.OtpAuthStep
import kotlinx.coroutines.delay

@Composable
fun SplashScreen(isReady: Boolean, onFinished: () -> Unit) {
    val latestOnFinished by rememberUpdatedState(onFinished)
    var minDelayDone by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        delay(650)
        minDelayDone = true
    }
    LaunchedEffect(minDelayDone, isReady) {
        if (minDelayDone && isReady) {
            latestOnFinished()
        }
    }
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(ObsidianInk),
        contentAlignment = Alignment.Center
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(
                "SKILLGAP RADAR",
                color = PureWhite,
                fontSize = 26.sp,
                fontWeight = FontWeight.Black,
                letterSpacing = 4.sp
            )
            Spacer(Modifier.height(6.dp))
            Text(
                "ADAPTIVE CAREER INTELLIGENCE",
                color = Color(0xFFA3A3A3),
                fontSize = 10.sp,
                fontWeight = FontWeight.SemiBold,
                letterSpacing = 2.6.sp
            )
            Spacer(Modifier.height(28.dp))
            CircularProgressIndicator(color = PureWhite, strokeWidth = 1.5.dp, modifier = Modifier.size(22.dp))
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun OnboardingPreferencesScreen(
    careers: List<CareerRoleDto>,
    skills: List<SkillDto>,
    initialPrefs: SavedOnboardingPrefs,
    onSkip: () -> Unit,
    onFinish: (SavedOnboardingPrefs) -> Unit
) {
    var step by remember { mutableIntStateOf(1) }
    var selectedRoleIds by remember { mutableStateOf(initialPrefs.roleIds) }
    var selectedRoleTitles by remember { mutableStateOf(initialPrefs.roleTitles) }
    var customRole by remember { mutableStateOf("") }
    var workMode by remember { mutableStateOf(initialPrefs.workMode) }
    var location by remember { mutableStateOf(initialPrefs.location) }
    var skillSearch by remember { mutableStateOf("") }
    var selectedSkillIds by remember { mutableStateOf(initialPrefs.skillIds) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .verticalScroll(rememberScrollState())
            .padding(20.dp)
    ) {
        Spacer(Modifier.height(12.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            SectionEyebrow("First Step • Preferences")
            Text("Step $step of 3", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
        }
        Spacer(Modifier.height(12.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf(1, 2, 3).forEach { i ->
                Box(
                    Modifier
                        .weight(1f)
                        .height(4.dp)
                        .background(if (step >= i) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline)
                )
            }
        }
        Spacer(Modifier.height(24.dp))

        EditorialCard(contentPadding = 20.dp) {
            when (step) {
                1 -> {
                    Text("Which roles are you interested in?", style = MaterialTheme.typography.headlineMedium)
                    Spacer(Modifier.height(6.dp))
                    Text("Select target roles so we tailor live jobs, skill gaps, and roadmaps.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(16.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        careers.forEach { role ->
                            val selected = role.id in selectedRoleIds
                            SelectableChip(
                                label = role.title,
                                selected = selected,
                                onClick = {
                                    if (selected) {
                                        selectedRoleIds = selectedRoleIds - role.id
                                        selectedRoleTitles = selectedRoleTitles - role.title
                                    } else {
                                        selectedRoleIds = selectedRoleIds + role.id
                                        selectedRoleTitles = selectedRoleTitles + role.title
                                    }
                                }
                            )
                        }
                    }
                    Spacer(Modifier.height(16.dp))
                    OutlinedTextField(
                        value = customRole,
                        onValueChange = { customRole = it },
                        label = { Text("Or type a custom role") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    if (customRole.isNotBlank()) {
                        val matches = careers.filter { it.title.contains(customRole, ignoreCase = true) }.take(4)
                        if (matches.isNotEmpty()) {
                            Spacer(Modifier.height(6.dp))
                            Surface(border = BorderStroke(1.dp, ObsidianInk), shape = EditorialShape) {
                                Column {
                                    matches.forEach { m ->
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .clickable {
                                                    selectedRoleIds = selectedRoleIds + m.id
                                                    selectedRoleTitles = selectedRoleTitles + m.title
                                                    customRole = ""
                                                }
                                                .padding(12.dp),
                                            horizontalArrangement = Arrangement.SpaceBetween
                                        ) {
                                            Text(m.title, fontWeight = FontWeight.Bold)
                                            Text("ROLE", style = MaterialTheme.typography.labelMedium, color = MutedGrey)
                                        }
                                        HorizontalDivider(color = MaterialTheme.colorScheme.outline)
                                    }
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(22.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        TextButton(onClick = onSkip) { Text("SKIP", color = MutedGrey) }
                        EditorialPrimaryButton("Next: Location →", onClick = { step = 2 })
                    }
                }

                2 -> {
                    Text("Where do you want to work?", style = MaterialTheme.typography.headlineMedium)
                    Spacer(Modifier.height(6.dp))
                    Text("Choose your preferred work mode and location.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(16.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf("any" to "Any Mode", "remote" to "Remote", "hybrid" to "Hybrid", "onsite" to "Onsite").forEach { (k, v) ->
                            SelectableChip(label = v, selected = workMode == k, onClick = { workMode = k })
                        }
                    }
                    Spacer(Modifier.height(16.dp))
                    OutlinedTextField(
                        value = location,
                        onValueChange = { location = it },
                        label = { Text("Preferred Location / Country") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(Modifier.height(10.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("Worldwide", "India", "United States", "Germany", "United Kingdom", "Europe").forEach { loc ->
                            SelectableChip(label = loc, selected = location.equals(loc, ignoreCase = true), onClick = { location = loc })
                        }
                    }
                    Spacer(Modifier.height(22.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        TextButton(onClick = { step = 1 }) { Text("← BACK", color = MutedGrey) }
                        EditorialPrimaryButton("Next: Skills →", onClick = { step = 3 })
                    }
                }

                3 -> {
                    Text("What skills do you already have?", style = MaterialTheme.typography.headlineMedium)
                    Spacer(Modifier.height(6.dp))
                    Text("Pick skills you know today. You can upload a resume later too.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(14.dp))
                    OutlinedTextField(
                        value = skillSearch,
                        onValueChange = { skillSearch = it },
                        label = { Text("Filter skills (Python, SQL, AWS…)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(Modifier.height(12.dp))
                    val filtered = skills.filter {
                        skillSearch.isBlank() ||
                            it.name.contains(skillSearch, ignoreCase = true) ||
                            it.category.contains(skillSearch, ignoreCase = true)
                    }
                    Box(Modifier.fillMaxWidth().heightIn(max = 260.dp)) {
                        LazyColumn(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            items(filtered.chunked(2)) { pair ->
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    pair.forEach { sk ->
                                        Box(Modifier.weight(1f)) {
                                            SelectableChip(
                                                label = sk.name,
                                                selected = sk.id in selectedSkillIds,
                                                modifier = Modifier.fillMaxWidth(),
                                                onClick = {
                                                    selectedSkillIds = if (sk.id in selectedSkillIds) selectedSkillIds - sk.id else selectedSkillIds + sk.id
                                                }
                                            )
                                        }
                                    }
                                    if (pair.size == 1) Spacer(Modifier.weight(1f))
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    Text("${selectedSkillIds.size} skill(s) selected", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                    Spacer(Modifier.height(20.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        TextButton(onClick = { step = 2 }) { Text("← BACK", color = MutedGrey) }
                        EditorialPrimaryButton(
                            "Verify & Sign In →",
                            onClick = {
                                val titles = if (customRole.isNotBlank()) selectedRoleTitles + customRole.trim() else selectedRoleTitles
                                onFinish(
                                    SavedOnboardingPrefs(
                                        done = true,
                                        roleIds = selectedRoleIds,
                                        roleTitles = titles,
                                        workMode = workMode,
                                        location = location.trim(),
                                        skillIds = selectedSkillIds
                                    )
                                )
                            }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun SelectableChip(
    label: String,
    selected: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Surface(
        modifier = modifier.clickable(onClick = onClick),
        shape = EditorialShape,
        color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline)
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.SemiBold,
            color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 9.dp),
            maxLines = 1
        )
    }
}

@Composable
fun DirectLoginScreen(
    isLoading: Boolean,
    authError: String?,
    onLogin: (String, String) -> Unit,
    onOpenPreferencesOtp: () -> Unit,
    onSwitchToOtp: () -> Unit,
    onForgotPassword: () -> Unit
) {
    var identifier by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .verticalScroll(rememberScrollState())
    ) {
        Box(modifier = Modifier.fillMaxWidth().background(ObsidianInk)) {
            Image(
                painter = painterResource(R.drawable.hero_careers),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.matchParentSize()
            )
            Box(
                modifier = Modifier.matchParentSize().background(
                    Brush.verticalGradient(listOf(Color(0xD90A0A0A), Color(0xCC0A0A0A)))
                )
            )
            Column(Modifier.padding(horizontal = 24.dp, vertical = 28.dp)) {
                Text("SKILLGAP RADAR", color = PureWhite, fontSize = 14.sp, fontWeight = FontWeight.Black, letterSpacing = 2.4.sp)
                Spacer(Modifier.height(10.dp))
                Text(
                    "SIGN IN TO YOUR\nCAREER PORTAL.",
                    color = PureWhite,
                    fontSize = 24.sp,
                    fontWeight = FontWeight.Black,
                    lineHeight = 28.sp
                )
            }
        }

        Column(Modifier.padding(20.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onOpenPreferencesOtp) { Text("← EDIT PREFERENCES", color = MaterialTheme.colorScheme.onSurfaceVariant) }
                EditorialTag("Sign In")
            }
            Spacer(Modifier.height(8.dp))

            if (!authError.isNullOrBlank()) {
                InlineAlertBox(authError, isError = true)
                Spacer(Modifier.height(12.dp))
            }

            EditorialCard {
                Text("Sign In", style = MaterialTheme.typography.headlineMedium)
                Spacer(Modifier.height(4.dp))
                Text("Already registered? Enter your username or email and password directly.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(16.dp))

                OutlinedTextField(
                    value = identifier,
                    onValueChange = { identifier = it },
                    label = { Text("Username or Email") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(Modifier.height(12.dp))
                OutlinedTextField(
                    value = password,
                    onValueChange = { password = it },
                    label = { Text("Password") },
                    singleLine = true,
                    visualTransformation = PasswordVisualTransformation(),
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(Modifier.height(18.dp))
                EditorialPrimaryButton(
                    text = if (isLoading) "Signing In…" else "Sign In →",
                    enabled = !isLoading && identifier.isNotBlank() && password.isNotBlank(),
                    modifier = Modifier.fillMaxWidth(),
                    onClick = { onLogin(identifier, password) }
                )
                Spacer(Modifier.height(10.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    TextButton(onClick = onSwitchToOtp) { Text("Verify via Email OTP", fontSize = 12.sp) }
                    TextButton(onClick = onForgotPassword) { Text("Forgot Password?", fontSize = 12.sp) }
                }
            }

            Spacer(Modifier.height(14.dp))
            EditorialOutlineButton(
                text = "New user? Set Preferences & Verify",
                modifier = Modifier.fillMaxWidth(),
                onClick = onOpenPreferencesOtp
            )
        }
    }
}

@Composable
fun OtpAuthScreen(
    state: AppUiState,
    onFirebaseSignup: (String, String, String) -> Unit,
    onFirebaseConfirm: () -> Unit,
    onRequestOtp: (String) -> Unit,
    onVerifyOtp: (String) -> Unit,
    onCompleteExistingLogin: (String) -> Unit,
    onCompleteNewRegister: (String, String, String) -> Unit,
    onResetEmail: () -> Unit,
    onSwitchToDirectLogin: () -> Unit,
    onEditPreferences: () -> Unit
) {
    var email by remember(state.otpEmail) { mutableStateOf(state.otpEmail) }
    var otp by remember { mutableStateOf("") }
    var fullName by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var confirm by remember { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .verticalScroll(rememberScrollState())
    ) {
        Box(modifier = Modifier.fillMaxWidth().background(ObsidianInk)) {
            Image(
                painter = painterResource(R.drawable.hero_careers),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.matchParentSize()
            )
            Box(
                modifier = Modifier.matchParentSize().background(
                    Brush.verticalGradient(listOf(Color(0xD90A0A0A), Color(0xCC0A0A0A)))
                )
            )
            Column(Modifier.padding(horizontal = 24.dp, vertical = 24.dp)) {
                Text("SKILLGAP RADAR", color = PureWhite, fontSize = 14.sp, fontWeight = FontWeight.Black, letterSpacing = 2.4.sp)
                Spacer(Modifier.height(6.dp))
                Text("VERIFY EMAIL & CONTINUE.", color = PureWhite, fontSize = 21.sp, fontWeight = FontWeight.Black)
            }
        }

        Column(Modifier.padding(20.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onEditPreferences) { Text("← PREFERENCES", color = MaterialTheme.colorScheme.onSurfaceVariant) }
                EditorialTag(
                    when (state.otpStep) {
                        OtpAuthStep.REQUEST_EMAIL -> "Step 1: Verify Email"
                        OtpAuthStep.ENTER_OTP -> "Step 2: Enter OTP"
                        OtpAuthStep.EXISTING_PASSWORD -> "Step 3: Password"
                        OtpAuthStep.NEW_REGISTER -> "Step 3: Create Account"
                    }
                )
            }
            Spacer(Modifier.height(8.dp))

            if (!state.authError.isNullOrBlank()) {
                InlineAlertBox(state.authError, isError = true)
                Spacer(Modifier.height(12.dp))
            }

            EditorialCard {
                if (state.firebaseConfig.enabled) {
                    Text("Verify Your Email", style = MaterialTheme.typography.headlineMedium)
                    Spacer(Modifier.height(4.dp))
                    Text(
                        "Enter your details below — Google Firebase sends a real verification link directly to any email address.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(Modifier.height(14.dp))
                    OutlinedTextField(
                        value = fullName,
                        onValueChange = { fullName = it },
                        label = { Text("Username / Full Name") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(Modifier.height(10.dp))
                    OutlinedTextField(
                        value = email,
                        onValueChange = { email = it },
                        label = { Text("Email Address") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(Modifier.height(10.dp))
                    OutlinedTextField(
                        value = password,
                        onValueChange = { password = it },
                        label = { Text("Password (min 8 characters)") },
                        visualTransformation = PasswordVisualTransformation(),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(Modifier.height(16.dp))
                    EditorialPrimaryButton(
                        text = if (state.isLoading) "Sending…" else "Send Verification Link →",
                        enabled = !state.isLoading && fullName.length >= 2 && email.contains("@") && password.length >= 8,
                        modifier = Modifier.fillMaxWidth(),
                        onClick = { onFirebaseSignup(fullName, email, password) }
                    )
                    if (state.fbEmailSent) {
                        Spacer(Modifier.height(14.dp))
                        InlineAlertBox(
                            "Verification link sent to ${state.fbPendingEmail}! Open your inbox (check Spam too), click the link, then tap below.",
                            isError = false
                        )
                        Spacer(Modifier.height(10.dp))
                        EditorialPrimaryButton(
                            text = if (state.isLoading) "Checking…" else "I've Verified — Continue →",
                            enabled = !state.isLoading,
                            modifier = Modifier.fillMaxWidth(),
                            onClick = onFirebaseConfirm
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    TextButton(onClick = onSwitchToDirectLogin, modifier = Modifier.fillMaxWidth()) {
                        Text("Already registered? Sign in directly →")
                    }
                } else when (state.otpStep) {
                    OtpAuthStep.REQUEST_EMAIL -> {
                        Text("Verify Your Email", style = MaterialTheme.typography.headlineMedium)
                        Spacer(Modifier.height(4.dp))
                        Text("We'll send a 6-digit OTP to verify your email before setting or entering your password.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(14.dp))
                        OutlinedTextField(
                            value = email,
                            onValueChange = { email = it },
                            label = { Text("Email Address") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        Spacer(Modifier.height(16.dp))
                        EditorialPrimaryButton(
                            text = if (state.isLoading) "Sending…" else "Send 6-Digit OTP →",
                            enabled = !state.isLoading && email.contains("@"),
                            modifier = Modifier.fillMaxWidth(),
                            onClick = { onRequestOtp(email) }
                        )
                        Spacer(Modifier.height(8.dp))
                        TextButton(onClick = onSwitchToDirectLogin, modifier = Modifier.fillMaxWidth()) {
                            Text("Already registered? Sign in directly →")
                        }
                    }

                    OtpAuthStep.ENTER_OTP -> {
                        Text("Enter 6-Digit OTP", style = MaterialTheme.typography.headlineMedium)
                        Text("A 6-digit verification code has been sent to ${state.otpEmail}", style = MaterialTheme.typography.bodyMedium, color = MutedGrey)
                        Spacer(Modifier.height(12.dp))
                        OutlinedTextField(
                            value = otp,
                            onValueChange = { if (it.length <= 6) otp = it.filter(Char::isDigit) },
                            label = { Text("6-Digit Email OTP") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            singleLine = true,
                            textStyle = LocalTextStyle.current.copy(textAlign = TextAlign.Center, fontSize = 22.sp, fontWeight = FontWeight.Black, letterSpacing = 8.sp),
                            modifier = Modifier.fillMaxWidth()
                        )
                        Spacer(Modifier.height(16.dp))
                        EditorialPrimaryButton(
                            text = if (state.isLoading) "Verifying…" else "Verify OTP →",
                            enabled = !state.isLoading && otp.length == 6,
                            modifier = Modifier.fillMaxWidth(),
                            onClick = { onVerifyOtp(otp) }
                        )
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            TextButton(onClick = onResetEmail) { Text("Change Email") }
                            TextButton(onClick = { onRequestOtp(state.otpEmail) }) { Text("Resend Code") }
                        }
                    }

                    OtpAuthStep.EXISTING_PASSWORD -> {
                        EditorialTag("✓ Verified: ${state.otpEmail}", containerColor = StoneSurface)
                        Spacer(Modifier.height(10.dp))
                        InlineAlertBox("This email already exists — enter your password to sign in.", isError = false)
                        Spacer(Modifier.height(12.dp))
                        OutlinedTextField(
                            value = password,
                            onValueChange = { password = it },
                            label = { Text("Password") },
                            visualTransformation = PasswordVisualTransformation(),
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        Spacer(Modifier.height(16.dp))
                        EditorialPrimaryButton(
                            text = if (state.isLoading) "Signing In…" else "Sign In & Continue",
                            enabled = !state.isLoading && password.isNotBlank(),
                            modifier = Modifier.fillMaxWidth(),
                            onClick = { onCompleteExistingLogin(password) }
                        )
                    }

                    OtpAuthStep.NEW_REGISTER -> {
                        EditorialTag("✓ Verified: ${state.otpEmail}", containerColor = StoneSurface)
                        Spacer(Modifier.height(12.dp))
                        OutlinedTextField(
                            value = fullName,
                            onValueChange = { fullName = it },
                            label = { Text("Username / Full Name") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        Spacer(Modifier.height(10.dp))
                        OutlinedTextField(
                            value = password,
                            onValueChange = { password = it },
                            label = { Text("Create Password (min 8 chars)") },
                            visualTransformation = PasswordVisualTransformation(),
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        Spacer(Modifier.height(10.dp))
                        OutlinedTextField(
                            value = confirm,
                            onValueChange = { confirm = it },
                            label = { Text("Confirm Password") },
                            visualTransformation = PasswordVisualTransformation(),
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        Spacer(Modifier.height(16.dp))
                        EditorialPrimaryButton(
                            text = if (state.isLoading) "Creating…" else "Create Verified Account →",
                            enabled = !state.isLoading && fullName.length >= 2 && password.length >= 8 && confirm.length >= 8,
                            modifier = Modifier.fillMaxWidth(),
                            onClick = { onCompleteNewRegister(fullName, password, confirm) }
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun ForgotPasswordScreen(
    message: String?,
    error: String?,
    onSend: (String) -> Unit,
    onBack: () -> Unit
) {
    var email by remember { mutableStateOf("") }
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .padding(20.dp)
    ) {
        TextButton(onClick = onBack) { Text("← BACK TO SIGN IN") }
        Spacer(Modifier.height(12.dp))
        EditorialCard {
            Text("Reset Password", style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(6.dp))
            Text("Enter your account email and we'll issue password reset instructions.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(14.dp))
            if (!error.isNullOrBlank()) {
                InlineAlertBox(error, isError = true)
                Spacer(Modifier.height(10.dp))
            }
            if (!message.isNullOrBlank()) {
                InlineAlertBox(message, isError = false)
                Spacer(Modifier.height(10.dp))
            }
            OutlinedTextField(
                value = email,
                onValueChange = { email = it },
                label = { Text("Email Address") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(16.dp))
            EditorialPrimaryButton(
                "Send Reset Link",
                modifier = Modifier.fillMaxWidth(),
                enabled = email.contains("@"),
                onClick = { onSend(email) }
            )
        }
    }
}
