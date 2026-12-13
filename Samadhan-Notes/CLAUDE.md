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

Expo SDK 54 / React Native 0.81 app with `newArchEnabled` and the React Compiler experiment turned on. Routing is file-based via **expo-router**.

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
| vehicle + `agentInvolved=false` | Start OTP (`flag=0`) + image upload → Start Ride | Completion OTP (`flag=1`) + image upload → Complete |
| vehicle + `agentInvolved=true` | Image upload only (no start OTP) → Start Ride | Completion OTP (`flag=1`) + image upload → Complete |
| agent/driver + `READYFORPICKUP` | — | Pickup OTP (`flag=0`) + image upload → Complete |

**Start OTP** (`VEHICLEASSIGNED`, `flag=0`):
- Only rendered when `!pickup.agentInvolved`
- Implemented via `startOtpVerified` + `handleVerifyStartOtp` in `PickupDetailView.tsx`
- The "Start Transfer" / "Slide to Start Ride" button requires **both** `startOtpVerified === true` **and** at least one uploaded image
- When `agentInvolved=true` the agent verifies the start OTP on their own screen; the vehicle skips it entirely

**Completion OTP** (`ONGOING`, `flag=1`):
- Always required for the vehicle regardless of `agentInvolved`
- Charges 5% completion fee
- Button stays disabled until at least one END image is uploaded

The `startOtpVerified` state resets on every component mount — the vehicle must verify fresh each time the detail view is opened. Do not persist it across sessions.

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

### Backend configuration

All HTTP calls go through `getBaseUrl()` in `constants/Config.ts`. The committed value points at the Railway production host; the commented-out `HOST`/`PORT` block is the local-dev pattern (uncomment and swap `getBaseUrl` to switch). Endpoints called by the app:

- `POST /v1/role-login?UserName=&password=` — login
- `GET /transfer/rideTransferByVehicle/{id}` / `GET /transfer/rideTransferByDriver/{id}` — list
- `GET /transfer/otpvalidate?transferId=&otp=&flag=&userType=User` — OTP verification; `flag=0` = start OTP (agent/driver pickup, also used by vehicle when `agentInvolved=false`); `flag=1` = completion OTP (vehicle, charges 5% completion fee)
- `PUT /transfer/requestTransferUpdate?transferId=&rideStatusflag=0&vehicleId=&userType=User` — start transfer (charges 2.5% start fee)
- `PATCH /vehicle/update-roleLocation/{id}?lat=&lng=&userType=` — periodic location ping
- `POST /api/transfers/{id}/media` — image upload (FormData: file, mediaType, mediaUploadBy, rideStage)
- `GET /api/transfers/{id}/media?mediaUploadBy=&rideStage=` — fetch uploaded photos filtered by uploader and stage

### Location tracking

`components/LocationTracker.tsx` does three things in parallel, all keyed off the `'user'` blob in AsyncStorage:

1. An immediate `getCurrentPositionAsync` on mount.
2. A `setInterval` (default 10s, from `getLocationFetchInterval()`) for foreground updates.
3. `Location.startLocationUpdatesAsync` driving the `background-location-task` defined via `TaskManager.defineTask` at module load.

The background task is registered at import time, so the file must be imported once before background updates can fire — currently that happens via the `(tabs)` layout. Login refuses to proceed unless foreground location permission **and** location services are both available; preserve that gate when touching the login flow.

### Android permissions / build

`app.json` declares the location permissions the background task needs (`ACCESS_BACKGROUND_LOCATION`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_LOCATION`). The Android package is `com.amit96pal.transferfrontenddriverapp`. EAS is configured to emit an APK under the `preview` profile (`eas.json`); see `BUILD_ANDROID.md` for the full APK workflow.
