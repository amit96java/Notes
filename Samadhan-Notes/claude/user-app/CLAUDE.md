# transfer-frontend

React Native / Expo app (TypeScript) — user-facing client for the Samadhan vehicle-transfer platform.

## Tech stack

- **Framework**: Expo SDK 57 (file-based routing via `expo-router`)
- **Language**: TypeScript (`.ts` / `.tsx`)
- **Navigation**: `app/` directory with `(tabs)/` group
- **Styling**: `StyleSheet.create` inline styles; fixed dark-glass brand palette (`constants/dashboard-theme.ts`)
- **Icons**: `@expo/vector-icons` (Ionicons, MaterialIcons)
- **Notifications**: `services/NotificationService.ts` (Firebase / FCM via `google-services.json`)
- **HTTP**: `utils/auth.ts` → `fetchWithAuth` (handles auth headers)

## Backend

- **Base URL**: `https://samadhan-production.up.railway.app`
- **Version prefix**: `/v1`
- Full base: `https://samadhan-production.up.railway.app/v1` (built by `getBaseUrl()` in `constants/config.ts`)
- Key endpoint: `GET /transfer/rideTransferbyUser/:userId?status=<STATUS>&page=&size=`
- Single ride endpoint: `GET /transfer/rideTransfer/:id` — used for refresh in request details; called via `services/ride-detail-service.ts`
- Delete endpoint: `DELETE /transfer/requestTransferDelete/:requestId`
- App config endpoint: `GET /v1/app-config?appId=<packageName>` — returns `{ minVersion, forceUpdate }` (public, no auth)
- Admin upsert endpoint: `POST /v1/admin/app-config` with `X-Admin-Key` header — updates min version per appId in DB
- **Backend Java source** (for API param reference): `C:\Guru\Aprojects\ACombineProject\vehicle-transfer\samadhan`

## Transfer / Request status

Defined in `constants/status.ts` as the `RequestStatus` enum. The backend sends both numeric and string forms; `getStatusFromApi()` in `utils/request-mapper.ts` normalises both.

| Enum value | Code | Numeric | Backend string(s) | UI label |
|---|---|---|---|---|
| `RequestStatus.PENDING` | 0 | `"PENDING"` | "PENDING" |
| `RequestStatus.ACCEPTED` | 1 | `"ACCEPTED"` | "ACCEPTED" |
| `RequestStatus.DECLINED` | 2 | `"Declined"`, `"DECLINED"` | "Declined" |
| `RequestStatus.READY_FOR_PICKUP` | 3 | `"ReadyFForPickUp"`, `"READYFORPICKUP"` | "Ready for Pickup" |
| `RequestStatus.HANDOVER` | 4 | `"HANDOVER"` | "Handover" |
| `RequestStatus.VEHICLE_ASSIGNED` | 5 | `"VEHICLEASSIGNED"`, `"VEHICLE_ASSIGNED"` | "Vehicle Assigned" |
| `RequestStatus.ONGOING` | 6 | `"Transferring"`, `"ONGOING"` | "Transferring" |
| `RequestStatus.COMPLETED` | 7 | `"COMPLETED"` | "COMPLETED" |
| `RequestStatus.CANCELLED` | 8 | `"CANCELLED"` | "CANCELLED" |

API filter buckets (`RideTransferStatus` in `services/ride-transfer-service.ts`): `"OTHER"` | `"COMPLETED"` | `"PENDING"`.

## Service types

Three booking flows, each has its own tile component:

| Service | Component | Tile title |
|---|---|---|
| Send Parcel | `components/new-request-tile.tsx` | "Send Parcel" |
| Book Truck | `components/book-vehicle-tile.tsx` | "Book Truck" |
| Home Shifting | `components/house-shifting-tile.tsx` | "Home Shifting" |

## Key source files

| File | Purpose |
|---|---|
| `constants/status.ts` | `RequestStatus` enum + display labels |
| `constants/config.ts` | API base URL, polling intervals, log flags |
| `constants/dashboard-theme.ts` | Fixed dark-glass brand palette |
| `constants/tc-content.ts` | Shared Terms & Conditions text (`TC_CONTENT`) — used by login and side menu |
| `constants/vehicles.ts` | `Vehicle` interface + `VEHICLES` array with dimensions — single source of truth for all 3 booking tiles |
| `utils/request-mapper.ts` | `mapApiRequestToRequest` + `getStatusFromApi` |
| `utils/ride-transfer-dto.ts` | `RideTransferDTO` and related interfaces |
| `utils/cost-calculation-dto.ts` | `RideCostResponseDTO`, `VehicleCostDTO` — cost API shapes |
| `utils/create-request-dto.ts` | DTOs for all three create-request API calls |
| `utils/auth.ts` | `fetchWithAuth` — authenticated HTTP wrapper |
| `utils/contact-resolver.ts` | `resolveContact(request)` — status-driven contact lookup |
| `services/ride-transfer-service.ts` | `fetchRideTransfers` — paginated request list |
| `services/ride-detail-service.ts` | `fetchRideDetail(rideId)` — single ride fetch for request-details refresh |
| `services/app-config-service.ts` | `fetchAppConfig(appId)` + `isVersionOutdated()` — force update version check |
| `components/force-update-modal.tsx` | Non-dismissable full-screen modal shown when app version is below minimum |
| `services/available-rides-service.ts` | Available ride listing |
| `components/login.tsx` | Login screen — OTP-based auth with T&C, 4-box OTP, resend countdown |
| `components/dashboard.tsx` | Root dashboard; vendor-search polling loop |
| `components/profile-modal.tsx` | Full-screen profile modal (contact number display) |
| `components/side-menu.tsx` | Hamburger slide-in menu |
| `components/request-details.tsx` | Full request detail view + `Request` interface |
| `components/request-tile.tsx` | Live shipments list tile |
| `components/pending-requests-view.tsx` | Pending requests screen |
| `components/completed-requests-view.tsx` | Completed requests screen |
| `components/available-rides-view.tsx` | Available rides screen |
| `components/vendor-search-pill.tsx` | Floating pill shown while searching for vendor |
| `components/pickup-schedule-section.tsx` | Shared Pickup Schedule section — used by all three booking tiles |
| `components/new-request-tile.tsx` | Send Parcel booking form |
| `components/book-vehicle-tile.tsx` | Book Truck booking form |
| `components/house-shifting-tile.tsx` | Home Shifting booking form |

