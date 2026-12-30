/////////////////////////////////////////////
/* DOM REFERENCES AND CALENDAR SETTINGS */
/////////////////////////////////////////////

// Cache form and popup elements used by activity interactions.
const ActivityForm = document.getElementById('activity-form');
const titleInput = document.getElementById('activity-title');
const organiserInput = document.getElementById('activity-organiser');
const activitySubmitButton = document.getElementById('activity-submit');
const deleteBtn = document.getElementById('delete-btn');
const popupOverlay = document.getElementById('activity-popup-overlay');

// Cache form and popup elements used by promo interactions.
const promoPopupOverlay = document.getElementById('promo-popup-overlay');
const promoForm = document.getElementById('promo-form');
const promoActivityInput = document.getElementById('promo-activity');
const promoTypeInput = document.getElementById('promo-type');
const promoPopupError = document.getElementById('promo-popup-error');
const promoSubmitButton = document.getElementById('promo-submit');
const promoDeleteButton = document.getElementById('promo-delete');

// Read the calendar's date range and layout settings from its data attributes.
const viewport = document.getElementById('calendar-viewport');
const calendarEl = document.getElementById("calendar");
const storageKey = 'calendar-scrollTop';
const start = calendarEl.dataset.start;
const end = calendarEl.dataset.end;
const weeks = Number(calendarEl.dataset.weeks);

/////////////////////////////////////////////
/* LOAD KEYBOARD SHORTCUTS */
/////////////////////////////////////////////

window.AppHotkeys?.register({
  feature: "toggle_promo_mode",
  action: () => document.getElementById("promo-mode-toggle")?.click()
});

window.AppHotkeys?.register({
  feature: "generate_promos",
  action: () => document.getElementById("generate-promos-form")?.requestSubmit()
});

/////////////////////////////////////////////
/* SHARED ACTIVITY POPUP FUNCTIONS */
/////////////////////////////////////////////

/** Opens the event popup and populates it with the provided details.
  * If an eventId is provided, it shows the delete button for editing mode. */
function openActivityPopup(start, end, eventId = null, title = '', organiserId = null) {
  popupOverlay.style.display = 'flex';
  ActivityForm.dataset.start = start;
  ActivityForm.dataset.end = end || '';
  ActivityForm.dataset.eventId = eventId || '';
  activitySubmitButton.textContent = eventId
    ? 'Opslaan'
    : 'Activiteit toevoegen';
  titleInput.value = title;
  organiserInput.value = organiserId || '';

  // Show the delete control only when an existing activity is being edited.
  if (eventId) {
    deleteBtn.style.display = 'inline-block';
  } else {
    deleteBtn.style.display = 'none';
  }

  titleInput.focus();
}

/** Hides any popup overlay. */
function closePopups() {
  popupOverlay.style.display = 'none';
  promoPopupOverlay.style.display = 'none';
}

/** Sends a DELETE request to remove the currently opened event. */
function deleteActivity() {
  const eventId = ActivityForm.dataset.eventId;
  if (!eventId) return;

  // Ask the server to delete the activity, then update the calendar on success.
  fetch('/api/events/' + eventId, {
    method: 'DELETE'
  }).then(res => res.json()).then(data => {
    if (data.status === 'ok') {
      const event = window.calendar.getEventById(eventId);
      if (event) event.remove();
      closePopups();
    } else {
      alert("Error: " + (data.error || "Unknown server error"));
    }
  }).catch(err => {
    alert("Network error: " + err.message);
  });
}

// Close either popup when its overlay is clicked.
popupOverlay.addEventListener('click', closePopups);
promoPopupOverlay.addEventListener('click', closePopups);

// Close any open popup when the Escape key is pressed.
document.addEventListener('keydown', (e) => {
  if (
    e.key === 'Escape' &&
    (popupOverlay.style.display === 'flex' ||
      promoPopupOverlay.style.display === 'flex')
  ) {
    closePopups();
  }
});

/////////////////////////////////////////////
/* CALENDAR INITIALIZATION AND FEATURE HELPERS */
/////////////////////////////////////////////

