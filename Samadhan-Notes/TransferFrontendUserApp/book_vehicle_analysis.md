### Book Vehicle Page Analysis

The "Book Vehicle" functionality is implemented in the `BookVehicleTile` component (`components\book-vehicle-tile.tsx`). It allows users to book a complete vehicle for transferring items like furniture, appliances, etc.

#### Key Features
1.  **Vehicle Selection**: Provides a list of 15 vehicle types (from "2 Wheeler" to "19ft Truck") with their capacities and estimated costs.
2.  **Location Search**: Integrates with a location search hook (`use-location-search`) for source and destination addresses.
3.  **Automatic Cost Calculation**: Calculates trip costs dynamically based on source and destination coordinates and the selected vehicle type.
4.  **Scheduling**: Allows users to select a pickup date and one of the predefined time slots.
5.  **Form Validation**: Ensures all required fields (source/destination details, vehicle, date, and time) are filled before submission.

#### Technical Details
-   **Data Model**: Uses a `FormData` interface to manage the state of the booking form.
-   **API Integrations**:
    -   `GET /location/latlong`: Fetches coordinates and pincode for a given address.
    -   `GET /pay/bookVehicleCostList`: Retrieves a list of costs for different vehicles based on the route.
    -   `POST /transfer/requestRideTransfer`: Creates the booking request on the server.
-   **State Management**: Uses React hooks (`useState`, `useEffect`, `useRef`, `useCallback`) for handling form state, loading indicators, and triggering side effects (like fetching costs when locations change).
-   **UI/UX**: 
    -   Implements a modal-based form that opens when the tile is clicked.
    -   Supports Dark/Light modes using `useColorScheme`.
    -   Horizontal scroll for vehicle selection cards.
    -   Responsive design using `react-native` components.

#### Observations
-   The component uses a `lastSourceTrigger` and `lastDestinationTrigger` ref to prevent redundant API calls for coordinates.
-   Service types are explicitly marked as `BOOKVEHICLE` when interacting with the backend.
-   The user contact is currently hardcoded as `0000000000` in the `createRideRequest` function.
-   Error handling includes alerts for failed API calls or missing user sessions.
