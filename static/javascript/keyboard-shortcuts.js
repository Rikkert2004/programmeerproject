(() => {
    "use strict";

    ////////////////////////////////////////////////////////////
    // HOTKEY REGISTRY: Add shortcuts through AppHotkeys.register() below.
    ////////////////////////////////////////////////////////////

    const shortcuts = [];
    const modifierNames = new Set(["mod", "ctrl", "meta", "alt", "shift"]);

    function registerShortcut({ keys, description, action, allowInEditable = false }) {
        const normalizedKeys = keys.map(key => key.toLowerCase());
        const mainKeys = normalizedKeys.filter(key => !modifierNames.has(key));

        if (mainKeys.length !== 1) {
            throw new Error("A shortcut must have exactly one non-modifier key.");
        }

        shortcuts.push({
            keys: normalizedKeys,
            description,
            action,
            allowInEditable
        });
    }

    function isEditableTarget(target) {
        return target instanceof Element &&
            (target.matches("input, textarea, select") ||
             target.isContentEditable ||
             target.closest('[contenteditable="true"]'));
    }

    function matchesShortcut(event, keys) {
        const mainKey = keys.find(key => !modifierNames.has(key));
        const usesMod = keys.includes("mod");

        return event.key.toLowerCase() === mainKey &&
            (usesMod
                ? event.ctrlKey || event.metaKey
                : event.ctrlKey === keys.includes("ctrl")) &&
            (usesMod || event.metaKey === keys.includes("meta")) &&
            event.altKey === keys.includes("alt") &&
            event.shiftKey === keys.includes("shift");
    }

    document.addEventListener("keydown", event => {
        if (event.defaultPrevented || event.repeat) return;

        const shortcut = shortcuts.find(item =>
            matchesShortcut(event, item.keys) &&
            (!isEditableTarget(event.target) || item.allowInEditable)
        );

        if (!shortcut) return;

        event.preventDefault();
        shortcut.action(event);
    });

    // Public registration method for future shortcuts.
    window.AppHotkeys = { register: registerShortcut };

    ////////////////////////////////////////////////////////////
    // REGISTER SHORTCUTS BELOW
    //
    // window.AppHotkeys.register({
    //     keys: ["mod", "shift", "<key>"],
    //     description: "<what the shortcut does>",
    //     action: () => { /* call the feature's existing action */ }
    // });
    ////////////////////////////////////////////////////////////
})();