## Login OTP flow

File: `components/login.tsx`

### Flow
1. User reads and accepts **Terms & Conditions** via checkbox (must accept before sending OTP)
2. User enters mobile number → taps **"Send OTP"** → `POST /v1/send-otp`
3. 4-box OTP input appears → user enters 4-digit code → taps **"Verify & Login"** → `POST /v1/user-otp-verify` with `{ contact, otp: number }`
4. On success → user is authenticated and navigated to dashboard

### Key state
| State | Type | Purpose |
|---|---|---|
| `mobileNumber` | `string` | Phone number input |
| `otpSent` | `boolean` | Controls whether OTP section is visible |
| `otpValues` | `string[]` (len 4) | One entry per OTP box |
| `tcAccepted` | `boolean` | T&C checkbox state |
| `tcError` | `boolean` | Shows red hint if user taps Send OTP without accepting T&C |
| `showTcModal` | `boolean` | Shows the T&C bottom-sheet modal |
| `resendCountdown` | `number` | Countdown seconds (30s) after OTP sent; resend link disabled while > 0 |
| `errorMessage` | `string \| null` | Inline error card for API failures |
| `showOtp` | `boolean` | Toggles OTP digit visibility (`secureTextEntry={!showOtp}`); default `false` (hidden) |

### Key behaviours
- **T&C checkbox** shown only before OTP is sent (`!otpSent`). Tapping "Send OTP" without accepting sets `tcError = true` and blocks the call.
- **T&C modal**: bottom-sheet overlay with scrollable text from `TC_CONTENT` (`constants/tc-content.ts`) and an "Accept & Close" button that sets `tcAccepted = true`.
- **4-box OTP**: each box is `flex:1, height:60`, accent border when filled. Auto-advances focus on digit entry. Backspace on empty box moves focus back. Paste distributes digits across boxes.
- **OTP show/hide**: eye icon (`eye-outline` / `eye-off-outline`) sits in the OTP label row (right-aligned). Toggles `showOtp`. All 4 boxes use `secureTextEntry={!showOtp}`. Reset to `false` in `handleChangeMobileNumber`.
- **Resend OTP**: shows countdown timer while `resendCountdown > 0`. Becomes a tappable link at 0, restarting the 30s timer on tap.
- **Change mobile number**: resets `otpSent`, `otpValues`, `tcAccepted`, `tcError`, `errorMessage`, `resendCountdown`, `showOtp`.
- **Keyboard type**: `keyboardType="default"` on mobile number field (full keyboard with letters + numbers). OTP boxes use `keyboardType="number-pad"`.
- **Error handling**: uses inline error card (`errorMessage` state) — never `Alert.alert` or `console.error`.

### OTP label row styles
```ts
otpLabelRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 },
otpLabel: { fontSize: 13, fontWeight: '500' },
otpEyeButton: { padding: 4 },
```

### Constants
```ts
const RESEND_COUNTDOWN_SECONDS = 30;
// TC text imported from constants/tc-content.ts as TC_CONTENT
```

### Refs
`otpRef0`..`otpRef3` — one per OTP box for programmatic focus management.

## Side menu

File: `components/side-menu.tsx`

Slide-in hamburger menu (75% screen width, slides from left).

**Header shows**: avatar icon + username (mobile number). **User ID is NOT shown** — removed intentionally.

**Menu items** (in order):
- Profile → opens `ProfileModal`
- Completed Transfer Request
- Pending Transfer Request
- Available Rides
- Terms & Conditions → opens view-only bottom-sheet modal (TC text from `TC_CONTENT`)
- Help & Support → opens modal with email + phone contact rows
- *(divider)*
- Logout (red)

**Terms & Conditions modal**: bottom-sheet (`animationType="slide"`), scrollable `TC_CONTENT` text, "Close" button only (no Accept). Background `DashboardTheme.backgroundAlt`.

**Help & Support modal**: two tappable rows — email (`manjil2toe@gmail.com`) and phone (`7233925077`). Each row has an accent icon circle, label/value text, chevron. `Linking.openURL('mailto:...')` / `Linking.openURL('tel:...')` on press.

