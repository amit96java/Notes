# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
npm install                                  # install deps
npx expo start                               # dev server (scan QR with Expo Go)
npm run android                              # expo run:android (local native build)
npm run ios                                  # expo run:ios
eas build -p android --profile preview       # remote APK build (see BUILD_ANDROID.md)
```

There are no lint or test scripts configured. TypeScript runs in `strict` mode via `expo/tsconfig.base`; rely on `tsc --noEmit` to type-check.

## Architecture

Expo SDK 58 / React Native 0.88.1 / React 19.3.0 app with `newArchEnabled` and the React Compiler experiment turned on. Routing is file-based via **expo-router**.

### Routing layout

- `app/_layout.tsx` is the root Stack with two screens: `(auth)/login` and `(tabs)`.
- `app/(auth)/login.tsx` is the only auth screen.
- `app/(tabs)/_layout.tsx` mounts `<LocationTracker />` **alongside** the tab navigator — so background/foreground location tracking starts as soon as the user enters the authed area and is torn down on unmount. Anything that should run only while logged in belongs in this layout, not in individual screens.

### Session & user types

Auth state is a single AsyncStorage key `'user'` written by `login.tsx`. The login response carries `userType` (`'vehicle'` or `'agent'`/`'driver'`) and the screen normalises an `id` field from either `vehicleId` or `driverId`. Almost every screen branches on `userType`:

- `app/(tabs)/index.tsx` chooses a different list endpoint (`rideTransferByVehicle/{id}` vs `rideTransferByDriver/{id}`) and filters statuses differently (vehicles see `VEHICLEASSIGNED|ONGOING|COMPLETED`; agents see `READYFORPICKUP`).
- `components/PickupDetailView.tsx` picks the OTP `flag` (vehicle = 1, driver = 0), and the image upload / OTP UI only render for specific `(userType, transferStatus)` combinations.

When changing transfer flows, keep both branches in mind — the same screen serves two roles.

### `agentInvolved` flag and OTP flow

The `agentInvolved` field on `PickupRequest` controls whether a separate agent handles physical pickup or the vehicle goes directly to the sender.

**Full flow by scenario:**

| Scenario | VEHICLEASSIGNED | ONGOING |
|---|---|---|
| vehicle + `agentInvolved=false` | Type Start OTP + image upload → Start Ride (OTP sent with start API) | Completion OTP (`flag=1`) + image upload → Complete |
| vehicle + `agentInvolved=true` | Image upload only (no start OTP) → Start Ride | Completion OTP (`flag=1`) + image upload → Complete |
| agent/driver + `READYFORPICKUP` | — | Pickup OTP (`flag=0`) + image upload → Complete |

**Start OTP** (`VEHICLEASSIGNED`, vehicle + `agentInvolved=false`):
- OTP input is always visible; there is **no separate "Verify OTP" button**
- The user types the OTP directly into `startOtpInput`, then clicks "Start Transfer" / "Slide to Start Ride"
- The OTP is **not** pre-verified via `otpvalidate` — it is passed directly as `otp=` to `PUT /transfer/requestTransferUpdate`
- "Start Transfer" / "Slide to Start Ride" button is disabled until `startOtpInput.length >= 4` **and** at least one image is uploaded
- When `agentInvolved=true` the agent handles pickup on their own screen; the vehicle sees no OTP input at all
- Only `startOtpInput` state is needed — `startOtpVerified` and `verifyingStartOtp` states and `handleVerifyStartOtp` function have been removed
- **Wrong OTP behavior:** The backend returns HTTP `401` (not 400) when the OTP is incorrect. `authenticatedFetch` is patched to treat a 401 that survives a token-refresh retry as a business error — it returns the response rather than throwing `TokenExpiredError`. `handleRequestTransferUpdate` reads the response body, detects OTP/invalid keywords, and shows an inline error card ("Invalid OTP. Please check the OTP and try again."). Do **not** revert the `apiClient.ts` change or the wrong-OTP path will log the user out.

**Completion OTP** (`ONGOING`, `flag=1`):
- Always required for the vehicle regardless of `agentInvolved`
- Verified via `GET /transfer/otpvalidate?flag=1` — response shape: `{"success": boolean, "transferStatus": string}`
- Charges 5% completion fee
- Button stays disabled until at least one END image is uploaded
- **Error handling in `handleVerifyOtp`:** Checks `response.ok` first. If non-2xx, reads raw body text and scans for wallet/balance/insufficient keywords to show the correct wallet error instead of the generic "Invalid OTP" message. If 2xx but `data.success === false`, scans `data.message`/`data.error` for the same keywords. Uses `setErrorMessage(...)` (inline error card) — never `Alert.alert`. Uses `console.log` — never `console.error`.

The start OTP UI appears in **both** the package-parcel branch (`TransferImageUpload` component) and the non-package inline branch. Any new `VEHICLEASSIGNED` branch added in the future must include the same `!pickup.agentInvolved` guard.

### Image upload flow (vehicle users)

Vehicle users upload images **twice** per transfer — once before starting and once to complete:

1. **Start ride** (`transferStatus === 'VEHICLEASSIGNED'`): Images are uploaded before the ride begins. `rideStage=START` is sent to the API.
2. **Complete ride** (`transferStatus === 'ONGOING'`): Images are uploaded as part of OTP verification to close the transfer. `rideStage=END` is sent to the API.

All uploads go to `POST /api/transfers/{transferId}/media` with FormData fields: `file`, `mediaType=PHOTO`, `mediaUploadBy` (`VEHICLE` or `AGENT`), and `rideStage` (`START` or `END`).

Fetching already-uploaded photos uses `GET /api/transfers/{id}/media?mediaUploadBy=&rideStage=` — **both** query params must be sent so each stage only loads its own photos. Without `rideStage` in the fetch, START photos would leak into the ONGOING completion gallery and the OTP button would appear unlocked before any END photos are uploaded.

**Service type → upload component mapping (all modules covered):**

| serviceType | parcelType | Upload component | rideStage |
|---|---|---|---|
| TRANSFERSERVICE | package | `components/TransferImageUpload.tsx` | START (default prop) |
| TRANSFERSERVICE | bike / car | Inline section in `PickupDetailView.tsx` | START (transferStatus check) |
| HOMESHIFTING | any | Inline section in `PickupDetailView.tsx` | START (transferStatus check) |
| BOOKVEHICLE | any | Inline section in `PickupDetailView.tsx` | START (transferStatus check) |
| Any (vehicle ONGOING) | any | Inline section in `PickupDetailView.tsx` | END (transferStatus check) |
| Any (agent/driver READYFORPICKUP) | any | Inline section in `PickupDetailView.tsx` | END (falls to else) |

`components/TransferImageUpload.tsx` is a self-contained reusable component that manages its own fetch/upload/preview state. It accepts a `rideStage` prop (`'START' | 'END'`, defaults to `'START'`). When adding new service types or parcel types that need image uploads, prefer reusing this component over duplicating the inline pattern.

The `uploadImages()` function in `PickupDetailView.tsx` is shared across both stages — it derives `rideStage` from `pickup.transferStatus` (`VEHICLEASSIGNED` → `START`, anything else → `END`). Do not split it into separate functions; keep the single function and the `transferStatus` check.

The "Slide to Start Ride" button (`!isPackageParcel` branch) is both visually disabled and truly non-interactive (`disabled` prop) when `uploadedPhotos.length === 0`. Do not revert this — without it the button was tappable with zero photos.

### Keyboard-aware input handling

Every screen or component that contains a `TextInput` must ensure the keyboard does not cover the input when it opens. The established pattern across this app:

```tsx
<KeyboardAvoidingView
  style={{ flex: 1 }}
  behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
