# Testing and Building for Android

This guide explains how to test your Expo application on a physical Android device, either by using the Expo Go development tool or by generating a standalone APK.

## Option 1: Testing with Expo Go (Fastest for Development)

Expo Go allows you to run your project on a mobile device without performing a full build.

### Prerequisites
1.  **Install Expo Go:** Download and install the "Expo Go" app from the [Google Play Store](https://play.google.com/store/apps/details?id=host.exp.exponent).
2.  **Network Connection:** Ensure your computer and your Android device are connected to the same Wi-Fi network.

### Steps
1.  **Start the Server:** Open your project terminal and run:
    ```bash
    npx expo start
    ```
2.  **Scan the QR Code:**
    -   A QR code will appear in your terminal.
    -   Open the Expo Go app on your Android device.
    -   Tap **"Scan QR Code"** and point your camera at the terminal.
3.  **Wait for Bundle:** The app will download and bundle the JavaScript. Once finished, the app will open automatically.

---

## Option 2: Creating a Standalone APK (EAS Build)

If you need a permanent `.apk` file that can be installed without the Expo Go app, use Expo Application Services (EAS).

### 1. Install EAS CLI
Install the EAS command-line interface globally:
```bash
npm install -g eas-cli
```

### 2. Log in to Expo
Log in to your Expo account (create one at [expo.dev](https://expo.dev) if you haven't):
```bash
eas login
```

### 3. Configure the Project
Initialize the EAS configuration:
```bash
eas build:configure
```
- Select **android** when prompted.
- This creates an `eas.json` file in your root directory.

### 4. Enable APK Output
By default, EAS produces `.aab` files for the Play Store. To generate an `.apk`, update your `eas.json` to include a `preview` profile:

```json
{
  "build": {
    "preview": {
      "android": {
        "buildType": "apk"
      }
    },
    "production": {}
  }
}
```

### 5. Run the Build
Start the build process on Expo's servers:
```bash
eas build -p android --profile preview
```
*Note: This can take 10-20 minutes as it runs on Expo's remote servers.*

### 6. Monitor and Install
1. **Monitor Progress:** The terminal will show a URL (e.g., `https://expo.dev/accounts/.../builds/...`). Open this in your browser to see real-time logs and progress.
2. **Download:** Once the build is complete, the terminal will provide a **download link** or a **QR code**.
3. **Install:** Open the link on your phone to download the `.apk`.
4. **Permissions:** Locate the file in your downloads and tap to install (you may need to enable "Install from unknown sources" in Android settings).

---

## Important Considerations

-   **Package Name:** Ensure you have a unique package name in your `app.json` under the `android` section:
    "android": { "package": "com.yourname.projectname" }
-   **Local Builds:** If you prefer to build locally instead of using Expo's servers, you can use the `--local` flag (requires Android Studio and Java configured on your machine):
    ```bash
    eas build -p android --profile preview --local
    ```