**Constants**:
```ts
const SUPPORT_EMAIL = 'manjil2toe@gmail.com';
const SUPPORT_PHONE = '7233925077';
```

## Terms & Conditions content

File: `constants/tc-content.ts`

Single-responsibility file exporting `TC_CONTENT` — the shared T&C text string used by both `login.tsx` and `side-menu.tsx`. Never inline T&C text in components; always import from here.

## Profile modal

File: `components/profile-modal.tsx`

Full-screen `Modal` (animationType="slide", transparent=false). Opened from the side menu Profile item.

**Sections**:
- Header: back arrow + "My Profile" title
- Avatar: 100px circle with person icon, username below
- Info card: phone icon in `accentSoft` circle, "Contact Number" label + `userData.username` value
- Placeholder card: "More profile details coming soon"

**Props**: `visible: boolean`, `onClose: () => void`, `userData: { username: string; userId?: number }`

## Request details — Refresh

File: `components/request-details.tsx`

The details screen supports two refresh gestures:
- **Header refresh button**: top-right corner; shows `ActivityIndicator` while loading.
- **Pull-to-refresh**: `RefreshControl` on the `ScrollView`; standard OS pull-down gesture.

Both trigger the same `handleRefresh()` which calls `fetchRideDetail(request.id)` (`services/ride-detail-service.ts`), maps the response with `mapApiRequestToRequest`, then calls `onRefresh(updated)` to push the fresh `Request` back to the parent (`dashboard.tsx` → `setSelectedRequest`).

**Props**:
```ts
onRefresh?: (updatedRequest: Request) => void
```

**DTO type**: `fromFloor` is `number | null` (backend returns an integer, not a string).

## Request details — View Invoice

File: `components/request-details.tsx`

The **"View Invoice"** button is only rendered when `request.status === RequestStatus.COMPLETED`. It must not appear for any other status (Pending, Accepted, Ongoing, etc.).

## Vehicles data

File: `constants/vehicles.ts` (single-responsibility)

Exports the `Vehicle` interface and the `VEHICLES` array. Both `book-vehicle-tile.tsx` and `house-shifting-tile.tsx` import from here — never define the vehicles list inline in a component.

```ts
export interface Vehicle {
  id: string;
  name: string;
  category: string;
  capacity: string;
  enumValue: string;
  lengthFt: number;
  widthFt: number;
  heightFt: number;
}
```

Dimensions (`lengthFt`, `widthFt`, `heightFt`) are sourced from `VendorPickupVehicleEnum.java` in the backend project. `book-vehicle-tile.tsx` displays them in the vehicle selection card as `{lengthFt} × {widthFt} × {heightFt} ft`.

## Pickup Schedule section

File: `components/pickup-schedule-section.tsx` (shared component)

Encapsulates the Pickup Schedule UI used by all three booking tiles: date picker button, time dropdown, and instant booking toggle. Manages `showTimeDropdown` state internally. `TIME_SLOTS` is defined inside this file.

```ts
interface PickupScheduleSectionProps {
  pickupDate: string;
  pickupTime: string;
  instantBooking: boolean;
  dateError?: string;
  timeError?: string;
  onDatePress: () => void;          // parent manages DateTimePicker visibility
  onTimeSelect: (time: string) => void;
  onInstantBookingChange: (value: boolean) => void;
  children?: React.ReactNode;       // injected between header and date/time row
}
```

**Usage in tiles:**
- `new-request-tile` and `book-vehicle-tile`: no children
- `house-shifting-tile`: passes the Packaging Type picker as `children` (renders between header and date/time row)

**Instant Booking** is always at the bottom of the section (normalized across all three tiles). The parent passes `onInstantBookingChange` which also clears `pickupDate` and `pickupTime` when toggled on.

**Time slots**:
```ts
const TIME_SLOTS = ['09:00 - 12:00', '12:00 - 15:00', '15:00 - 18:00', '18:00 - 21:00'];
```

## Transfer request forms — shared patterns

Applies to all three forms: `new-request-tile.tsx`, `book-vehicle-tile.tsx`, `house-shifting-tile.tsx`.

### KeyboardAvoidingView

All three tile modals wrap their root `<View>` with `<KeyboardAvoidingView>` so inputs are never hidden by the software keyboard:

```tsx
<KeyboardAvoidingView
  behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
  style={{ flex: 1 }}
>
```

### DateTimePicker — minimumDate normalization

Always normalize `minimumDate` and the `selectedDate` initial value to **midnight** to avoid Android comparison failures:

```ts
const [selectedDate, setSelectedDate] = useState(new Date(new Date().setHours(0, 0, 0, 0)));
// ...
minimumDate={new Date(new Date().setHours(0, 0, 0, 0))}
```

`new Date()` includes the current time (e.g. 23:45). On Android the picker represents selected dates as midnight of that day — a full-timestamp comparison can silently block "tomorrow" near end of day.

### DateTimePicker — Android guard

Always check `event.type === 'set'` before reading the `date` value. Without this guard, dismissing or scrolling the picker on Android fires `onChange` with a stale/wrong date.

```ts
onChange={(event, date) => {
  if (event.type === 'set' && date) {
    setSelectedDate(date);
    setFormData(prev => ({ ...prev, pickupDate: formatDate(date) }));
  }
  setShowDatePicker(false);
}}
```

### Receiver contact — "Same as my contact number" checkbox