>
  <ScrollView>
    {/* inputs here */}
  </ScrollView>
</KeyboardAvoidingView>
```

**Current status by file:**

| File | Has KeyboardAvoidingView |
|---|---|
| `app/(auth)/login.tsx` | ✓ |
| `app/(auth)/register.tsx` | ✓ |
| `app/(tabs)/wallet.tsx` | ✓ |
| `components/PickupDetailView.tsx` | ✓ (wraps ScrollView inside Modal) |

In `PickupDetailView.tsx` the `KeyboardAvoidingView` sits between the fixed header `View` and the `ScrollView`, so the header is unaffected. The full-screen image `Modal` sits outside the `KeyboardAvoidingView` intentionally — it contains no inputs.

When adding new screens or components with `TextInput`, always follow this pattern. Do not add bare `TextInput` inside a plain `View` without keyboard avoidance.

### Push notifications & Firebase

Firebase project: `transfereaze-d48cc`. FCM token is obtained at login via `registerForPushNotificationsAsync()` in `services/NotificationService.ts` and sent to the backend as `?fcmToken=` on `POST /v1/role-login`.

#### Two notification paths

**1. Notifee full-screen (background / killed state)**
Used exclusively for `RIDE_REQUEST` when the app is not in the foreground. Displays an Ola/Uber-style incoming-call overlay (`AndroidCategory.CALL` + `fullScreenAction`), looping ringtone, and Accept/Decline action buttons. Implemented in `services/notifee/notifee.native.ts:displayIncomingRideRequest()`. The background task that triggers it is `services/backgroundNotificationTask.ts`, registered via `expo-task-manager`.

**2. expo-notifications (foreground)**
For `RIDE_REQUEST` while the app is open, the banner is **suppressed** (`shouldShowBanner: false`) and the app navigates directly to `/incoming-request`. For all other notification types, the standard banner is shown. Handler is in `services/NotificationService.ts:setNotificationHandler`.

Non-ride-request notifications (general alerts) always use the expo-notifications banner path and are never touched by notifee.

#### FCM payload — required fields

All values must be **strings** in the FCM data map. The backend must send:

| Field | Type | Notes |
|---|---|---|
| `type` | string | Must be `"RIDE_REQUEST"` to trigger ride flow |
| `requestId` | string | Transfer ID |
| `source` | string | Pickup address |
| `destination` | string | Drop-off address |
| `rideCost` | string | Shown as `₹{rideCost}` |
| `distanceKm` | string | Shown as `{distanceKm} km` |
| `vehicleType` | string | e.g. `TRUCK` — `VehicleTypeEnum` name (TRANSFERSERVICE) |
| `requiredVehicle` | string | e.g. `Tata Ace`, `14ft Closed` — `VendorPickupVehicleEnum.displayName` (BOOKVEHICLE / HOMESHIFTING); preferred over `vehicleType` when present |
| `serviceType` | string | e.g. `HOMESHIFTING` |
| `pickupDate` | string | e.g. `25 Sep 2026` |
| `pickupSchedule` | string | e.g. `Morning` |
| `helperCount` | string | Shown only when `> 0` |
| `parcelWeight` | string | e.g. `"10"` (kg) — from `parcelDetails.parcelWeight`; empty when 0/absent |
| `parcelDimensions` | string | e.g. `"2×1.5×1 ft"` — pre-formatted `L×W×H unit`; empty when any dimension is null |
| `title` | string | Notification title (optional, fallback: `'New Booking Available'`) |
| `body` | string | Overrides auto-built body if present |

The notifee notification body is auto-constructed from individual fields as three lines:
```
{source} → {destination}
₹{rideCost} • {distanceKm} km • {parcelWeight} kg • {helperCount} helpers
{requiredVehicle|vehicleType|serviceType} | {pickupDate} | {pickupSchedule}
```

`requiredVehicle` takes priority in line 3 — it holds the specific human-readable vehicle name (e.g. "Container 20ft") for BOOKVEHICLE and HOMESHIFTING bookings. Falls back to `vehicleType` then `serviceType`.

`parcelWeight` is shown in line 2 alongside cost and distance. `parcelDimensions` (e.g. "2×1.5×1 ft") is only shown in the in-app `/incoming-request` screen (scale icon for weight, cube icon for dimensions) — not in the notification body to avoid truncation.

#### Notification data flow

All FCM fields are forwarded as route params by `app/_layout.tsx:openTransferDetails()` when routing to `/incoming-request`. The screen uses these params as **immediate fallbacks** before the API enrichment fetch completes — so cost, distance, and schedule show instantly on arrival, not after loading.

#### Backend FCM sender

**File:** `../samadhan/src/main/java/com/samadhan/util/FireBaseMessagingService.java` — `notifyVehicles()` method.

- Sends a **data-only** FCM message (no `setNotification()` block) so the driver app's background handler runs on killed-app state and can display the Notifee full-screen UI. A notification block would cause FCM's native SDK to intercept it and only show a tray notification.
- All payload values must be strings — primitives are converted via `String.valueOf()`.
- `pickupDate` is a `LocalDate` → serialised as ISO string (`yyyy-MM-dd`, e.g. `2026-09-25`).
- `helperCount` defaults to `"0"` if null.
- `requiredVehicle` is set from `VendorPickupVehicleEnum.getDisplayName()` — populated for BOOKVEHICLE and HOMESHIFTING bookings, empty string otherwise.
- `parcelWeight` and `parcelDimensions` are derived from `request.getParcelDetails()` — weight omitted if `<= 0`, dimensions omitted if any of length/width/height is null. Formatted by private `fmtNum()` helper (strips trailing `.0`).
- Triggered by `TransferRequestServiceImpl` at lines 344 (new request) and 534 (re-notify after cancellation).
- FCM token is stored on the `Vehicle` entity (`fcm_token` column), set at login via `driversServiceImpl.loginRole()`.

#### Key files

| File | Role |
|---|---|
| `services/NotificationService.ts` | FCM token registration, foreground handler, channel setup |
| `services/backgroundNotificationTask.ts` | Background/killed FCM handler → triggers notifee display |
| `services/notifee/notifee.native.ts` | Full-screen notification display, action handlers |
| `services/notifee/types.ts` | `RideRequestPayload` type (all FCM fields typed here) |
| `services/RingtoneService.ts` | Looping audio playback (30s auto-stop) |
| `services/rideLauncher/` | Bridge to `RideLauncherModule.kt` — launches app over lock screen |
| `plugins/withFullScreenIntent.js` | Config plugin: `WAKE_LOCK`, `DISABLE_KEYGUARD`, `showWhenLocked=true` |
| `app/_layout.tsx` | Root: cold-start detection, routing, listener cleanup |
| `app/incoming-request.tsx` | Accept/Decline UI, auto-accept via `autoAccept=1` route param; shows `requiredVehicle` (truck icon) for BOOKVEHICLE/HOMESHIFTING; success shows green tick overlay then navigates to `/(tabs)` with `openTransferId` param |
| `components/FullScreenNotifPermissionPrompt.tsx` | One-time setup: full-screen intent + overlay + battery opt |

#### Cold-start routing

Three independent cold-start paths all converge on `routeIfRideRequest()` in `app/_layout.tsx`:
1. `Notifications.getLastNotificationResponseAsync()` — user tapped expo tray notification
2. `getInitialFullScreenNotification()` — user tapped notifee full-screen overlay (sets `autoAccept=1` if Accept was pressed)
3. `getInitialRidePayload()` — RideLauncherModule stash (screen was unlocked)

### Wallet & fee deductions

**Fee structure per transfer:**

| Action | Fee | API endpoint |
|---|---|---|
| Accept ride | ₹20 flat | `POST /transfer/requestTransferApproval` |
| Start ride | 2.5% of rideCost | `PUT /transfer/requestTransferUpdate` |
| Complete ride (OTP) | 5% of rideCost | `GET /transfer/otpvalidate` |

**Wallet screen** (`app/(tabs)/wallet.tsx`): fetches balance from `GET /transferVendor/wallet-vendor/{vendorId}`. Recharge goes through Razorpay — creates an order via `POST /pay/wallet/create-order`, opens the native Razorpay checkout, then confirms via `POST /pay/wallet/payment-success`.

**Razorpay key** is stored in `PAYMENT_CONFIG.RAZORPAY_KEY` in `constants/Config.ts` — do not hardcode it in `wallet.tsx`.

**`payment-success` body — all three Razorpay fields are required:**
```ts
{
  vendorId,
  amount,
  razorpayPaymentId: paymentData.razorpay_payment_id,
  razorpayOrderId:   paymentData.razorpay_order_id,    // required — backend verifies HMAC signature
  razorpaySignature: paymentData.razorpay_signature,   // required — backend verifies HMAC signature
}
```
The backend (`PaymentController.paymentSuccess`) runs `isValidPaymentSignature(orderId, paymentId, signature)` as its **first step** and returns HTTP 400 "Invalid Signature" if any of the three are missing or wrong. Without `razorpayOrderId` + `razorpaySignature`, the wallet is never credited. The backend also ignores the client-supplied `amount` — it re-fetches the amount directly from Razorpay for security.

**Low-wallet error handling** — implemented in `app/incoming-request.tsx`, `components/TransferDetailModal.tsx`, and `components/PickupDetailView.tsx` (completion OTP):

When the backend rejects due to insufficient balance it returns a non-2xx response with an error body. The handler reads the raw `errorText` from the response, checks it for wallet/balance/insufficient keywords, and sets an inline error card (never `Alert.alert` — see [Inline error card pattern](#inline-error-card-pattern)):

```ts
const errorText = await response.text();
console.log('Action Failed:', errorText); // console.log only — console.error triggers LogBox overlay
const lower = errorText.toLowerCase();
const message =
  lower.includes('wallet') || lower.includes('balance') || lower.includes('insufficient')
    ? 'Cannot complete ride due to low wallet balance. Please recharge your wallet and try again.'
    : 'Invalid OTP. Please try again.';
