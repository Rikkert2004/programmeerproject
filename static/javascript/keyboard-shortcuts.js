(() => {
    "use strict";

    const actions = [];
    let settings = { enabled: false, actions: [], overrides: {} };

    const settingsReady = fetch("/api/keyboard-shortcuts")
        .then(async response => {
            if (!response.ok) throw new Error("Could not load keyboard shortcut settings");
            settings = await response.json();
        })
        .catch(error => {
            console.error(error);
            settings = { enabled: false, actions: [], overrides: {} };
        });

    function register({ feature, action }) {
        actions.push({ feature, action });
    }

    function effectiveKey(feature) {
        if (Object.prototype.hasOwnProperty.call(settings.overrides, feature)) {
            return settings.overrides[feature];
        }
        const definition = settings.actions.find(item => item.feature === feature);
        return definition ? definition.default_key : null;
    }

    function isEditableTarget(target) {
        return target instanceof Element && (
            target.matches("input, textarea, select") ||
            target.isContentEditable ||
            target.closest('[contenteditable="true"]')
        );
    }

    document.addEventListener("keydown", event => {
        if (
            !settings.enabled ||
            event.defaultPrevented ||
            event.repeat ||
            event.ctrlKey ||
            event.metaKey ||
            event.altKey ||
            isEditableTarget(event.target)
        ) return;

        const key = event.key.toLowerCase();
        const shortcut = actions.find(item => effectiveKey(item.feature) === key);
        if (!shortcut) return;

        event.preventDefault();
        shortcut.action(event);
    });

    window.AppHotkeys = { register, ready: settingsReady };
})();