All three forms have a checkbox below the "Receiver Contact *" label. When ticked:
- `sameAsUserContact` state flips to `true`
- `formData.receiverContact` is set to `userContact` prop
- The TextInput becomes `editable={false}` with `opacity: 0.6`
- Unticking clears the field and re-enables it

The checkbox is only shown when `!!userContact` (prop is non-empty).

**State**: `const [sameAsUserContact, setSameAsUserContact] = useState(false);`  
**Reset**: `setSameAsUserContact(false)` is called in `resetForm()` in all three files.

**Checkbox styles** (in all three StyleSheets — also reused by "Use Current Location"):
```ts
sameContactRow: { flexDirection: 'row', alignItems: 'center', marginBottom: 8, gap: 8 },
contactCheckbox: { width: 20, height: 20, borderRadius: 4, borderWidth: 1.5, borderColor: DashboardTheme.glassBorder, justifyContent: 'center', alignItems: 'center' },
sameContactLabel: { fontSize: 13, fontWeight: '500' },
```
When checked: `backgroundColor: DashboardTheme.accent, borderColor: DashboardTheme.accent` applied inline.  
Checkmark: `<Ionicons name="checkmark" size={12} color={DashboardTheme.accentText} />`

### Source location — "Use Current Location" checkbox

All three forms have a checkbox below the "Source Location *" section title. Only shown when `!!userLocation`.

**Behaviour**:
- **Checking** → triggers `Location.reverseGeocodeAsync` → spinner inside checkbox while loading → fills `sourceLocation`, sets `sourceLat`/`sourceLong`/`sourcePincode`, locks TextInput (`editable={false}`, `opacity: 0.6`), expands source section
- **Unchecking** → clears `sourceLocation`, `sourceLat`, `sourceLong`, `sourcePincode`; re-enables TextInput
- **Geocode error** → inline red text below checkbox; checkbox stays unchecked; never `Alert.alert`

**States added to all three forms**:
```ts
const [useCurrentLocation, setUseCurrentLocation] = useState(false);
const [currentLocationError, setCurrentLocationError] = useState<string | null>(null);
```

**Handler** (same pattern in all three) — includes street-level details:
```ts
const handleCurrentLocationToggle = async (checked: boolean) => {
  if (!checked) {
    setUseCurrentLocation(false);
    setCurrentLocationError(null);
    setFormData(prev => ({ ...prev, sourceLocation: '', sourceLat: undefined, sourceLong: undefined, sourcePincode: '' }));
    return;
  }
  setCurrentLocationError(null);
  setFetchingCurrentLocation(true);
  try {
    const results = await Location.reverseGeocodeAsync({ latitude: userLocation!.latitude, longitude: userLocation!.longitude });
    if (results && results.length > 0) {
      const loc = results[0];
      const street = [loc.streetNumber, loc.street || loc.name].filter(Boolean).join(' ');
      const area = loc.district || loc.subregion || '';
      const city = loc.city || '';
      const state = loc.region || '';
      const locationText = [street, area, city, state].filter(Boolean).join(', ');
      setUseCurrentLocation(true);
      setFormData(prev => ({
        ...prev,
        sourceLocation: locationText,
        sourceLat: userLocation!.latitude,
        sourceLong: userLocation!.longitude,
        sourcePincode: loc.postalCode || '',
      }));
      setSourceExpanded(true);
    } else {
      setCurrentLocationError('Could not determine address for current location.');
    }
  } catch {
    setCurrentLocationError('Could not fetch current location. Try again.');
  } finally {
    setFetchingCurrentLocation(false);
  }
};
```

**Reset**: `setUseCurrentLocation(false)` and `setCurrentLocationError(null)` called in `resetForm()` in all three files.

**Reuses** `sameContactRow`, `contactCheckbox`, `sameContactLabel` styles. Spinner shown inside checkbox while `fetchingCurrentLocation`.

### Validation — auto-expand collapsed sections

When the user taps "Continue to book" and source or destination fields are empty:
- Field-level red error text appears under each missing field
- If any **source** field has an error → `setSourceExpanded(true)` is called
- If any **destination** field has an error → `setDestinationExpanded(true)` is called
- No `Alert.alert` is used for form validation — the inline field errors are sufficient

`book-vehicle-tile.tsx` sets expanded state inline per-field inside `validatePage1`.  
`new-request-tile.tsx` and `house-shifting-tile.tsx` compute `hasSourceError` / `hasDestinationError` after `setErrors()` and expand accordingly.

### Price Breakup modal

**Background**: `backgroundColor: DashboardTheme.backgroundAlt` (`#131420`) — **not** `DashboardTheme.glass`.

**Fields shown** (all sourced from the cost calculation API response):

| Row label | Field | Shown when |
|---|---|---|
| Ride Cost | `rideWithoutTaxCalculation` | Always |
| GST | `gstCost` | > 0 |
| Packaging | `packagingCost` | > 0 |
| Loading/Unloading | `loadingUnloading` | > 0 |
| Helper Charge | `helperCharge` | > 0 (Book Truck only) |
| Labor Cost | `laborCost` | > 0 |
| Floor Charge | `floorCharge` | > 0 |
| Pickup Cost | `pickupCost` | > 0 |
| Non-Running Charge | `nonRunningCharge` | > 0 |
| **Total Cost** | `amount` | Always (bold, accent colour) |
| Total Distance | `distanceInKm` | > 0 (footnote below total) |