setErrorMessage(message);
```

**Two-level check in `handleVerifyOtp` (`PickupDetailView.tsx`):**
1. If `!response.ok` → read raw body text → scan for wallet keywords
2. If `response.ok` but `data.success === false` → scan `data.message`/`data.error` for wallet keywords

Apply the same two-level check to any future action in `PickupDetailView.tsx` that charges a fee (start-ride already uses inline error cards for OTP errors via `handleRequestTransferUpdate`).

**Accept ride success flow — two paths:**

**Path 1 — Notification flow** (`app/incoming-request.tsx` → `app/(tabs)/index.tsx`):

On a successful accept the screen does **not** navigate immediately. Instead:
1. Button shows `ActivityIndicator` while the API call is in flight.
2. On `response.ok`, `accepted` state is set to `true` — an absolute-positioned full-screen overlay renders a green circle with a white checkmark, "Ride Accepted!" heading, and "Opening transfer details…" subtitle.
3. After **1.5 s** (`setTimeout`), `router.replace({ pathname: '/(tabs)', params: { openTransferId: requestId } })` is called.
4. In `index.tsx`, `useLocalSearchParams` reads `openTransferId`. A `useEffect` watching `[pickups, openTransferId]` finds the matching transfer after the list reloads (triggered by `useFocusEffect`) and calls `setSelectedPickup(match)` to open `PickupDetailView` automatically. `autoOpenedRef` prevents a double-open if pickups state updates again.

**Path 2 — Available Transfers flow** (`app/(tabs)/available-transfers.tsx` → `components/TransferDetailModal.tsx` → `app/(tabs)/index.tsx`):

When a vehicle user accepts from the Available Transfers screen (hamburger → Available Transfer Request → card tap → Accept button in `TransferDetailModal`):
1. On `response.ok`, `accepted` state is set to `true` in `TransferDetailModal` — the same green tick success overlay renders over the modal content.
2. After **1.5 s**, `onClose()` is called first (to reset `modalVisible` in the parent), then `router.replace({ pathname: '/(tabs)', params: { openTransferId: transfer.id } })`.
3. `index.tsx` auto-opens the matching transfer via the same `openTransferId` mechanism as Path 1.

Do not revert the 1.5 s delay — it exists to let the user see the confirmation before the screen transitions.

**Tab screen state persistence pitfall:**

Tab screens (anything under `app/(tabs)/`) are **kept mounted in memory** by React Navigation when switching tabs — they are never unmounted between tab switches. This means local component state (including nested component state like `accepted`, `loading` in a modal) persists across tab switches.

Bug that was fixed: After accepting via `TransferDetailModal`, `router.replace('/(tabs)')` switched the active tab but left `AvailableTransfersScreen` (and the `TransferDetailModal` inside it) mounted with `accepted = true` and `modalVisible = true`. When the user returned to the Available Transfers tab, the modal re-appeared with the success overlay already visible.

**Fix pattern** — always applied to modals rendered inside tab screens:

```tsx
// Reset state when modal is hidden — tab screens stay mounted across tab switches.
useEffect(() => {
  if (!visible) {
    setAccepted(false);
    setLoading(false);
    setErrorMessage(null);
  }
}, [visible]);
```

And in the accept timeout, call `onClose()` *before* `router.replace()` so `visible` flips to `false` and the `useEffect` fires:

```tsx
setTimeout(() => {
  onClose();   // triggers the useEffect reset above
  router.replace({ pathname: '/(tabs)', params: { openTransferId: id } } as any);
}, 1500);
```

Apply this pattern to any modal that has async action state and lives inside a tab screen.

### API response shape — ride list endpoints

The backend may return one of three shapes from `GET /transfer/rideTransferByVehicle/{id}?status=...`:

| Shape | When | `rides` field |
|---|---|---|
| Raw JSON array `[...]` | Legacy / some endpoints | Array is the list |
| Spring Page `{ content, totalElements, totalPages, number, size }` | Paginated endpoints | `content` is the list |
| Custom paginated `{ rides, totalElements, totalPages, page, size }` | Already-normalised | `rides` is the list |

`services/rideTransferService.ts` handles all three via `normalizePaginatedResponse(data, page, size)`:

```ts
function normalizePaginatedResponse(data: any, page: number, size: number): PaginatedRideResponse {
  if (Array.isArray(data)) {
    return { rides: data, totalElements: data.length, totalPages: 1, page, size };
  }
  if (data.content !== undefined) {
    return {
      rides: data.content,
      totalElements: data.totalElements ?? data.content.length,
      totalPages: data.totalPages ?? 1,
      page: data.number ?? page,
      size: data.size ?? size,
    };
  }
  return data as PaginatedRideResponse;
}
```

This normalizer is applied to `fetchVehicleRides`, `fetchCompletedRides`, and `fetchAvailableRides`. `fetchDriverRides` has its own legacy-array branch and is separate.

**Never** use `return response.json() as Promise<PaginatedRideResponse>` for these endpoints — the cast does not transform the shape and will silently produce `rides: undefined`, which renders an empty list even when the server returns data.

### Backend configuration

All HTTP calls go through `getBaseUrl()` in `constants/Config.ts`. The committed value points at the Railway production host; the commented-out `HOST`/`PORT` block is the local-dev pattern (uncomment and swap `getBaseUrl` to switch). Endpoints called by the app:

- `POST /v1/role-login?UserName=&password=` — login
- `GET /transfer/rideTransferByVehicle/{id}` / `GET /transfer/rideTransferByDriver/{id}` — list
- `GET /transfer/otpvalidate?transferId=&otp=&flag=&userType=User` — OTP verification; `flag=0` = agent/driver pickup OTP only; `flag=1` = vehicle completion OTP (charges 5% fee). Response shape: `{"success": boolean, "transferStatus": string}`. Vehicle start OTP is **not** sent here — it goes directly to `requestTransferUpdate`.
- `PUT /transfer/requestTransferUpdate?transferId=&rideStatusflag=0&userType=User&otp=&vehicleId=` — start transfer (charges 2.5% start fee); `otp` is the start OTP typed by the user (`startOtpInput`), sent directly without prior verification via `otpvalidate`
- `PATCH /vehicle/update-roleLocation/{id}?lat=&lng=&userType=` — periodic location ping
- `POST /api/transfers/{id}/media` — image upload (FormData: file, mediaType, mediaUploadBy, rideStage)
- `GET /api/transfers/{id}/media?mediaUploadBy=&rideStage=` — fetch uploaded photos filtered by uploader and stage

### Location tracking

`components/LocationTracker.tsx` does three things in parallel, all keyed off the `'user'` blob in AsyncStorage:

1. An immediate `getCurrentPositionAsync` on mount.
2. A `setInterval` (default 10s, from `getLocationFetchInterval()`) for foreground updates.
3. `Location.startLocationUpdatesAsync` driving the `background-location-task` defined via `TaskManager.defineTask` at module load.

The background task is registered at import time, so the file must be imported once before background updates can fire — currently that happens via the `(tabs)` layout. Login refuses to proceed unless foreground location permission **and** location services are both available; preserve that gate when touching the login flow.

### `utils/apiClient.ts` — auth & business 401 handling

`authenticatedFetch` wraps every API call with JWT auth and a single token-refresh retry on 401.

**Flow:**
1. Attaches `Authorization: Bearer <token>` from AsyncStorage (auto-refreshes if `tokenExpiry` is past).
2. On **401**: calls `refreshAccessToken()` using the stored `refreshToken`.
   - If refresh **fails** (no refresh token, or refresh endpoint returns non-200): removes `'user'` from AsyncStorage and throws `TokenExpiredError` → triggers "Session Expired" dialog + redirect to login.
   - If refresh **succeeds**: retries the original request with the new token.
3. If the **retry** also returns 401: **returns the response** (does NOT throw `TokenExpiredError`). This handles backends that return 401 for business errors (e.g. wrong OTP on `requestTransferUpdate`). The caller is responsible for reading the body and showing an appropriate inline error.

**Critical:** Do not revert step 3 to `throw new TokenExpiredError()`. Before this fix, a wrong OTP caused logout because the backend returns 401 for invalid OTP — `authenticatedFetch` treated it as expired auth.

**`handleAuthError(error)`** — call in every `catch` block that uses `authenticatedFetch`:
```ts
} catch (error) {
  if (!handleAuthError(error)) {
    // handle non-auth errors here
  }
}
```
Always use `console.log` (not `console.error`) for handled API errors — `console.error` triggers the React Native LogBox red overlay in dev mode.

### Inline error card pattern

Never use `Alert.alert` for API errors inside modals or screens. Always use an inline error card rendered in the component tree. Never use `console.error` for handled API errors — it triggers the React Native LogBox red overlay in dev mode; use `console.log` instead.

**Files using this pattern:** `app/incoming-request.tsx`, `components/TransferDetailModal.tsx`, `components/PickupDetailView.tsx` (start-ride OTP errors and completion OTP errors).

**State:**
```tsx
const [errorMessage, setErrorMessage] = useState<string | null>(null);
```

Reset it at the start of each action (`setErrorMessage(null)`) and when the modal/screen is dismissed.

**Render** (between scroll content and footer):
```tsx
{errorMessage && (
  <View style={styles.errorCard}>
    <View style={styles.errorIconWrap}>
      <Ionicons name="alert-circle" size={22} color="#C62828" />
    </View>
    <Text style={styles.errorCardText}>{errorMessage}</Text>
    <TouchableOpacity onPress={() => setErrorMessage(null)} style={styles.errorDismiss}>
      <Ionicons name="close" size={18} color="#C62828" />
    </TouchableOpacity>
  </View>
)}
```

**Styles:**
```ts
errorCard: {
  flexDirection: 'row',
  alignItems: 'center',
  backgroundColor: '#FFEBEE',
  borderLeftWidth: 4,
  borderLeftColor: '#C62828',
  marginHorizontal: 16,
  marginBottom: 12,
  borderRadius: 10,
  padding: 14,
  gap: 10,
},
errorIconWrap: { flexShrink: 0 },
errorCardText: { flex: 1, fontSize: 14, color: '#B71C1C', lineHeight: 20 },
errorDismiss: { flexShrink: 0, padding: 2 },
```

### Android permissions / build

`app.json` declares the location permissions the background task needs (`ACCESS_BACKGROUND_LOCATION`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_LOCATION`). The Android package is `com.amit96pal.transferfrontenddriverapp`. EAS is configured to emit an APK under the `preview` profile (`eas.json`); see `BUILD_ANDROID.md` for the full APK workflow.

