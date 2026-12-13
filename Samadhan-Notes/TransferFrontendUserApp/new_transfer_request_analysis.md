### New Transfer Request Page Analysis

**File:** `components/new-request-tile.tsx`

This component handles the creation of new transfer requests (Car, Bike, or Package) and includes complex logic for location searching, coordinate retrieval, and automatic cost calculation.

#### 1. Form Data Management
The component uses a `FormData` interface and a `formData` state object to track:
*   **Vehicle Info:** Type, model, name, CC (for cars/bikes), weight, description, and dimensions (for packages).
*   **Location Info:** Source and destination details including location string, house number, landmark, pincode, latitude, and longitude.
*   **Schedule:** Pickup date and time slot.
*   **Cost Details:** Total amount, GST, base cost, loading/unloading, and packaging costs.

#### 2. Location Fetching & Suggestions
*   **Trigger:** When the user types in the `Source Location` or `Destination Location` `TextInput` (`onChangeText`), the `fetchSuggestions(text, type)` function is called.
*   **Query Construction:** `fetchSuggestions` builds a `fullQuery` by combining the user's input with other filled fields like `House No`, `Landmark`, and `Pincode` to provide more accurate results.
*   **API Call:** 
    *   Source: `GET /location/source/search?query={fullQuery}`
    *   Destination: `GET /location/search?query={fullQuery}`
*   **Suggestions Display:** Results are shown in a dropdown list. Selecting a suggestion updates the `formData` and clears the suggestions.

#### 3. Coordinate Retrieval (Lat/Long)
*   **Automatic Trigger:** A `useEffect` hook monitors changes to location-related fields (`Location`, `House No`, `Landmark`, `Pincode`). When both `Location` and `House No` are present, it triggers `fetchLatLong`.
*   **Debouncing/Prevention:** A `useRef` (`lastSourceTrigger`, `lastDestinationTrigger`) is used to prevent redundant API calls for the same address.
*   **API Call:** `GET /location/latlong?address={fullAddress}`
*   **Processing:** The API returns `latitude`, `longitude`, and sometimes a `pincode`. These are automatically updated in the `formData`.

#### 4. Automatic Cost Calculation
*   **Trigger:** A `useEffect` hook monitors all variables required for calculation (Vehicle Type/Model, Coordinates, Schedule, Package details).
*   **Condition:** Calculation proceeds only when all required data (especially lat/long for both source and destination) is available.
*   **API Call:** `GET /pay/rideCostCalculation` with all relevant parameters.
*   **Result:** The component updates the `amount`, `gstCost`, `rideWithoutTaxCalculation`, `loadingUnloading`, and `packagingCost` fields in the `formData` automatically.

#### 5. Request Submission
*   **Function:** `createRideRequest`
*   **Process:** Validates the form, constructs a long query string with all gathered data, and sends a `POST` request to `/transfer/requestRideTransfer`.
*   **Post-Submission:** Resets the form and alerts the user on success/failure.

#### Key APIs Summary
| Action | Endpoint | Method |
| :--- | :--- | :--- |
| Source Suggestion | `/location/source/search` | GET |
| Destination Suggestion | `/location/search` | GET |
| Lat/Long Retrieval | `/location/latlong` | GET |
| Cost Calculation | `/pay/rideCostCalculation` | GET |
| Transfer Creation | `/transfer/requestRideTransfer` | POST |