`distanceInKm` is always a footnote — never hidden.

### API error handling in forms — inline error card

All three tile forms (`new-request-tile`, `book-vehicle-tile`, `house-shifting-tile`) use the inline error card pattern for `createRideRequest` failures. No `Alert.alert`. No `console.error`.

**State**: `const [errorMessage, setErrorMessage] = useState<string | null>(null);`  
**Reset**: `setErrorMessage(null)` at start of `createRideRequest` and in `resetForm()`.  
**Render**: between `</ScrollView>` and the sticky footer `<View>`.

### Parcel Type label (Send Parcel form only)

In `new-request-tile.tsx`, the vehicle selection section is labelled **"Parcel Type"** (not "Vehicle Type"). The three options remain Car, Bike, Package.

### Home Shifting — Packaging Type display (peek)

The 3 packaging type cards (`BASIC_MOVE`, `STANDARD_HOME`, `HEAVY_MOVE`) are rendered in a horizontal `ScrollView`. Width is set so ~2.4 cards fit on screen, making the third card peek into view as a scroll hint:

```ts
const SCREEN_WIDTH = Dimensions.get('window').width; // module-level constant
// In StyleSheet:
packagingTag: { width: (SCREEN_WIDTH - 56) / 2.4, ... }
```

The `-56` accounts for container horizontal padding (16px form + 12px section = 28px each side). `showsHorizontalScrollIndicator={false}` is intentional — the peek is the cue.

### Home Shifting — Packaging Type default

In `house-shifting-tile.tsx`, `packagingType` defaults to `'BASIC_MOVE'` in both the initial `formData` state and in `resetForm()`. Never reset to `''`.

### Home Shifting — Floor charge

The floor UI uses two UI-only `formData` fields: `floorRequired: boolean` and `floor: number`. When sending to the API, both are collapsed into the single backend param `fromFloor: number`:

```ts
fromFloor: formData.floorRequired ? (formData.floor || 0) : 0
```

This applies to both:
- `calculateCosts` — `fromFloor` is added to the cost-calculation query params
- `createRideRequest` — `fromFloor` is included in the POST payload

`formData.floorRequired` and `formData.floor` are in the `useEffect` dependency array so cost recalculates when either changes.

**DTO**: `CreateHomeShiftingRequestDTO` in `utils/create-request-dto.ts` has `fromFloor: number` (not `floorRequired` or `floor`).

## Cost calculation DTOs

File: `utils/cost-calculation-dto.ts`

### `RideCostResponseDTO` (used by `new-request-tile` via `fetchRideCostCalculation`)
All fields present including `pickupCost`, `nonRunningCharge`, `helperCharge`, `laborCost`, `floorCharge`, `distanceInKm`.

### `VehicleCostDTO` (used by `book-vehicle-tile` and `house-shifting-tile` via `fetchBookVehicleCostList`)
```ts
export interface VehicleCostDTO {
  vehicle: string;
  rideCost: number;
  gst: number;
  loadingUnloading: number;
  packaging: number;
  totalCost: number;
  helperCharge: number;
  laborCost: number;
  floorCharge: number;
  distanceInKm: number;
  pickupCost?: number;
  nonRunningCharge?: number;
}
```

## API response DTO — `GET /transfer/rideTransferbyUser/:userId`

Defined in `utils/ride-transfer-dto.ts`.

**Paginated wrapper** (`RideTransferPagedResponseDTO`):
```
{ rides: RideTransferDTO[], totalElements, totalPages, page, size }
```

**Key fields on each ride (`RideTransferDTO`)**:

| Field | Type | Notes |
|---|---|---|
| `transferStatus` | `string` | e.g. `"PENDING"`, `"Transferring"` — normalised by `getStatusFromApi()` |
| `otp` | `number` | Pickup OTP (READY_FOR_PICKUP) |
| `startOtp` | `number` | Start OTP (VEHICLE_ASSIGNED) |
| `closureotp` | `number` | Closure OTP (ONGOING) |
| `transferVendor` | `VendorDTO \| null` | Has `vendorContactNumber`, `vendorName` |
| `vehicleId` | `VehicleDTO \| null` | Has `vehicleContactNumber`, `vehicleNumber`, `currentLocation` |
| `vehicleLastLocation` | `string \| null` | Final recorded location of vehicle when transfer completed |
| `driver` | `DriverDTO \| null` | Has `driverContactNumber`, `driverName` |
| `parcelDetails` | `ParcelDetailsDTO \| null` | Weight, dimensions, car/bike number |

Query params: `?status=PENDING\|COMPLETED\|OTHER&page=0&size=10`

Note: DTO field is `closureotp` (lowercase); mapped to `closureOtp` in `Request` interface.

## Contact number display rules

Centralised in `utils/contact-resolver.ts` → `resolveContact(request)` returns `ContactInfo | null`.