## Force Update

Forces users on outdated app versions to update before they can use the app. The check runs silently on launch and is never blocking if the backend is unreachable.

### Files

| File | Purpose |
|---|---|
| `services/app-config-service.ts` | `fetchAppConfig(appId)` — calls backend, returns `AppConfig \| null`; `isVersionOutdated(installed, minimum)` — semver comparison |
| `components/force-update-modal.tsx` | Non-dismissable `Modal` with "Update Now" → Play Store; `onRequestClose` is intentionally empty; uses `Colors` + `Shadows` from `constants/Theme.ts` |
| `app/_layout.tsx` | Runs version check in a dedicated `useEffect` on mount; renders `<ForceUpdateModal visible={forceUpdate} />` inside the root `View` |
| `constants/Config.ts` | `APP_STORE_CONFIG` — `ANDROID_PACKAGE`, `PLAY_STORE_URL`, `APP_STORE_URL` |

### DTO

```ts
// services/app-config-service.ts
interface AppConfig {
  minVersion: string;   // e.g. "1.2.0"
  forceUpdate: boolean; // false = skip check entirely
}
```

Maps 1:1 to backend `AppConfigResponse` (`minVersion`, `forceUpdate`).

### Flow

1. `_layout.tsx` reads `appId` from `Constants.expoConfig?.android?.package` (or `ios.bundleIdentifier`)
2. Calls `GET /v1/app-config?appId=<appId>` via `getBaseUrl()` from `constants/Config.ts`
3. 404 → `null` returned → no block (unregistered app is never blocked)
4. Non-200 → exception → caught silently → no block
5. `config.forceUpdate === false` → skip
6. `isVersionOutdated(installed, config.minVersion)` → if true → `setForceUpdate(true)` → modal appears

