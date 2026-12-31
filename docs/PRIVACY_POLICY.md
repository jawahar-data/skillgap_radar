# SkillGap Radar AI — Privacy Policy (Template)

> Draft policy for development and college demonstration. Have qualified legal counsel review before public Play Store launch.

## Data We Collect
- Account details: full name, email address, country, preferred language.
- Career profile: education, experience level, target role, location/work preferences, weekly learning hours, learning budget.
- Resume files (PDF/DOCX): processed **only after explicit user consent** to extract technical skill keywords and experience indicators.
- Learning & assessment records: roadmap progress, hours logged, quiz attempts, verified skill badges.
- Subscription status metadata (never raw card/UPI numbers; production billing is handled by Google Play).

## How We Use Data
- Identify skill gaps against your chosen target role and job listings.
- Rank relevant jobs, courses, and learning paths.
- Calculate model-based readiness and What-If projections (never presented as hiring guarantees).

## Data Sharing & Third Parties
- We do **not** send your resume or personal identity to third-party job boards, YouTube, or course providers.
- External job/course links open in their official websites or apps under their own terms.

## Your Rights & Controls
- **Export data**: `GET /api/v1/users/me/export` or via Profile → Export Data.
- **Delete resumes**: Delete individual uploaded resumes and extracted data anytime.
- **Delete account**: Permanently delete your account, skills, resumes, progress, and notifications via Profile → Delete Account (`DELETE /api/v1/users/me`).
- **Notifications**: Toggle each notification category independently.
