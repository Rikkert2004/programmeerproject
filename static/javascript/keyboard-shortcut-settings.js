(() => {
    "use strict";

    const page = document.getElementById("keyboard-shortcut-settings");
    if (!page) return;

    const rows = Array.from(page.querySelectorAll("tbody tr[data-feature]"));
    const enabledToggle = document.getElementById("keyboard-shortcuts-enabled");
    const restoreButton = document.getElementById("restore-shortcut-defaults");
    const saveButton = document.getElementById("save-shortcut-settings");
    const status = document.getElementById("shortcut-settings-status");

    let overrides = {};
    rows.forEach(row => {
        if (row.dataset.hasOverride === "true") {
            overrides[row.dataset.feature] = row.dataset.overrideKey || null;
        }
    });

    let activeCapture = null;

    function getEffectiveKey(row) {
        if (Object.prototype.hasOwnProperty.call(overrides, row.dataset.feature)) {
            return overrides[row.dataset.feature];
        }
        return row.dataset.defaultKey;
    }

    function renderRow(row) {
        const button = row.querySelector(".shortcut-capture");
        const key = getEffectiveKey(row);
        button.textContent = key || "-";
        button.setAttribute("aria-label", `Sneltoets voor ${row.dataset.label}: ${key || "uitgeschakeld"}. Klik om te wijzigen.`);
    }

    function setBinding(feature, key) {
        const row = rows.find(item => item.dataset.feature === feature);
        if (!row) return;

        // Selecting the default removes the override; null explicitly disables it.
        if (key !== null && key === row.dataset.defaultKey) {
            delete overrides[feature];
        } else {
            overrides[feature] = key;
        }

        renderRow(row);
    }

    function finishCapture(key) {
        if (!activeCapture) return;
        const feature = activeCapture.feature;
        activeCapture = null;
        setBinding(feature, key);
        status.textContent = key
            ? `Sneltoets ingesteld op “${key}”. Vergeet niet op Opslaan te klikken.`
            : "Sneltoets uitgeschakeld. Vergeet niet op Opslaan te klikken.";
    }

    rows.forEach(row => {
        renderRow(row);

        row.querySelector(".shortcut-capture").addEventListener("click", event => {
            if (activeCapture) finishCapture(null);
            activeCapture = {
                feature: row.dataset.feature,
                button: event.currentTarget
            };
            event.currentTarget.textContent = "Druk een toets…";
            event.currentTarget.focus();
            status.textContent = `Druk één letter of cijfer voor “${row.dataset.label}”.`;
        });

        row.querySelector(".shortcut-disable").addEventListener("click", () => {
            setBinding(row.dataset.feature, null);
            status.textContent = "Sneltoets uitgeschakeld. Vergeet niet op Opslaan te klikken.";
        });
    });

    // Clicking away while listening disables the selected shortcut.
    document.addEventListener("pointerdown", event => {
        if (activeCapture && !activeCapture.button.contains(event.target)) {
            finishCapture(null);
        }
    }, true);

    // Any non-alphanumeric key disables the shortcut. Tab still moves focus normally.
    document.addEventListener("keydown", event => {
        if (!activeCapture) return;

        const isAlphanumeric = event.key.length === 1 && /^[\p{L}\p{N}]$/u.test(event.key);
        const key = isAlphanumeric ? event.key.toLowerCase() : null;

        if (event.key !== "Tab") event.preventDefault();
        event.stopPropagation();
        finishCapture(key);
    }, true);

    window.addEventListener("blur", () => {
        if (activeCapture) finishCapture(null);
    });

    // Restore action bindings only; the master toggle is intentionally preserved.
    restoreButton.addEventListener("click", () => {
        if (activeCapture) finishCapture(null);
        overrides = {};
        rows.forEach(renderRow);
        status.textContent = "Standaardsneltoetsen hersteld. De aan/uit-instelling is niet gewijzigd; klik op Opslaan om te bewaren.";
    });

    saveButton.addEventListener("click", async () => {
        if (activeCapture) finishCapture(null);

        saveButton.disabled = true;
        status.textContent = "Opslaan…";

        try {
            const response = await fetch(page.dataset.saveUrl, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    enabled: enabledToggle.checked,
                    overrides
                })
            });

            const result = await response.json().catch(() => ({}));
            if (!response.ok) {
                throw new Error(result.error || "Instellingen konden niet worden opgeslagen.");
            }

            overrides = result.overrides || {};
            rows.forEach(renderRow);
            status.textContent = "Instellingen opgeslagen.";
        } catch (error) {
            status.textContent = error.message;
        } finally {
            saveButton.disabled = false;
        }
    });
})();