| Transfer Status | Contact shown | Source field |
|---|---|---|
| `PENDING` | None | — |
| `ACCEPTED` | Vendor contact | `transferVendor.vendorContactNumber` |
| `DECLINED` | None | — |
| `READY_FOR_PICKUP` | Pickup agent contact | `driver.driverContactNumber` |
| `HANDOVER` | Vendor contact | `transferVendor.vendorContactNumber` |
| `VEHICLE_ASSIGNED` | Vehicle contact | `vehicle.vehicleContactNumber` |
| `ONGOING` | Vehicle contact | `vehicle.vehicleContactNumber` |
| `COMPLETED` | Vehicle contact | `vehicle.vehicleContactNumber` |
| `CANCELLED` | None | — |

**Where it renders:**
- `components/request-tile.tsx` — card row with call button (status-driven, replaces old `getDriverInfo`)
- `components/request-details.tsx` — "Contact Number" row in the info section; Pickup OTP also shown for `READY_FOR_PICKUP`

## OTP display rules

OTPs are shown in both `components/request-details.tsx` (details screen) and `components/request-tile.tsx` (Recent Shipments card). Never shown for `COMPLETED` status.

| OTP | Label | Status condition | Colour | Source field |
|---|---|---|---|---|
| Pickup OTP | "Pickup OTP" | `READY_FOR_PICKUP` | Blue `#2563EB` | `request.otp` |
| Start OTP | "Start OTP" | `VEHICLE_ASSIGNED` | Green `#10b981` | `request.startOtp` |
| Closure OTP | "Closure OTP" | `ONGOING` | Green `#10b981` | `request.closureOtp` |

Each OTP uses a distinct field: `otp` → Pickup, `startOtp` → Start, `closureOtp` → Closure. Mapped from API fields `otp`, `startOtp`, `closureotp` respectively.

**Guard**: Each OTP row only renders when the value is non-null and non-zero (`!!request.otp` etc.).

**On the card (`request-tile.tsx`)**: rendered as a compact `otpRow` after the current-location row and before the meta row. Background tinted to match the OTP colour.

**On the details screen (`request-details.tsx`)**: rendered inside a coloured box in the trip info section (same colour tint). `request-details.tsx` also shows current location alongside Start OTP for `BOOKVEHICLE` / `HOMESHIFTING` service types at `VEHICLE_ASSIGNED` status.

## Vehicle location display rules

| Status | Label | Field | Colour | Shown in |
|---|---|---|---|---|
| `ONGOING` | "Current Location" | `vehicle.currentLocation` \| `currentLocation` | Red `#ef4444` | Tile (blinking dot) + Details (red box) |
| `COMPLETED` | "Vehicle Last Location" | `vehicleLastLocation` | Green `#10b981` | Tile (location pin) + Details (green box) |

**Source fields:**
- `currentLocation` — live location from `vehicleId.currentLocation` in API response; mapped via `item.vehicleId?.currentLocation || item.currentLocation`
- `vehicleLastLocation` — final location at transfer completion; mapped directly from `item.vehicleLastLocation`

**Null handling:** both fields are optional — nothing is rendered if the field is null/empty. Never show an empty location box.

**Where it renders:**
- `components/request-tile.tsx` — inline row below source/destination on the card
- `components/request-details.tsx` — coloured box in the trip info section

## Create request — isMovable (Car / Bike)

Field: `isMovable: boolean` — maps to the **"Is vehicle in working condition?"** toggle in `components/new-request-tile.tsx`.

- Default: `true` (toggle ON = vehicle is in working condition / movable)
- Toggle OFF → `false` (vehicle is not in working condition)
- Applies only to `parcelType: 'Car'` and `parcelType: 'Bike'`; not sent for Package

**Where it is passed:**

| API | Endpoint | Condition |
|---|---|---|
| Cost calculation | `GET /pay/rideCostCalculation` | Car & Bike — added to `params.isMovable` |
| Create request | `POST /transfer/requestRideTransfer` | Car & Bike — included in query params payload |

**Cost recalculation trigger:** `formData.isMovable` is in the `useEffect` dependency array in `new-request-tile.tsx`, so toggling the switch immediately re-fetches the cost estimate.

**DTO:** `isMovable: boolean` is declared on both `CreateCarTransferRequestDTO` and `CreateBikeTransferRequestDTO` in `utils/create-request-dto.ts`.

## Dashboard — pull-to-refresh

File: `components/dashboard.tsx`

The main dashboard `ScrollView` supports pull-to-refresh via `RefreshControl`. Pulling down triggers the same `refreshTrigger` increment used by the manual refresh button.

```tsx
const [isRefreshing, setIsRefreshing] = useState(false);

const handlePullRefresh = () => {
  setIsRefreshing(true);
  setRefreshTrigger(prev => prev + 1);
  setTimeout(() => setIsRefreshing(false), 1000);
};

<ScrollView
  refreshControl={
    <RefreshControl
      refreshing={isRefreshing}
      onRefresh={handlePullRefresh}
      tintColor={DashboardTheme.accent}
      colors={[DashboardTheme.accent]}
    />
  }
>
```

The 1s timeout is intentional — `RequestTile` has no refresh-complete callback, so the spinner dismisses after a safe delay.

## Vehicle distance filtering

Files: `components/book-vehicle-tile.tsx`, `components/house-shifting-tile.tsx`

Some vehicles are not suitable for long-distance trips. Both tiles apply a distance-based filter via a module-level helper:

```ts
const isVehicleAllowedForDistance = (enumValue: string, distKm: number): boolean => {
  if (distKm > 150 && (enumValue === 'TWO_WHEELER' || enumValue === 'SCOOTER')) return false;
  if (distKm > 100 && enumValue === 'E_LOADER') return false;
  return true;
};
```

