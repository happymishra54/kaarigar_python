(() => {
    const button = document.getElementById("detect-location");
    const cityInput = document.getElementById("city");
    const stateInput = document.getElementById("state");
    const status = document.getElementById("location-status");

    if (!button || !cityInput || !stateInput || !status) {
        return;
    }

    let lookupInProgress = false;
    let fieldsEditedDuringLookup = false;

    function setStatus(message) {
        status.textContent = message;
    }

    function finishLookup() {
        lookupInProgress = false;
        button.disabled = false;
        button.removeAttribute("aria-busy");
    }

    function getCity(address) {
        return address.city
            || address.town
            || address.village
            || address.municipality
            || address.hamlet
            || address.suburb
            || "";
    }

    async function reverseGeocode(position) {
        const endpoint = new URL(button.dataset.reverseGeocodeUrl, window.location.origin);
        endpoint.search = new URLSearchParams({
            format: "jsonv2",
            lat: String(position.coords.latitude),
            lon: String(position.coords.longitude),
            zoom: "10",
            addressdetails: "1",
        }).toString();

        const controller = new AbortController();
        const timeout = window.setTimeout(() => controller.abort(), 10000);

        try {
            const response = await fetch(endpoint, {
                headers: { Accept: "application/json" },
                referrerPolicy: "origin",
                signal: controller.signal,
            });

            if (!response.ok) {
                throw new Error(`Location lookup failed with status ${response.status}.`);
            }

            const result = await response.json();
            const address = result.address || {};
            const city = getCity(address);
            const state = address.state || address.state_district || address.region || "";

            if (!city && !state) {
                throw new Error("No city or state was found for this location.");
            }

            if (fieldsEditedDuringLookup) {
                setStatus("Your manual location edits were kept.");
                return;
            }

            if (city) {
                cityInput.value = city;
            }
            if (state) {
                stateInput.value = state;
            }

            if (city && state) {
                setStatus(`Location set to ${city}, ${state}. You can edit either field.`);
            } else {
                setStatus("Location partly found. Please complete the missing city or state.");
            }
        } finally {
            window.clearTimeout(timeout);
        }
    }

    function reportLocationError(error) {
        if (error.code === 1) {
            setStatus("Location access was denied. Enter your city and state or try again.");
        } else if (error.code === 2) {
            setStatus("Your location is unavailable. Enter your city and state or try again.");
        } else if (error.code === 3 || error.name === "AbortError") {
            setStatus("Location lookup timed out. Enter your city and state or try again.");
        } else {
            setStatus("Could not detect your city. Enter it manually or try again.");
        }
    }

    function detectLocation() {
        if (lookupInProgress) {
            return;
        }

        if (!navigator.geolocation) {
            setStatus("Location detection is unavailable in this browser. Enter your city and state.");
            return;
        }

        lookupInProgress = true;
        fieldsEditedDuringLookup = false;
        button.disabled = true;
        button.setAttribute("aria-busy", "true");
        setStatus("Waiting for browser location permission…");

        navigator.geolocation.getCurrentPosition(
            async (position) => {
                setStatus("Finding your city and state…");
                try {
                    await reverseGeocode(position);
                } catch (error) {
                    reportLocationError(error);
                } finally {
                    finishLookup();
                }
            },
            (error) => {
                reportLocationError(error);
                finishLookup();
            },
            {
                enableHighAccuracy: false,
                maximumAge: 300000,
                timeout: 10000,
            }
        );
    }

    cityInput.addEventListener("input", () => {
        fieldsEditedDuringLookup = lookupInProgress;
    });
    stateInput.addEventListener("input", () => {
        fieldsEditedDuringLookup = lookupInProgress;
    });
    button.addEventListener("click", detectLocation);
})();