document.addEventListener("DOMContentLoaded", () => {
  /////////////////////////////////////////////
  /* PROMO MODE AND POPUP HELPERS */
  /////////////////////////////////////////////

  // Read the current promo mode directly from localStorage.
  function isPromoMode() {
    return localStorage.getItem('promoMode') === 'true';
  }

  // Store an error message if promo options cannot be loaded.
  let promoOptionsLoadError = "";

  /** Opens the promo form for a date. When an existing promo is supplied,
    * pre-fills its values and shows the delete button. */
  function openPromoPopup(date, promoEvent = null) {
    const isEditing = promoEvent !== null;

    promoForm.reset();
    promoForm.dataset.date = date;
    promoForm.dataset.promoId = isEditing
      ? promoEvent.extendedProps.promoId
      : "";

    // Restore the linked activity and promo type when editing an existing promo.
    if (isEditing) {
      promoActivityInput.value = promoEvent.extendedProps.activityId;
      promoTypeInput.value = promoEvent.extendedProps.typeId;
    }

    promoDeleteButton.style.display = isEditing ? "inline-block" : "none";
    promoSubmitButton.textContent = isEditing ? "Opslaan" : "Promo toevoegen";
    promoPopupError.textContent = promoOptionsLoadError;
    promoPopupOverlay.style.display = "flex";
    promoActivityInput.focus();
  }

  /////////////////////////////////////////////
  /* ACTIVITY SELECTION HELPERS */
  /////////////////////////////////////////////

  // Keep selected event IDs so they can be submitted to promo generation.
  let selectedEventIds = [];

  /** Updates the visual selection of events based on the selectedEventIds array. */
  function updateSelection() {
    const allEventEls = document.querySelectorAll('[data-activity-id]');

    // Apply or remove the selected style for each rendered calendar event.
    allEventEls.forEach(el => {
      const id = el.getAttribute('data-activity-id');
      if (selectedEventIds.includes(id)) {
        el.classList.add('selected-event');
      } else {
        el.classList.remove('selected-event');
      }
    });
  }

  /** Clears all selected events and updates the calendar visuals. */
  function clearSelection() {
    selectedEventIds = [];
    updateSelection();
  }

  /** Toggles an event's selection state (shift-click behavior). */
  function toggleSelect(eventId) {
    if (selectedEventIds.includes(eventId)) {
      selectedEventIds = selectedEventIds.filter(id => id !== eventId);
    } else {
      selectedEventIds.push(eventId);
    }
    updateSelection();
  }

  /** Selects a single event, clearing any previous selections. */
  function selectSingle(eventId) {
    selectedEventIds = [eventId];
    updateSelection();
  }

  /////////////////////////////////////////////
  /* ACTIVITY AND PROMO SAVE HELPERS */
  /////////////////////////////////////////////

  /** Sends a PUT request to update an event's start and end dates. */
  function saveActivityDates(eventId, startdate, enddate) {
    fetch('/api/events/' + eventId, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        startdate: startdate,
        enddate: enddate
      })
    }).then(res => {
      if (!res.ok) alert("Failed to save event change");
    });
  }

  /** Saves a dragged promo's new date; revert the drag if saving fails. */
  async function savePromoDate(event, revert) {
    const promoId = event.extendedProps.promoId;

    // Save the new date and restore the previous position if the request fails.
    try {
      const response = await fetch(`/api/promos/${promoId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          date: event.startStr,
          activity: event.extendedProps.activityId,
          type: event.extendedProps.typeId
        })
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || "Could not move promo.");
      }
    } catch (error) {
      revert();
      alert(error.message);
    }
  }

  /////////////////////////////////////////////
  /* FULLCALENDAR INTERACTION CALLBACKS */
  /////////////////////////////////////////////

  /** Triggered when clicking an empty date cell on the calendar. */
  function onDateClick(info) {
    clearSelection();

    // Open the promo form or activity form according to the current mode.
    if (isPromoMode()) {
      openPromoPopup(info.dateStr);
    } else {
      openActivityPopup(info.dateStr, null, null, '');
    }
  }

  /** Triggered when selecting a range of dates on the calendar. */
  function onSelect(info) {
    // In promo mode, cancel multi-day selections (disables drag-to-create).
    if (!isPromoMode()) {
      openActivityPopup(info.startStr, info.endStr, null, '');
    }
  }

  /** Triggered when clicking on an existing event. */
  function onEventClick(info) {
    const eventId = info.event.id;

    // Shift-click toggles selection without opening an edit popup.
    if (info.jsEvent.shiftKey) {
      toggleSelect(eventId);
      return;
    }

    const wasSelected = selectedEventIds.includes(eventId);
    selectSingle(eventId);

    // Open the edit popup on a second click of an already selected event.
    if (wasSelected) {
      if (info.event.extendedProps.eventType === "promo") {
        openPromoPopup(info.event.startStr, info.event);
      } else {
        openActivityPopup(
          info.event.startStr,
          info.event.endStr,
          info.event.id,
          info.event.extendedProps.activityTitle,
          info.event.extendedProps.organiser
        );
      }
    }
  }

  /** Triggered when an event element is rendered to the DOM. */
  function onEventDidMount(info) {
    info.el.setAttribute('data-activity-id', info.event.id);
  }

  /** Triggered when an event is dragged and dropped to a new date. */
  function onEventDrop(info) {
    // Save the move according to whether the event is a promo or activity.
    if (info.event.extendedProps.eventType === "promo") {
      savePromoDate(info.event, () => info.revert());
    } else {
      saveActivityDates(info.event.id, info.event.startStr, info.event.endStr);
    }

    // Reapply selection styling after FullCalendar rerenders.
    requestAnimationFrame(() => updateSelection());
  }

  /** Triggered when an event is dropped or the drag is cancelled. */
  function onEventDragStop(info) {
    // Re-apply selection styling in case the drag overwrote the DOM classes.
    requestAnimationFrame(() => updateSelection());
  }

  /** Triggered when an event is resized to a new duration. */
  function onEventResize(info) {
    // Promos must remain one day long, so undo any resize attempt.
    if (info.event.extendedProps.eventType === "promo") {
      info.revert();
      return;
    }

    saveActivityDates(info.event.id, info.event.startStr, info.event.endStr);
  }

  /////////////////////////////////////////////
  /* CALENDAR SCROLL POSITION */
  /////////////////////////////////////////////

  // Track whether the calendar's initial scroll position has been restored.
  let calendarScrollInitialized = false;

  /** Finds the calendar scroller, restores its saved position and records changes. */
  function rememberCalendarScroll() {
      const calendarDiv = document.getElementById("calendar");
      const viewport = document.getElementById("calendar-viewport");

      // Only restore once; loading() can run again after later event reloads.
      if (!viewport || calendarScrollInitialized) return;

      // Set the saved position while the viewport is still hidden.
      const savedPosition = localStorage.getItem("calendarScrollTop");
      viewport.scrollTop = savedPosition ? Number(savedPosition) : 0;

      // Keep saving the wrapper's scroll position as the user scrolls.
      viewport.addEventListener("scroll", () => {
          localStorage.setItem("calendarScrollTop", String(viewport.scrollTop));
      }, { passive: true });

      calendarScrollInitialized = true;

      // Reveal only after scrollTop has been restored.
      calendarDiv.style.visibility = "visible";
      viewport.classList.remove("calendar-loading");
  }

  /////////////////////////////////////////////
  /* CREATE AND RENDER THE CALENDAR */
  /////////////////////////////////////////////

  // Configure FullCalendar with the selected date range and interaction handlers.
  window.calendar = new FullCalendar.Calendar(
    document.getElementById("calendar"),
    {
      initialView: "promoGrid", // custom view with exact date range
      validRange: { start: start, end: end }, // restricts active days
      initialDate: start,
      views: {
        promoGrid: {
          type: "dayGrid",
          duration: { weeks: weeks }, // renders a 5-month continuous grid
        }
      },
      locale: "nl", // set languege for day/month labels
      firstDay: 1, // starts each week on Monday (0 = Sunday)
      dayHeaderFormat: { weekday: "short" }, // days are 2 characters
      monthStartFormat: { month: 'long' }, // months show no number
      dayCellTopInnerClass: (info) =>
        info.text !== info.dayNumberText ? "year-month-label" : "",
      dayHeaderInnerClass: "year-day-header", // set class of month label for custom styling
      events: document.getElementById("calendar").dataset.eventsUrl, // take events from API

      // Wait for FullCalendar to finish loading before restoring the scroll position.
      loading(isLoading) {
        if (!isLoading) {
          // Give the calendar time to update its layout.
          requestAnimationFrame(() => {
            requestAnimationFrame(rememberCalendarScroll);
          });
        }
      },

      // Configure selection, dragging and display of crowded days.
      selectable: true, // enable selecting multiple days
      selectMirror: true, // show a ghost element while selecting
      editable: true, // allow dragging and resizing events
      dayMaxEvents: false, // allow custom limit  before "more" link for multiple events
      dayMaxEventRows: 8, // set custom limit to 8
      height: "auto", // let calendar scale when day cells get longer
      borderless: true, // remove border for custom css border
      dayHeaderDividerClass: "calendar-day-divider", // add class for calendar header
      dayCellTopClass: "day-number-label", //create class for day cell label styling
      aspectRatio: 3.5, // decrease default cell height by increasing ratio

      // Connect calendar interactions to their handlers.
      dateClick: onDateClick,
      select: onSelect,
      eventClick: onEventClick,
      eventDidMount: onEventDidMount,
      eventDrop: onEventDrop,
      eventDragStop: onEventDragStop,
      eventResize: onEventResize
    }
  );

  calendar.render();

  /////////////////////////////////////////////
  /* PROMO MODE AND PROMO EVENT SOURCE */
  /////////////////////////////////////////////

  // Enable date-range selection only in activity mode.
  let promoSource = null;

  /** Switches the calendar between activity mode and promo mode. */
  function updateCalendarMode(promoModeEnabled) {
    clearSelection();
    calendar.setOption("selectable", !promoModeEnabled);

    if (promoModeEnabled) {
      calendar.unselect();

      // Load promos alongside the existing activities only once per mode change.
      if (!promoSource) {
        promoSource = calendar.addEventSource({
          id: "promo-events",
          url: "/api/promos"
        });
      }
    } else if (promoSource) {
      // Remove promos from the calendar, not from the database.
      promoSource.remove();
      promoSource = null;
    }
  }

  // Apply the saved mode when the page loads.
  updateCalendarMode(isPromoMode());

  // Update immediately when the mode changes in this tab.
  const promoToggle = document.getElementById("promo-mode-toggle");
  if (promoToggle) {
    promoToggle.addEventListener("change", (event) => {
      updateCalendarMode(event.target.checked);
    });
  }

  // Also update the calendar if the mode changes in another tab.
  window.addEventListener("storage", (event) => {
    if (event.key === "promoMode") {
      updateCalendarMode(event.newValue === "true");
    }
  });

  /////////////////////////////////////////////
  /* LOAD ORGANISER AND PROMO FORM OPTIONS */
  /////////////////////////////////////////////

  // Fetch organisers and add them to the activity form dropdown.
  fetch('/api/organiser').then(res => res.json()).then(organiser => {
    organiser.forEach(org => {
      const option = document.createElement('option');
      option.value = org.id;
      option.textContent = org.name;
      organiserInput.appendChild(option);
    });
  });

  // Fetch this user's activities and promo types for the promo form dropdowns.
  fetch("/api/promo-options")
    .then(async response => {
      if (!response.ok) throw new Error("Could not load promo options");
      return response.json();
    })
    .then(({ activities, types }) => {
      // Add available activities to the promo form.
      activities.forEach(activity => {
        const option = document.createElement("option");
        option.value = activity.id;
        option.textContent = activity.title;
        promoActivityInput.appendChild(option);
      });

      // Add available promo types to the promo form.
      types.forEach(type => {
        const option = document.createElement("option");
        option.value = type.id;
        option.textContent = `${type.title} (${type.shortcode})`;
        promoTypeInput.appendChild(option);
      });
    })
    .catch(error => {
      console.error(error);
      promoOptionsLoadError = "Kon activiteiten en promotypes niet laden. Herlaad de pagina.";
      promoPopupError.textContent = promoOptionsLoadError;
    });

  /////////////////////////////////////////////
  /* GOOGLE EXPORT AND PROMO GENERATION FORMS */
  /////////////////////////////////////////////

  // Ask for confirmation before exporting to Google Calendar.
  const google_export_form = document.getElementById("google-calendar-export");
  google_export_form?.addEventListener("submit", (submitEvent) => {
    if (!window.confirm("Wil je alle activiteiten in de actieve kalendar exporteren?")) {
      submitEvent.preventDefault();
      return;
    }

    google_export_form.querySelector('button[type="submit"]').disabled = true;
  });

  // Add selected activity IDs to the promo-generation form before submission.
  const form = document.getElementById("generate-promos-form");
  form?.addEventListener("submit", (submitEvent) => {
    // Require at least one selected event before generating promos.
    if (selectedEventIds.length === 0) {
      submitEvent.preventDefault();
      alert("Er moet ten minste 1 activiteit geselecteerd zijn.");
      return;
    }

    // Prevent promo events from being included in activity selection.
    if (selectedEventIds.some(id => !/^\d+$/.test(String(id)))) {
      submitEvent.preventDefault();
      alert("Er mogen geen promomomenten geselecteerd zijn.");
      return;
    }

    // Confirm the generation action before adding IDs to the form.
    if (!window.confirm("Wil je promomomenten genereren voor elke geselecteerde activiteit?")) {
      submitEvent.preventDefault();
      return;
    }

    // Replace stale hidden IDs with the current activity selection.
    form.querySelectorAll('input[name="event_ids"]').forEach(input => input.remove());
    selectedEventIds.forEach(id => {
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = "event_ids";
      input.value = id;
      form.appendChild(input);
    });
  });

  /////////////////////////////////////////////
  /* PROMO FORM SUBMISSION AND DELETION */
  /////////////////////////////////////////////

  // Create a promo or update the selected promo, then refresh the calendar.
  promoForm.addEventListener("submit", async event => {
    event.preventDefault();
    promoSubmitButton.disabled = true;
    promoPopupError.textContent = "";

    const promoId = promoForm.dataset.promoId;
    const isEditing = promoId !== "";

    // Save the promo and refresh the calendar after a successful response.
    try {
      const response = await fetch(
        isEditing ? `/api/promos/${promoId}` : "/api/promos",
        {
          method: isEditing ? "PUT" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            date: promoForm.dataset.date,
            activity: promoActivityInput.value,
            type: promoTypeInput.value
          })
        }
      );

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || "Promo kon niet worden opgeslagen.");
      }

      closePopups();
      window.calendar.refetchEvents();
    } catch (error) {
      promoPopupError.textContent = error.message;
    } finally {
      promoSubmitButton.disabled = false;
    }
  });

  // Delete the promo currently open in the popup.
  promoDeleteButton.addEventListener("click", async () => {
    const promoId = promoForm.dataset.promoId;
    if (!promoId) return;

    promoDeleteButton.disabled = true;
    promoPopupError.textContent = "";

    // Delete the promo and refresh the calendar, reporting failures in the popup.
    try {
      const response = await fetch(`/api/promos/${promoId}`, {
        method: "DELETE"
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || "Promo kon niet worden verwijderd.");
      }

      clearSelection();
      closePopups();
      window.calendar.refetchEvents();
    } catch (error) {
      promoPopupError.textContent = error.message;
    } finally {
      promoDeleteButton.disabled = false;
    }
  });

  /////////////////////////////////////////////
  /* ACTIVITY FORM SUBMISSION */
  /////////////////////////////////////////////

  // Create or update an activity through the API and reload calendar events.
  ActivityForm.addEventListener('submit', (e) => {
    e.preventDefault();

    const title = titleInput.value;
    const organiser = organiserInput.value;
    if (!title || !organiser) return;

    const start = ActivityForm.dataset.start;
    const end = ActivityForm.dataset.end;

    const eventId = ActivityForm.dataset.eventId;
    const isEditing = eventId !== '' && eventId !== null && eventId !== 'null';
    const url = isEditing ? `/api/events/${eventId}` : '/api/events';
    const method = isEditing ? 'PUT' : 'POST';

    // Send the activity data to the matching create or update endpoint.
    // Also update dropdown options in promopopup.
    fetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: title,
        organiser: organiser,
        startdate: start,
        enddate: end
      })
    }).then(async res => {
      // Parse the JSON response and report server errors to the user.
      try {
        const data = await res.json();
        if (res.ok) {
          const activityId = isEditing ? eventId : data.id;
          let option = Array.from(promoActivityInput.options)
            .find(item => item.value === String(activityId));

          if (!option) {
            option = document.createElement("option");
            option.value = String(activityId);
            promoActivityInput.appendChild(option);
          }
          option.textContent = title;
          closePopups();
          window.calendar.refetchEvents();
        } else {
          alert("Error: " + (data.error || "Unknown server error"));
        }
      } catch (e) {
        alert("Server returned an unexpected response. Check your Flask terminal.");
      }
    }).catch(err => {
      alert("Network error: " + err.message);
    });
  });
});