**Distance source**: derived from `vehicleCosts` state (populated by `fetchBookVehicleCostList` before vehicle selection), falling back to `formData.distanceInKm`:
```ts
const firstCost = Object.values(vehicleCosts)[0] as VehicleCostDTO | undefined;
const tripDistKm = firstCost?.distanceInKm ?? parseFloat(formData.distanceInKm || '0');
```

**Auto-deselect**: a `useEffect` on `vehicleCosts` clears `formData.vendorPickupVehicle` if the currently selected vehicle becomes disallowed by the new distance.

| Threshold | Vehicles hidden |
|---|---|
| distance > 150 km | `TWO_WHEELER`, `SCOOTER` |
| distance > 100 km | `E_LOADER` |

## Polling behaviour

- **Vendor search**: polls every `VENDOR_SEARCH_POLL_INTERVAL` (10 s) for up to `VENDOR_SEARCH_TIMEOUT_MINUTES` (15 min) after a new request is created.
- **Dashboard refresh**: manual refresh button + `refreshTrigger` counter propagated to `RequestTile`.
- **Main list**: polls every `REFRESH_INTERVAL` (60 s).
- **Request Details auto-refresh**: polls every `REQUEST_DETAILS_AUTO_REFRESH_INTERVAL` (30 s) while the details page is open, but **only for active statuses** (`ACCEPTED`, `READY_FOR_PICKUP`, `HANDOVER`, `VEHICLE_ASSIGNED`, `ONGOING`). Terminal and pre-vendor statuses (`PENDING`, `COMPLETED`, `CANCELLED`, `DECLINED`) are skipped. Uses a `useRef` guard to prevent overlapping calls with manual refresh. Silent — no spinner shown.

## Logging

Controlled by `API_CONFIG.LOG_LEVEL` (`debug | info | warn | error | none`). Additional flags: `printRequestApiLog`, `printResponseApiStatus`, `printResponseApiBody`. Logger lives in `utils/logger.ts`.

## Inline Error Card Pattern

**Rule**: Never use `Alert.alert` for API errors inside modals or screens. Never use `console.error` for handled API errors — it triggers the React Native LogBox red overlay in dev mode. Always use an inline error card.

**Why not `Alert.alert`**: Blocks the full UI; two messages can appear simultaneously (alert + LogBox toast).  
**Why not `console.error`**: React Native dev mode renders it as a red full-screen LogBox overlay.

### 1. State
```ts
const [errorMessage, setErrorMessage] = useState<string | null>(null);
```

### 2. Reset on each action & on dismiss
```ts
// Clear before each API call
setErrorMessage(null);

// Clear when modal closes (tab screens stay mounted — reset all state)
useEffect(() => {
  if (!visible) {
    setErrorMessage(null);
  }
}, [visible]);
```

### 3. Set on error
```ts
if (!response.ok) {
  const errorText = await response.text();
  console.log('Action Failed:', errorText); // console.log only — never console.error
  const lower = errorText.toLowerCase();
  const message =
    lower.includes('wallet') || lower.includes('balance') || lower.includes('insufficient')
      ? 'Cannot accept this ride due to low wallet balance. Please recharge your wallet and try again.'
      : 'Failed to accept transfer. Please try again.';
  setErrorMessage(message);
}
```

### 4. Render (between scroll content and footer)
```tsx
{errorMessage && (
  <View style={styles.errorCard}>
    <Ionicons name="alert-circle" size={22} color="#C62828" />
    <Text style={styles.errorCardText}>{errorMessage}</Text>
    <TouchableOpacity onPress={() => setErrorMessage(null)}>
      <Ionicons name="close" size={18} color="#C62828" />
    </TouchableOpacity>
  </View>
)}
```

### 5. Styles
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
errorCardText: {
  flex: 1,
  fontSize: 14,
  color: '#B71C1C',
  lineHeight: 20,
},
```

## DashboardTheme tokens

```ts
background: '#0b0c10'
backgroundAlt: '#131420'       // use for modal/card backgrounds — NOT glass
glass: 'rgba(255,255,255,0.06)' // nearly transparent — do NOT use for modal backgrounds
accentSoft: 'rgba(228,255,62,0.08)'
accent: '#E4FF3E'
accentText: '#0b0c10'          // text on accent backgrounds
glassBorder: 'rgba(255,255,255,0.14)'
textMuted: '#9CA3AF'
text: '#F5F5F7'
```

**Known pitfall**: `DashboardTheme.glass` is nearly transparent. Any modal or card that needs a solid background must use `DashboardTheme.backgroundAlt`, not `DashboardTheme.glass`.

**Accent text**: When using `DashboardTheme.accent` (#E4FF3E yellow) as a background, always use `DashboardTheme.accentText` (#0b0c10 dark) for text — never white. White on yellow is hard to read.

## StyleSheet rules

- Never define the same style key twice in one `StyleSheet.create({})` call — TypeScript raises `TS1117` and Expo Go crashes with a blue error screen.
- Always check for duplicate keys before adding new ones to an existing StyleSheet.
- Remove unused style keys when their corresponding JSX is deleted.

## Force Update

Forces users on outdated app versions to update before they can use the app. The check runs silently on launch and is never blocking if the backend is unreachable.

### Files

| File | Purpose |
|---|---|
| `services/app-config-service.ts` | `fetchAppConfig(appId)` — calls backend, returns `AppConfig \| null`; `isVersionOutdated(installed, minimum)` — semver comparison |
| `components/force-update-modal.tsx` | Non-dismissable `Modal` with "Update Now" → Play Store; `onRequestClose` is intentionally empty |
| `app/_layout.tsx` | Runs version check on mount via `useEffect`; renders `<ForceUpdateModal visible={forceUpdate} />` |
| `constants/config.ts` | `APP_STORE_CONFIG` — `ANDROID_PACKAGE`, `PLAY_STORE_URL`, `APP_STORE_URL` |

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
2. Calls `GET /v1/app-config?appId=<appId>` — public endpoint, no auth
3. 404 → `null` returned → no block (unregistered app is never blocked)
4. Non-200 → exception → caught silently → no block
5. `config.forceUpdate === false` → skip
6. `isVersionOutdated(installed, config.minVersion)` → if true → `setForceUpdate(true)` → modal appears

### Backend admin API (manage versions without redeployment)

```http
POST /v1/admin/app-config
X-Admin-Key: <ADMIN_RECONCILE_KEY>
Content-Type: application/json

