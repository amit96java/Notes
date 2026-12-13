# Generate Android App Bundle (AAB) with React Native + Expo

This guide explains how to generate a production Android App Bundle (`.aab`) from a React Native + Expo project using Expo EAS Build.

> **Note:** The correct extension is **`.aab` (Android App Bundle)**, not `.abb`.

## 1. Prerequisites

Make sure you have:

- React Native + Expo project
- Node.js and npm
- Expo account
- Working Expo project
- `package.json`
- `app.json` or `app.config.js`
- `eas.json` (or configure it using EAS)

## 2. Open Your Expo Project

Open PowerShell, Command Prompt, or Windows Terminal and navigate to your project:

```bash
cd C:\Projects\TransferEaze
```

You should be in the folder containing files such as:

```text
package.json
app.json
eas.json
```

## 3. Check the Expo Project

Run:

```bash
npx expo-doctor
```

Fix any errors before creating the production build.

## 4. Install EAS CLI

If EAS CLI is not installed:

```bash
npm install --global eas-cli
```

Verify:

```bash
eas --version
```

## 5. Login to Expo

Run:

```bash
eas login
```

Then verify:

```bash
eas whoami
```

Make sure you are using the correct Expo account.

## 6. Check `app.json` / `app.config.js`

Make sure the Android application ID/package name is configured.

Example:

```json
{
  "expo": {
    "name": "TransferEaze",
    "slug": "transfereaze",
    "version": "1.0.0",
    "android": {
      "package": "com.example.transfereaze"
    }
  }
}
```

The important property is:

```json
"android": {
  "package": "com.example.transfereaze"
}
```

Do not casually change the package name once you have started setting up the Google Play application.

## 7. Check the Android Version

Example:

```json
{
  "expo": {
    "version": "1.0.0",
    "android": {
      "package": "com.example.transfereaze",
      "versionCode": 1
    }
  }
}
```

This means:

```text
version     = 1.0.0
versionCode = 1
```

For future Google Play releases, increase `versionCode`.

Example:

```text
First release:
versionName = 1.0.0
versionCode = 1

Second release:
versionName = 1.0.1
versionCode = 2

Third release:
versionName = 1.1.0
versionCode = 3
```

## 8. Configure EAS

From your project directory:

```bash
eas build:configure
```

This creates or updates:

```text
eas.json
```

## 9. Configure `eas.json`

A typical configuration can look like:

```json
{
  "build": {
    "development": {
      "developmentClient": true,
      "distribution": "internal"
    },
    "preview": {
      "distribution": "internal",
      "android": {
        "buildType": "apk"
      }
    },
    "production": {}
  }
}
```

### What the profiles mean

| Profile | Output | Purpose |
|---|---|---|
| `development` | APK | Development/debugging |
| `preview` | APK | Testing on real devices |
| `production` | **AAB** | **Google Play Store** |

Your `preview` profile explicitly contains:

```json
"android": {
  "buildType": "apk"
}
```

Therefore it generates an APK.

Your production profile:

```json
"production": {}
```

uses the default production Android build behavior and generates an AAB.

### Important

Do not change the production profile to force APK output if your goal is Google Play:

```json
"production": {
  "android": {
    "buildType": "apk"
  }
}
```

## 10. Generate the Production AAB

Run:

```bash
eas build --platform android --profile production
```

This is the main command for generating the production Android App Bundle.

## 11. Android Signing Credentials

During the first production build, EAS may ask about Android credentials/keystore.

For a new project where you do not already have a production signing setup that must be preserved, EAS can manage the Android credentials for you.

If you see something like:

```text
Generate a new Android Keystore?
```

you can allow EAS to generate/manage it for a new application.

### Important

If your existing APK was signed with an existing production keystore that must be preserved, do not blindly create a new keystore.

Keep signing credentials and passwords safe.

## 12. EAS Cloud Build

EAS uploads the project and builds the Android application in the cloud.

You may see:

```text
Build queued
```

then:

```text
Build in progress
```

and finally:

```text
Build finished
```

EAS provides a build page where you can monitor the process.

## 13. Download the AAB

After a successful build, EAS provides access to the build artifact.

Download the generated file.

You should have a file ending in:

```text
.aab
```

For example:

```text
app-release.aab
```

## 14. Verify the Build Type

For Google Play, you want:

```text
✅ Android App Bundle
   .aab
```

Not:

```text
❌ APK
   .apk
```

## 15. Complete Command Sequence

For a project that is already configured:

```bash
# Go to project
cd C:\Projects\TransferEaze

# Check project
npx expo doctor

# Install EAS CLI if required
npm install --global eas-cli

# Login
eas login

# Verify account
eas whoami

# Configure EAS if required
eas build:configure

# Generate production Android App Bundle
eas build --platform android --profile production
```

Then download the generated `.aab`.

## 16. What to Do After AAB Generation

After generating the AAB, the next Google Play process is:

```text
AAB generated
     ↓
Google Play Developer account
     ↓
Complete account verification
     ↓
Create/complete app
     ↓
Store listing
     ↓
App content
     ↓
Data Safety
     ↓
Privacy policy
     ↓
Content rating
     ↓
Internal testing
     ↓
Upload AAB
     ↓
Test application
     ↓
Closed testing if required
     ↓
Production release
     ↓
Google review
```

## 17. Common Mistakes

### Mistake 1 — Building the preview profile

If you run:

```bash
eas build --platform android --profile preview
```

your current configuration explicitly requests an APK.

For Google Play, use:

```bash
eas build --platform android --profile production
```

### Mistake 2 — Changing the package name

Do not casually change:

```json
"package": "com.example.transfereaze"
```

after you have started setting up your Google Play application.

### Mistake 3 — Forgetting the version code

Every new Google Play upload needs a higher `versionCode` than the previous uploaded version.

### Mistake 4 — Losing signing credentials

Keep your Android signing credentials/keystore information safe.

Do not commit private signing keys or passwords to GitHub.

### Mistake 5 — Trying to convert APK → AAB

If you already have an APK, do not use APK-to-AAB conversion as your normal release process.

Since you have the Expo source code, generate a fresh production AAB:

```bash
eas build --platform android --profile production
```

## 18. Final Checklist

Before uploading to Google Play:

- [ ] Expo project works correctly
- [ ] `npx expo doctor` checked
- [ ] EAS CLI installed
- [ ] Logged into correct Expo account
- [ ] Android package name confirmed
- [ ] App version confirmed
- [ ] `versionCode` confirmed
- [ ] `eas.json` has a production profile
- [ ] Production profile does not force APK output
- [ ] Android signing credentials configured
- [ ] Production build completed successfully
- [ ] `.aab` file downloaded
- [ ] AAB file exists locally
- [ ] Signing credentials backed up
- [ ] Ready for Google Play Console

## Quick Reference

### Generate AAB

```bash
eas build --platform android --profile production
```

### Generate APK for testing

With the example `preview` configuration:

```bash
eas build --platform android --profile preview
```

### Check Expo project

```bash
npx expo doctor
```

### Check Expo login

```bash
eas whoami
```

### Configure EAS

```bash
eas build:configure
```

## Key Difference

```text
Development / Preview
        ↓
       APK
        ↓
Testing

Production
        ↓
       AAB
        ↓
Google Play Store
```

Your current `eas.json` configuration supports this workflow.