### Backend admin API (manage versions without redeployment)

```http
POST /v1/admin/app-config
X-Admin-Key: <ADMIN_RECONCILE_KEY>
Content-Type: application/json

{ "appId": "com.amit96pal.transferfrontenddriverapp", "minVersion": "1.2.0", "forceUpdate": true }
```

Stored in `app_version_config` table (MySQL). To force update: bump `minVersion` above the current `app.json` version.

### Android package ID

`com.amit96pal.transferfrontenddriverapp` (defined in `app.json` `android.package` and `APP_STORE_CONFIG.ANDROID_PACKAGE`)

## SDK Upgrade History

### SDK 57 → SDK 58 (November 2025)

**Command used:**
```powershell
npx expo install expo@^58
npx expo install --fix -- --legacy-peer-deps   # --legacy-peer-deps required due to datetimepicker ↔ react-native-windows optional peer conflict
```

**Key package versions after upgrade:**

| Package | Before | After |
|---|---|---|
| `expo` | ~57.x | ^58 |
| `react-native` | 0.86.3 | 0.88.1 |
| `react` / `react-dom` | 19.2.3 | 19.3.0 |
| `react-native-gesture-handler` | ~2.32 | ~3.3.0 |
| `react-native-reanimated` | 4.5.1 | 4.7.1 |
| `react-native-screens` | ~4.26 | ~4.30.1 |
| `react-native-safe-area-context` | ~5.7 | ~5.11.1 |