{ "appId": "com.transfereaze.user", "minVersion": "1.2.0", "forceUpdate": true }
```

Stored in `app_version_config` table (MySQL). To force update: bump `minVersion` above the current `app.json` version. To disable check for this app only: set `forceUpdate: false`.

### Android package ID

`com.transfereaze.user` (defined in `app.json` `android.package` and `APP_STORE_CONFIG.ANDROID_PACKAGE`)

## Ride Rating

Users can rate a completed ride from two entry points:
1. **Auto-prompt** (dashboard) — fires when a push notification or poll detects `RIDE_COMPLETED`
2. **Completed Transfer Request screen** (hamburger → Completed Transfer Request → tap a ride → details)

### Components

| File | Purpose |
|---|---|
| `components/rating-modal.tsx` | Reusable rating UI — 5-star selector, optional comment, Skip / Submit |
| `components/request-details.tsx` | Hosts "Your Rating" section + `handleSubmitRating` |
| `components/dashboard.tsx` | Auto-prompt on ride completion via `ratingPromptRequest` state |

### API

```
POST /transfer/rateRide?transferId=<id>&rating=<1-5>[&comment=<text>]
```
No request body — all params in the query string. Base URL is `getBaseUrl()` with `/v1` stripped.

### Rating section in RequestDetails (COMPLETED rides only)

- `localRating` / `localRatingComment` mirror `request.rating` / `request.ratingComment` via local state so the UI updates immediately after submit without waiting for a refresh.
- A `useEffect` on `request.rating` / `request.ratingComment` keeps them in sync when the parent refreshes the request.
- If `localRating == null` → shows **"Rate this Ride"** button (reuses `vendorButton` style).
- If `localRating != null` → shows read-only filled stars + comment (if any).
- `handleSubmitRating` closes the modal in `finally` (always closes, same pattern as `dashboard.tsx`). Sets local state only on `response.ok`.

### Guard — no double-prompt

`dashboard.tsx` checks `mapped.rating == null` before setting `ratingPromptRequest`. If the user already rated from the details screen, the popup is suppressed on subsequent polls/notifications for that ride.

## First-Order Discount (30% off)

New users get a 30% discount on their first booking across all three service types.

### How it works

The backend returns discount fields in both the cost-quote API and the create-request API response:

| Field | Type | Meaning |
|---|---|---|
| `firstOrderDiscountApplied` | `boolean` | Whether the 30% discount applies to this user |
| `firstOrderDiscountAmount` | `number` | Rupee amount saved |
| `finalEstimatedCost` | `number` | Cost after discount |

These fields are present in:
- `RideCostResponseDTO` (`utils/cost-calculation-dto.ts`) — used by `new-request-tile`
- `VehicleCostDTO` (`utils/cost-calculation-dto.ts`) — used by `book-vehicle-tile` and `house-shifting-tile`

### Frontend `discountPreview` state

All three booking tiles hold a `discountPreview` state:
```ts
const [discountPreview, setDiscountPreview] = useState<{ amount: number; finalCost: number } | null>(null);
```

It is set whenever cost data is received (vehicle selection, auto-refresh after cost fetch, fallback vehicle selection) and cleared in `resetForm()`.

### Where it renders

| Location | What is shown |
|---|---|
| Sticky footer (below amount) | "First Time Discount (30%) − ₹X" + "You Pay ₹Y" in green `#6ee7b7` |
| Price Breakup modal (after Total Cost row) | Same two rows in green; "You Pay" uses bold breakup style |

**Guard**: `discountPreview && !loadingCost` in the footer; `discountPreview` alone in the modal.

### Post-booking toast

After a successful `createRideRequest` call, all three tiles check `data.firstOrderDiscountApplied` from the API response and show a celebratory toast: "🎉 First Time User Discount Applied! — You saved ₹X"

### Styles added (all three tiles)

`discountInlineRow`, `discountInlineLabel`, `discountInlineValue`, `youPayRow`, `youPayLabel`, `youPayValue` — green `#6ee7b7` tint, 12–13px, weight 600–700.
