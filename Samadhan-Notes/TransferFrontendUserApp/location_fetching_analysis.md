# Analysis of New Transfer Request Page Location Fetching

This document analyzes how the "New Transfer Request" page (implemented in `components\new-request-tile.tsx`) handles location auto-fetching and subsequent data processing.

### 1. Auto-fetching Locations
When a user starts typing in the **Source** or **Destination** location fields, the following process is triggered:

*   **`onChangeText` Trigger:** As the user types, the `fetchSuggestions` function is called.
*   **Query Construction:** The application builds a "full address" query by combining the current input with other available fields like House No, Landmark, and Pincode to improve search accuracy.
*   **API Calls:**
    *   For **Source**: It calls `GET /location/source/search?query=...`
    *   For **Destination**: It calls `GET /location/search?query=...`
*   **Suggestions:** The results from these APIs are displayed in a dropdown for the user to select.

### 2. Processing Location Info
Once a location is selected or additional address details are filled, the application performs several actions:

*   **`fetchLatLong` Execution:** A `useEffect` hook monitors changes to location fields (`sourceLocation`, `sourceHouseNo`, etc.). When valid info is present, it calls `fetchLatLong(address, type)`.
*   **Coordinate Retrieval:** This function calls `GET /location/latlong?address=...` to fetch the **Latitude**, **Longitude**, and sometimes the **Pincode** for the selected address.
*   **Auto-calculating Costs:** A separate `useEffect` monitors the retrieved coordinates (`sourceLat`, `sourceLong`, `destinationLat`, `destinationLong`). When all coordinates are available along with vehicle details, it automatically calls `calculateRideCost()`.
*   **Cost API:** It calls `GET /pay/rideCostCalculation` using the coordinates and vehicle type to determine the `amount`, `gstCost`, `loadingUnloading`, and `packagingCost`, which are then updated in the `formData` state.
*   **Final Submission:** When the user submits the request via `createRideRequest`, all this information (including coordinates and calculated costs) is sent to the backend via `POST /transfer/requestRideTransfer`.

### Summary
The system uses a multi-stage process where typing triggers suggestions, selecting a suggestion triggers coordinate fetching, and coordinates trigger automatic cost calculation, ensuring a seamless user experience.