**Breaking changes fixed during upgrade:**

| Change | Affected files | Fix |
|---|---|---|
| `Colors.textPrimary` key doesn't exist | `index.tsx`, `available-transfers.tsx`, `completed-transfers.tsx`, `TransferDetailModal.tsx` | Renamed to `Colors.text` (Theme.ts uses `text`, not `textPrimary`) |
| `StyleSheet.absoluteFillObject` removed | `incoming-request.tsx`, `TransferDetailModal.tsx`, `TransferImageUpload.tsx` | Replaced with `StyleSheet.absoluteFill` |
| `"truck-outline"` removed from Ionicons v7 | `incoming-request.tsx` | Replaced with `"car-outline"` |
| `global` not in TypeScript scope | `app/_layout.tsx` | Replaced with `globalThis` |

---

## Expo Go vs Development Build

**This app uses `@notifee/react-native`, `RideLauncherModule`, and other custom native modules. Expo Go cannot run these — a Development Build is required for full functionality.**

### Running in Expo Go (UI testing only)

The app boots in Expo Go with notifications stubbed to no-ops. The guard in `services/notifee/index.ts` detects the Expo Go runtime and routes to stub implementations.

**Important:** `Constants.executionEnvironment` and `Constants.appOwnership` changed values in SDK 58 and can no longer be used for Expo Go detection. The correct check is:

```ts
import { NativeModules } from 'react-native';

const isExpoGo =
  Platform.OS === 'web' ||
  NativeModules['NotifeeApiModule'] == null;
```

This directly checks whether Notifee's native bridge is registered — works regardless of SDK version. **Do not revert to `Constants`-based detection.**

### Building a Development Build (for notification testing)

```powershell
npm run android    # expo run:android — compiles all native modules locally
```

Use this whenever testing full-screen notifications, ringtone, ride launcher, or anything that touches native code.

---

## Dashboard (`app/(tabs)/index.tsx`)

### Layout

The entire content area is a single `ScrollView` with a `RefreshControl` — both Pending Requests and Assigned Transfer sections scroll together as one page. This ensures the Assigned Transfer cards are always reachable by scrolling down regardless of how many Pending Request cards are shown above.

```tsx
<ScrollView
  style={styles.content}
  contentContainerStyle={styles.contentContainer}
  showsVerticalScrollIndicator={false}
  refreshControl={
    <RefreshControl refreshing={loading} onRefresh={handleRefresh} colors={[Colors.primary]} />
  }
>
```

The assigned transfers `FlatList` has `scrollEnabled={false}` and delegates scroll to the parent `ScrollView`. Pull-to-refresh is on the `ScrollView` via `refreshControl`, not on the `FlatList`.

### Assigned Transfer card display

- **1 card**: full-width vertical card (default `rideCard` style, `scrollEnabled={false}`)
- **2+ cards**: horizontal `FlatList` (`horizontal={true}`, `scrollEnabled={true}`), each card uses `rideCardHorizontal` style (fixed `width: 300`, `marginRight: 14`)

```tsx
<FlatList
  data={pickups}
  renderItem={renderPickupItem}
  horizontal={pickups.length > 1}
  showsHorizontalScrollIndicator={false}
  contentContainerStyle={pickups.length > 1 ? styles.horizontalListContainer : styles.listContainer}
  scrollEnabled={pickups.length > 1}
  ...
/>
```

`renderPickupItem` reads `pickups.length` from the closure scope to conditionally apply `rideCardHorizontal`:

```tsx
style={[styles.rideCard, pickups.length > 1 && styles.rideCardHorizontal]}
```

### Assigned Transfer card styling

Cards use a navy left accent to distinguish them from the cream background (`#FFFDF5`):

```ts
rideCard: {
  borderWidth: 1,
  borderColor: '#D0D5F0',    // soft blue-grey border (visible contrast)
  borderLeftWidth: 4,
  borderLeftColor: Colors.primary,  // #1A237E navy accent bar
  ...Shadows.medium,
},
```

The original `rgba(212, 175, 55, 0.1)` border was near-invisible at 10% opacity — do not revert.

---

### EAS account & APK build

APK builds are triggered via a helper script:

```powershell
python C:\Guru\Notes\others\daily_usefull_commands\script\build_android_rename.py `
    -n "vehicle-app-android" `
    -d "C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend-driver-app" `
    -b master
```

**Current EAS account:** `manjil2toes-team` (team under `manjil2toe@gmail.com`)
**Current EAS project ID:** `17fa86c4-b3e2-40ec-ac51-aedc275dd991`

**Known EAS accounts (rotate when quota runs out):**

| Account username | Email | Status |
|---|---|---|
| `amit96pal` | — | Quota exhausted |
| `manjil2toe` | `manjil2toe@gmail.com` | Quota exhausted |
| `transfereaze` | `transfereaze@gmail.com` | Quota exhausted |
| `manjil2toes-team` | `manjil2toe@gmail.com` (team) | Current |
| — | `amit.pal.ext@gmail.com` | Available (not yet used) |

**Switching EAS accounts (when quota runs out again):**

1. Log out and log in to the new account:
   ```powershell
   eas logout
   eas login
   eas whoami   # verify
   ```
2. Remove the old `projectId` and `owner` from `app.json` (`extra.eas.projectId` and `owner` fields).
3. Create a new project under the new account:
   ```powershell
   eas init --account <new-username> --non-interactive
   ```
   EAS will write the new `projectId` and `owner` back into `app.json` automatically.
